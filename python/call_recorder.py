"""
Module d'enregistrement double piste synchronisé (Micro + Son PC WASAPI Loopback) pour Sodio.
Écrit directement en streaming dans des fichiers WAV temporaires (zéro saturation RAM même sur
un appel d'1 heure) et aligne la piste Loopback sur l'horloge réelle pour pallier les pauses
de callbacks WASAPI pendant les silences numériques.
Les fichiers temporaires sont supprimés immédiatement après transcription.
"""
import os
import time
import uuid
import wave
import queue
import threading
import numpy as np

try:
    import pyaudiowpatch as pyaudio
    LOOPBACK_AVAILABLE = True
except ImportError:
    pyaudio = None
    LOOPBACK_AVAILABLE = False

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PYTHON_DIR)
TMP_CALLS_DIR = os.path.join(BASE_DIR, 'history', 'tmp_calls')


def cleanup_temp_files(*paths):
    """Supprime proprement un ou plusieurs fichiers audio temporaires."""
    for p in paths:
        if p and os.path.exists(p):
            try: os.remove(p)
            except Exception: pass


def purge_orphaned_temp_calls():
    """Nettoie au démarrage tout fichier temporaire laissé par un arrêt brutal."""
    if not os.path.isdir(TMP_CALLS_DIR):
        return
    for name in os.listdir(TMP_CALLS_DIR):
        if name.endswith('.wav'):
            cleanup_temp_files(os.path.join(TMP_CALLS_DIR, name))


def _find_default_loopback(pa):
    """Trouve le périphérique WASAPI Loopback correspondant à la sortie audio Windows active."""
    wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
    speakers = pa.get_device_info_by_index(wasapi['defaultOutputDevice'])
    if speakers.get('isLoopbackDevice'):
        return speakers
    target_name = speakers.get('name', '')
    for dev in pa.get_loopback_device_info_generator():
        if target_name and target_name in dev.get('name', ''):
            return dev
    for dev in pa.get_loopback_device_info_generator():
        return dev
    return None


def _open_mono_wav(path, samplerate):
    wf = wave.open(path, 'wb')
    wf.setnchannels(1)
    wf.setsampwidth(2)  # int16
    wf.setframerate(int(samplerate))
    return wf


