"""
Module System Tray pour Sodio (Sonic-Audio).
Affiche une icône élégante dans la zone de notification Windows (près de l'horloge)
avec support de rechargement à chaud (Live-Reload) du raccourci, du micro et de la clé API.
"""
import os
import sys
import json
import subprocess
import sounddevice as sd
from PIL import Image
import pystray
from pystray import MenuItem as Item, Menu

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PYTHON_DIR)
CONFIG_PATH = os.path.join(BASE_DIR, 'config', 'config.json')
ICON_PATH = os.path.join(BASE_DIR, 'assets', 'icon.png')

_tray_icon = None
_reload_callback = None
_call_toggle_callback = None
_call_state = 'idle'

def set_reload_callback(cb):
    global _reload_callback
    _reload_callback = cb

def set_call_toggle_callback(cb):
    global _call_toggle_callback
    _call_toggle_callback = cb

def set_call_state(state):
    global _call_state
    _call_state = state or 'idle'

def get_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8-sig') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def get_current_mic_name():
    cfg = get_config()
    mic_idx = cfg.get('microphone_index')
    try:
        active_idx = mic_idx if mic_idx is not None else sd.default.device[0]
        dev_info = sd.query_devices(active_idx)
        name = dev_info.get('name', 'Microphone')
        if len(name) > 26:
            name = name[:23] + '...'
        return f"[{active_idx}] {name}"
    except Exception:
        return "Micro par défaut"

def _gui_python():
    """pythonw.exe (aucune console) correspondant à l'interpréteur courant."""
    exe = sys.executable
    if exe.lower().endswith('python.exe'):
        candidate = exe[:-len('python.exe')] + 'pythonw.exe'
        if os.path.exists(candidate):
            return candidate
    return exe

def _spawn_gui(script, *args):
    """Lance une fenêtre Sodio dans un processus indépendant et léger (sans terminal).
    N'impacte jamais le moteur de dictée : rien n'est importé dans ce processus."""
    try:
        subprocess.Popen(
            [_gui_python(), os.path.join(PYTHON_DIR, script), *args],
            cwd=BASE_DIR,
            creationflags=0x08000000,  # CREATE_NO_WINDOW
            close_fds=True
        )
    except Exception as e:
        print(f"⚠️ [Tray] Impossible d'ouvrir {script}: {e}")

def on_open_dashboard(icon=None, item=None):
    """Ouvre le Tableau de bord complet Sodio."""
    _spawn_gui('gui_app.py')

def on_open_engines(icon=None, item=None):
    _spawn_gui('gui_app.py', '--tab', 'keys')

def on_change_api_key(icon=None, item=None):
    """Ouvre la fenêtre de configuration de la clé API Gemini."""
    _spawn_gui('sodio_dialogs.py', 'api')

def on_add_lexique_word(icon=None, item=None):
    """Ouvre la fenêtre du lexique personnel (ajout / suppression de mots)."""
    _spawn_gui('sodio_dialogs.py', 'lexique')

def on_reload_config(icon=None, item=None):
    """Déclenche manuellement le rechargement de la configuration."""
    if _reload_callback:
        _reload_callback()
    update_tray_menu()

def on_change_hotkey(icon=None, item=None):
    _spawn_gui('sodio_dialogs.py', 'hotkey')

def on_change_mic(icon=None, item=None):
    _spawn_gui('sodio_dialogs.py', 'mic')

def on_view_history(icon=None, item=None):
    _spawn_gui('gui_app.py', '--tab', 'history')

def on_view_calls(icon=None, item=None):
    _spawn_gui('gui_app.py', '--tab', 'calls')

def on_toggle_call(icon=None, item=None):
    if _call_toggle_callback:
        _call_toggle_callback()

def on_quit(icon, item):
    global _tray_icon
    if _tray_icon:
        _tray_icon.stop()

