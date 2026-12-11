"""
Transcription double piste chronologique pour les appels & flux audio PC de Sodio.
1. Normalise doucement le micro et atténue les fuites d'écho des haut-parleurs (gating croisé).
2. Transcrit la piste Micro ('Toi') puis la piste Loopback ('Interlocuteur') via Whisper CUDA
   avec filtres anti-hallucination stricts (zéro répétition de prompt sur les silences).
3. Déduplique les échos résiduels, fusionne chronologiquement et détruit les WAV temporaires.
"""
import os
import re
import math
import time
from difflib import SequenceMatcher
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from transcriber import (
    Transcriber,
    FASTER_WHISPER_AVAILABLE,
    apply_lexique_substitutions,
)
from call_recorder import cleanup_temp_files


def format_ts(seconds):
    """Formate des secondes en [MM:SS] ou [HH:MM:SS]."""
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f'{h:02d}:{m:02d}:{s:02d}' if h > 0 else f'{m:02d}:{s:02d}'


def _load_wav_16k(path):
    """Charge un WAV mono int16 en float32 16 kHz avec rééchantillonnage polyphase rapide."""
    if not path or not os.path.exists(path) or os.path.getsize(path) <= 44:
        return None
    sr, data = wavfile.read(path)
    if data.size == 0:
        return None
    if data.ndim > 1:
        data = data.mean(axis=1)
    audio = data.astype(np.float32) / 32768.0
    if float(np.sqrt(np.mean(audio * audio))) < 0.002:
        return None
    if sr != 16000:
        g = math.gcd(int(sr), 16000)
        audio = resample_poly(audio, 16000 // g, int(sr) // g).astype(np.float32)
    return audio


def _normalize_speech_gain(audio, target_rms=0.085, max_gain=5.0):
    """Remonte doucement un micro PC éloigné sans amplifier le silence pur."""
    if audio is None or audio.size == 0:
        return audio
    active = audio[np.abs(audio) > 0.008]
    if active.size < 800:
        return audio
    rms = float(np.sqrt(np.mean(active * active)))
    if rms < 1e-4 or rms >= target_rms:
        return audio
    gain = min(max_gain, target_rms / rms)
    return np.clip(audio * gain, -0.98, 0.98).astype(np.float32)


def _suppress_speaker_bleed(mic_audio, sys_audio):
    """Atténue sur la piste micro les fenêtres de faible fuite acoustique des haut-parleurs."""
    if mic_audio is None or sys_audio is None:
        return mic_audio
    win = 800  # 50 ms à 16 kHz
    n_win = min(len(mic_audio), len(sys_audio)) // win
    if n_win == 0:
        return mic_audio
    mic_out = mic_audio.copy()
    m_rms = np.sqrt(np.mean(mic_out[:n_win * win].reshape(n_win, win) ** 2, axis=1))
    s_rms = np.sqrt(np.mean(sys_audio[:n_win * win].reshape(n_win, win) ** 2, axis=1))
    # Si le son PC parle fort et le micro reste faible (< 32 % de l'énergie PC), c'est de l'écho
    bleed = (s_rms > 0.015) & (m_rms < s_rms * 0.32) & (m_rms < 0.032)
    for i in np.where(bleed)[0]:
        mic_out[i * win:(i + 1) * win] *= 0.08
    return mic_out


def _is_hallucination(text):
    """Rejette les boucles répétitives typiques de Whisper sur le bruit de fond."""
    low = (text or '').strip().lower()
    if not low or 'dictée vocale en français' in low or 'vocabulaire clé' in low:
        return True
    words = re.findall(r'\w+', low)
    if len(words) >= 8:
        unique_ratio = len(set(words)) / len(words)
        if unique_ratio < 0.30:
            return True
    return False


def _get_whisper_model(transcriber, config):
    """Réutilise le modèle Whisper Local déjà en VRAM ou l'initialise à la volée."""
    if transcriber is not None and getattr(transcriber, 'local_model', None) is not None:
        return transcriber.local_model, transcriber.get_active_model_name()
    if FASTER_WHISPER_AVAILABLE:
        local = Transcriber(
            engine='local_whisper',
            local_model_size=(config or {}).get('local_model_size', 'small'),
            device=(config or {}).get('device', 'auto'),
        )
        if local.local_model is not None:
            return local.local_model, local.get_active_model_name()
    return None, None


def _transcribe_audio(model, audio, speaker):
    """Transcrit une piste audio 16 kHz avec garde-fous anti-hallucination stricts."""
    if audio is None or audio.size < 1600:
        return []
    segments, _ = model.transcribe(
        audio,
        language='fr',
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=450, threshold=0.52, min_speech_duration_ms=250),
        initial_prompt=None,
        condition_on_previous_text=False,
        no_speech_threshold=0.55,
        log_prob_threshold=-0.85,
        compression_ratio_threshold=2.2,
        hallucination_silence_threshold=1.5,
        temperature=0.0,
        beam_size=5,
    )
    results = []
    for seg in segments:
        if getattr(seg, 'no_speech_prob', 0.0) > 0.60:
            continue
        if getattr(seg, 'avg_logprob', 0.0) < -1.0:
            continue
        if getattr(seg, 'compression_ratio', 1.0) > 2.3:
            continue
        txt = apply_lexique_substitutions((seg.text or '').strip())
        if txt and not _is_hallucination(txt):
            results.append((float(seg.start), float(seg.end), speaker, txt))
    return results