class CallRecorder:
    """Enregistreur d'appels & son PC double piste (Toi = micro, Interlocuteur = loopback)."""

    def __init__(self, mic_recorder=None):
        self._mic_recorder = mic_recorder
        self._lock = threading.Lock()
        self.is_recording = False
        self.capture_mic = True
        self.start_time = 0.0
        self.output_device_name = ''

        self._mic_level = self._sys_level = 0.0
        self._mic_path = self._sys_path = None
        self._mic_sr, self._sys_sr, self._sys_channels = 16000, 48000, 2
        self._write_queue = self._writer_thread = self._pa = self._loopback_stream = None

    def set_mic_recorder(self, mic_recorder):
        self._mic_recorder = mic_recorder

    def get_level(self):
        """Niveau audio combiné [0.0..1.0] (micro + son PC) pour animer la pilule HUD."""
        if not self.is_recording:
            return 0.0
        return max(self._mic_level, self._sys_level)

    def get_elapsed(self):
        return (time.perf_counter() - self.start_time) if self.is_recording else 0.0

    def start(self, capture_mic=True):
        """Démarre l'enregistrement simultané du son PC (WASAPI Loopback) et du micro."""
        if not LOOPBACK_AVAILABLE:
            raise RuntimeError("pyaudiowpatch n'est pas installé (pip install pyaudiowpatch).")

        with self._lock:
            if self.is_recording:
                return self.output_device_name

            os.makedirs(TMP_CALLS_DIR, exist_ok=True)
            session_id = uuid.uuid4().hex[:8]
            self.capture_mic = bool(capture_mic) and (self._mic_recorder is not None)
            self._sys_path = os.path.join(TMP_CALLS_DIR, f'call_{session_id}_sys.wav')
            self._mic_path = (
                os.path.join(TMP_CALLS_DIR, f'call_{session_id}_mic.wav')
                if self.capture_mic else None
            )

            # 1. Ouverture du périphérique WASAPI Loopback Windows actif
            self._pa = pyaudio.PyAudio()
            try:
                loop_dev = _find_default_loopback(self._pa)
                if not loop_dev:
                    raise RuntimeError("Aucune sortie audio Windows WASAPI détectée.")
                self.output_device_name = loop_dev.get('name', 'Sortie audio Windows')
                self._sys_sr = int(loop_dev.get('defaultSampleRate', 48000))
                self._sys_channels = max(1, int(loop_dev.get('maxInputChannels', 2)))

                if self.capture_mic:
                    self._mic_recorder.ensure_ready()
                    self._mic_sr = int(self._mic_recorder.actual_samplerate)

                self._mic_level = 0.0
                self._sys_level = 0.0
                self.start_time = time.perf_counter()
                self._write_queue = queue.Queue(maxsize=500)
                self.is_recording = True

                self._writer_thread = threading.Thread(target=self._writer_loop, daemon=True)
                self._writer_thread.start()

                self._loopback_stream = self._pa.open(
                    format=pyaudio.paInt16,
                    channels=self._sys_channels,
                    rate=self._sys_sr,
                    frames_per_buffer=1024,
                    input=True,
                    input_device_index=loop_dev['index'],
                    stream_callback=self._on_loopback_chunk,
                )
                self._loopback_stream.start_stream()

                if self.capture_mic:
                    self._mic_recorder.set_tap(self._on_mic_chunk)

                return self.output_device_name
            except Exception:
                self.is_recording = False
                self._teardown_streams()
                cleanup_temp_files(self._mic_path, self._sys_path)
                self._mic_path = self._sys_path = None
                raise

    def _on_mic_chunk(self, chunk_np, samplerate):
        """Reçoit un bloc int16 du flux micro déjà ouvert (thread audio)."""
        if not self.is_recording:
            return
        mono = chunk_np[:, 0] if chunk_np.ndim > 1 else chunk_np
        rms = float(np.sqrt(np.mean(mono.astype(np.float32) ** 2)))
        self._mic_level = min(1.0, max(0.0, (rms - 150.0) / 2600.0)) ** 0.65
        try:
            self._write_queue.put_nowait(('mic', time.perf_counter(), mono.tobytes()))
        except queue.Full:
            pass

    def _on_loopback_chunk(self, in_data, frame_count, time_info, status):
        """Reçoit un bloc int16 de la sortie audio Windows WASAPI (thread PortAudio)."""
        if not self.is_recording:
            return (None, pyaudio.paComplete)
        raw = np.frombuffer(in_data, dtype=np.int16)
        if self._sys_channels > 1:
            mono = raw.reshape(-1, self._sys_channels).mean(axis=1).astype(np.int16)
        else:
            mono = raw
        rms = float(np.sqrt(np.mean(mono.astype(np.float32) ** 2)))
        self._sys_level = min(1.0, max(0.0, (rms - 80.0) / 2200.0)) ** 0.65
        try:
            self._write_queue.put_nowait(('sys', time.perf_counter(), mono.tobytes()))
        except queue.Full:
            pass
        return (None, pyaudio.paContinue)

    def _writer_loop(self):
        """Écrit les deux pistes WAV sur disque en alignant la piste Loopback sur l'horloge."""
        tracks = {'sys': [_open_mono_wav(self._sys_path, self._sys_sr), self._sys_sr, 0]}
        if self._mic_path:
            tracks['mic'] = [_open_mono_wav(self._mic_path, self._mic_sr), self._mic_sr, 0]
        try:
            while True:
                item = self._write_queue.get()
                if item is None:
                    break
                key, ts, pcm = item
                slot = tracks.get(key)
                n_frames = len(pcm) // 2
                if not slot or n_frames <= 0:
                    continue
                wf, sr, written = slot
                # Seul le loopback WASAPI suspend ses callbacks pendant les silences numériques
                if key == 'sys':
                    missing = int((ts - self.start_time) * sr) - n_frames - written
                    if missing > int(0.20 * sr):
                        wf.writeframes(b'\x00' * (missing * 2))
                        written += missing
                wf.writeframes(pcm)
                slot[2] = written + n_frames
        finally:
            for wf, _, _ in tracks.values():
                wf.close()

    def _teardown_streams(self):
        if self._mic_recorder is not None:
            self._mic_recorder.set_tap(None)
        if self._loopback_stream is not None:
            try:
                self._loopback_stream.stop_stream()
                self._loopback_stream.close()
            except Exception: pass
            self._loopback_stream = None
        if self._pa is not None:
            try: self._pa.terminate()
            except Exception: pass
            self._pa = None

    def stop(self):
        """Arrête les deux flux, finalise les WAV temporaires et retourne leurs chemins."""
        with self._lock:
            if not self.is_recording:
                return None, None, 0.0
            self.is_recording = False
            duration = max(0.0, time.perf_counter() - self.start_time)
            self._mic_level = self._sys_level = 0.0
            self._teardown_streams()
            if self._write_queue is not None:
                try: self._write_queue.put(None, timeout=1.0)
                except Exception: pass
            if self._writer_thread is not None:
                self._writer_thread.join(timeout=5.0)
                self._writer_thread = None
            mic_path, sys_path = self._mic_path, self._sys_path
            self._mic_path = self._sys_path = None
            return mic_path, sys_path, duration

    def close(self):
        """Arrêt de sécurité si Sodio se ferme pendant un appel."""
        if self.is_recording:
            mic_p, sys_p, _ = self.stop()
            cleanup_temp_files(mic_p, sys_p)