def create_tray_menu():
    cfg = get_config()
    hotkey = cfg.get('hotkey', 'f4').upper()
    call_hk = cfg.get('call_hotkey', 'f6').upper()
    mic_name = get_current_mic_name()
    engine = cfg.get('engine', 'local_whisper')

    if _call_state == 'recording':
        call_item = Item(f"⏹️ Arrêter l'écoute Audio PC / Appel [{call_hk}]", on_toggle_call)
    elif _call_state == 'processing':
        call_item = Item("⏳ Transcription Audio PC en cours...", lambda i, it: None, enabled=False)
    else:
        call_item = Item(f"🎧 Transcrire Audio PC / Appel [{call_hk}]", on_toggle_call)

    if engine == 'local_whisper':
        model_size = cfg.get('local_model_size', 'small').upper()
        engine_status = f"⚡ Moteur : Whisper {model_size} (Local RTX)"
    else:
        api_key = cfg.get('api_key', '').strip()
        has_valid_key = bool(api_key) and (api_key != 'VOTRE_CLE_GEMINI_AI_STUDIO')
        engine_status = "☁️ Moteur : Gemini Cloud" if has_valid_key else "⚠️ Gemini : Clé manquante"

    return Menu(
        Item("🎛️ Ouvrir Sodio (Tableau de bord)", on_open_dashboard, default=True),
        Menu.SEPARATOR,
        Item(f"⚡ Sodio : Prêt [{hotkey}]", lambda icon, item: None, enabled=False),
        Item(f"🎙️ Micro : {mic_name}", lambda icon, item: None, enabled=False),
        Item(engine_status, lambda icon, item: None, enabled=False),
        Menu.SEPARATOR,
        call_item,
        Item("📞 Transcriptions d'appels & audio PC", on_view_calls),
        Menu.SEPARATOR,
        Item("⚡ Configurer les Moteurs IA (Whisper / Gemini)...", on_open_engines),
        Item("📖 Gérer le lexique personnel...", on_add_lexique_word),
        Item("⌨️ Changer le raccourci clavier...", on_change_hotkey),
        Item("🎙️ Changer de microphone...", on_change_mic),
        Menu.SEPARATOR,
        Item("🔄 Recharger la configuration", on_reload_config),
        Item("📜 Consulter l'historique des dictées", on_view_history),
        Menu.SEPARATOR,
        Item("❌ Quitter Sodio", on_quit)
    )

def update_tray_menu():
    global _tray_icon
    if _tray_icon:
        try:
            cfg = get_config()
            hotkey = cfg.get('hotkey', 'f4').upper()
            _tray_icon.title = f"Sodio (Sonic-Audio) [{hotkey}]"
            _tray_icon.menu = create_tray_menu()
            _tray_icon.update_menu()
            if not _tray_icon.visible:
                _tray_icon.visible = True
        except Exception as e:
            print(f"⚠️ Erreur update_tray_menu: {e}")

def run_tray(setup_callback=None):
    """Démarre l'icône sur le thread principal pour alimenter la boucle de messages Windows."""
    global _tray_icon
    try:
        # Préférer l'icône .ico native Windows multi-tailles si présente
        ico_candidate = os.path.join(BASE_DIR, 'assets', 'icon.ico')
        if os.path.exists(ico_candidate):
            image = Image.open(ico_candidate)
        elif os.path.exists(ICON_PATH):
            image = Image.open(ICON_PATH).convert('RGBA')
        else:
            image = Image.new('RGBA', (64, 64), color=(157, 78, 221, 255))

        cfg = get_config()
        hotkey = cfg.get('hotkey', 'f4').upper()

        _tray_icon = pystray.Icon(
            "Sodio",
            image,
            f"Sodio (Sonic-Audio) [{hotkey}]",
            menu=create_tray_menu()
        )

        def _setup_wrapper(icon):
            # Selon la documentation officielle de pystray:
            # "If you specify a custom setup function, you MUST explicitly set this attribute [visible to True]."
            # Sans cela, Shell_NotifyIcon(NIM_ADD) n'est jamais appelé et l'icône reste invisible !
            try:
                icon.visible = True
            except Exception as e:
                print(f"⚠️ [Tray] Erreur activation visible: {e}")

            if setup_callback:
                try:
                    setup_callback(icon)
                except Exception as e:
                    print(f"⚠️ [Tray] Erreur setup_callback: {e}")

        print("Sodio tray icon starting run() loop...")
        _tray_icon.run(setup=_setup_wrapper)
    except Exception as e:
        print(f"⚠️ [Tray] Erreur icône: {e}")

def stop_tray():
    global _tray_icon
    if _tray_icon:
        try:
            _tray_icon.stop()
        except Exception:
            pass
