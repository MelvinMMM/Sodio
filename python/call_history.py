"""
Stockage persistant (texte uniquement, zéro audio conservé) des transcriptions d'appels
& flux audio PC dans history/calls.json, plus passerelle IPC légère Dashboard <-> Moteur.
"""
import os
import json
import uuid
import time
from datetime import datetime

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PYTHON_DIR)
HISTORY_DIR = os.path.join(BASE_DIR, 'history')
CALLS_FILE = os.path.join(HISTORY_DIR, 'calls.json')
CALL_STATE_FILE = os.path.join(BASE_DIR, 'sodio_call.state')
ENGINE_CMD_FILE = os.path.join(BASE_DIR, 'sodio.cmd')


def _atomic_write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def format_duration(seconds):
    total = max(0, int(round(seconds or 0)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f'{h} h {m:02d} min {s:02d} s'
    if m > 0:
        return f'{m} min {s:02d} s'
    return f'{s} s'


def load_calls():
    """Charge l'historique complet des transcriptions d'appels (texte uniquement)."""
    if not os.path.exists(CALLS_FILE):
        return []
    try:
        with open(CALLS_FILE, 'r', encoding='utf-8-sig') as fh:
            data = json.load(fh)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_call(turns, formatted_text, duration=0.0, latency=0.0, model='Whisper local',
              source_mode='Micro + Son PC', output_device=''):
    """Enregistre uniquement le texte structuré de l'appel (aucun fichier audio stocké)."""
    entry = {
        'id': uuid.uuid4().hex[:8],
        'timestamp': datetime.now().isoformat(),
        'duration_seconds': round(float(duration), 1),
        'latency_seconds': round(float(latency), 2),
        'model': model,
        'source_mode': source_mode,
        'output_device': output_device,
        'turns_count': len(turns),
        'turns': turns,
        'formatted_text': formatted_text or '',
    }
    calls = load_calls()
    calls.append(entry)
    _atomic_write_json(CALLS_FILE, calls)
    return entry


def delete_call(call_id):
    """Supprime une transcription d'appel de history/calls.json."""
    calls = [c for c in load_calls() if c.get('id') != call_id]
    _atomic_write_json(CALLS_FILE, calls)
    return True


def write_call_state(state, started_at=0.0, source_mode=''):
    """Partage l'état live du mode Appel ('idle' | 'recording' | 'processing') avec le Dashboard."""
    try:
        _atomic_write_json(CALL_STATE_FILE, {
            'state': state,
            'started_at': started_at,
            'source_mode': source_mode,
            'updated_at': time.time(),
        })
    except Exception:
        pass


def read_call_state():
    """Lit l'état live du mode Appel depuis le Dashboard."""
    if not os.path.exists(CALL_STATE_FILE):
        return {'state': 'idle', 'started_at': 0.0, 'source_mode': ''}
    try:
        with open(CALL_STATE_FILE, 'r', encoding='utf-8-sig') as fh:
            return json.load(fh)
    except Exception:
        return {'state': 'idle', 'started_at': 0.0, 'source_mode': ''}


def send_engine_command(action):
    """Envoie une commande simple ('toggle_call' | 'start_call' | 'stop_call') au moteur."""
    try:
        _atomic_write_json(ENGINE_CMD_FILE, {'action': action, 'ts': time.time()})
    except Exception:
        pass


def consume_engine_command():
    """Lit et supprime la dernière commande envoyée par le Dashboard (appelé par main.py)."""
    if not os.path.exists(ENGINE_CMD_FILE):
        return None
    try:
        with open(ENGINE_CMD_FILE, 'r', encoding='utf-8-sig') as fh:
            data = json.load(fh)
        os.remove(ENGINE_CMD_FILE)
        return data.get('action')
    except Exception:
        return None