def _deduplicate_speaker_bleed(mic_segs, sys_segs):
    """Supprime les échos complets ou partiels (fin de phrase captée par le micro PC)."""
    if not mic_segs or not sys_segs:
        return mic_segs
    cleaned = []
    for ms, me, spk, mtxt in mic_segs:
        m_low = mtxt.lower()
        m_words = set(re.findall(r'\w{3,}', m_low))
        is_echo = False
        for ss, se, _, stxt in sys_segs:
            if abs(ms - ss) <= 2.0 or (ss - 1.0 <= ms <= se + 1.5):
                s_low = stxt.lower()
                if SequenceMatcher(None, m_low, s_low).ratio() >= 0.68:
                    is_echo = True
                    break
                if m_words:
                    s_words = set(re.findall(r'\w{3,}', s_low))
                    if len(m_words & s_words) / len(m_words) >= 0.65:
                        is_echo = True
                        break
        if not is_echo:
            cleaned.append((ms, me, spk, mtxt))
    return cleaned


def _merge_turns(all_segments):
    """Trie chronologiquement et regroupe les phrases consécutives du même intervenant."""
    ordered = sorted(all_segments, key=lambda item: item[0])
    turns = []
    for start, end, speaker, text in ordered:
        if turns and turns[-1]['speaker'] == speaker and (start - turns[-1]['end']) <= 2.5:
            turns[-1]['end'] = max(turns[-1]['end'], end)
            turns[-1]['text'] = f"{turns[-1]['text']} {text}".strip()
        else:
            turns.append({
                'start': round(start, 1), 'end': round(end, 1),
                'speaker': speaker, 'text': text,
            })
    return turns


def format_dialogue(turns):
    """Produit un texte propre prêt à copier ou coller dans une IA pour résumé."""
    return '\n'.join(f"[{format_ts(t['start'])}] {t['speaker']} : {t['text']}" for t in turns)


def transcribe_call_tracks(mic_path, sys_path, transcriber=None, config=None):
    """Transcrit les 2 pistes séquentiellement, retourne (turns, formatted_text, latency, model).
    Détruit systématiquement les fichiers WAV temporaires en fin de traitement."""
    t0 = time.perf_counter()
    try:
        model, model_label = _get_whisper_model(transcriber, config)
        if model is None:
            raise RuntimeError("Whisper local requis pour la transcription chronologique d'appels.")

        sys_audio = _load_wav_16k(sys_path) if sys_path else None
        mic_audio = _load_wav_16k(mic_path) if mic_path else None
        if mic_audio is not None:
            mic_audio = _suppress_speaker_bleed(mic_audio, sys_audio)
            mic_audio = _normalize_speech_gain(mic_audio)

        print("⏳ [Appel] Traitement piste 1/2 : Toi (Micro)...")
        mic_segs = _transcribe_audio(model, mic_audio, 'Toi')
        print(f"   → {len(mic_segs)} segment(s) détecté(s) sur ton micro.")

        print("⏳ [Appel] Traitement piste 2/2 : Interlocuteur (Son PC)...")
        sys_segs = _transcribe_audio(model, sys_audio, 'Interlocuteur')
        print(f"   → {len(sys_segs)} segment(s) détecté(s) sur le son PC.")

        mic_clean = _deduplicate_speaker_bleed(mic_segs, sys_segs)
        turns = _merge_turns(mic_clean + sys_segs)
        formatted = format_dialogue(turns)
        return turns, formatted, time.perf_counter() - t0, model_label or 'Whisper local'
    finally:
        cleanup_temp_files(mic_path, sys_path)
