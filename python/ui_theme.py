"""
Thème partagé des fenêtres Sodio (Sonic-Audio) : palette Violet & Or, rendu net sur écrans
haute densité (DPI), polices modernes, fenêtre sombre native (barre de titre assortie sous
Windows 11) et accès config.json.

La widget-kit (cartes arrondies, boutons, interrupteurs) vit dans `ui_kit.py`.
"""
import os
import sys
import json
import ctypes
import tkinter as tk
import tkinter.font as tkfont

# --- Rendu net sur écrans à échelle > 100 % : à faire AVANT la création de toute fenêtre Tk ---
if sys.platform == 'win32':
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)      # Per-Monitor
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PYTHON_DIR)
CONFIG_PATH = os.path.join(BASE_DIR, 'config', 'config.json')
LEXIQUE_PATH = os.path.join(BASE_DIR, 'config', 'lexique.json')
ICON_PNG = os.path.join(BASE_DIR, 'assets', 'icon.png')
ICON_ICO = os.path.join(BASE_DIR, 'assets', 'icon.ico')

# Palette Sodio
BG_MAIN = '#090511'
BG_SIDEBAR = '#0E0919'
BG_CARD = '#130C22'
BG_INPUT = '#1A1030'
BG_HOVER = '#1C1230'
BG_ACTIVE = '#221539'
BORDER = '#2E1A47'
VIOLET = '#9D4EDD'
VIOLET_HOVER = '#B26AF0'
VIOLET_DEEP = '#7B2CBF'
GOLD = '#FFD700'
GOLD_HOVER = '#FFB703'
TEXT = '#FFFFFF'
TEXT_MUTED = '#A39BB0'
SUCCESS = '#00FF87'
DANGER = '#FF5577'

# Renseignés par init_ui(root)
FONT = 'Segoe UI'
ICON_FONT = None
SCALE = 1.0

_mutex_handles = []


def S(px):
    """Pixels logiques -> pixels écran (échelle DPI de Windows)."""
    return int(round(px * SCALE))


def init_ui(root):
    """À appeler une fois par processus, juste après tk.Tk() : échelle, polices, styles ttk."""
    global SCALE, FONT, ICON_FONT
    try:
        SCALE = max(1.0, root.winfo_fpixels('1i') / 96.0)
    except Exception:
        SCALE = 1.0
    families = set(tkfont.families(root))
    for candidate in ('Segoe UI Variable Text', 'Segoe UI'):
        if candidate in families:
            FONT = candidate
            break
    for candidate in ('Segoe Fluent Icons', 'Segoe MDL2 Assets'):
        if candidate in families:
            ICON_FONT = candidate
            break
    root.option_add('*TCombobox*Listbox.background', BG_INPUT)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', VIOLET_DEEP)
    root.option_add('*TCombobox*Listbox.selectForeground', TEXT)
    root.option_add('*TCombobox*Listbox.font', (FONT, 10))
    root.option_add('*TCombobox*Listbox.borderWidth', 0)
    root.option_add('*TCombobox*Listbox.relief', 'flat')


def f(size, weight='normal', slant='roman'):
    """Police Sodio : f(10, 'bold')."""
    return (FONT, size, weight, slant)


def acquire_single_instance(name):
    """Empêche d'ouvrir deux fois la même fenêtre (mutex Windows nommé)."""
    if sys.platform != 'win32':
        return True
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, f'Sodio_UI_{name}')
    already = ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
    _mutex_handles.append(handle)
    return not already


def load_json(path, default=None):
    try:
        with open(path, 'r', encoding='utf-8-sig') as fh:
            return json.load(fh)
    except Exception:
        return {} if default is None else default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def update_config(**changes):
    """Fusionne les clés modifiées dans config.json (le moteur recharge à chaud)."""
    cfg = load_json(CONFIG_PATH)
    cfg.update(changes)
    save_json(CONFIG_PATH, cfg)
    return cfg


def style_titlebar(root):
    """Barre de titre sombre + couleurs Sodio (Windows 10 20H1+ / Windows 11)."""
    if sys.platform != 'win32':
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute

        def _set(attr, value):
            v = ctypes.c_int(value)
            dwm(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))

        _set(20, 1)             # DWMWA_USE_IMMERSIVE_DARK_MODE
        _set(35, 0x19090E)      # DWMWA_CAPTION_COLOR  (#0E0919, format BGR)
        _set(36, 0xFFFFFF)      # DWMWA_TEXT_COLOR
        _set(34, 0x472E1A)      # DWMWA_BORDER_COLOR   (#2E1A47)
        _set(33, 2)             # DWMWA_WINDOW_CORNER_PREFERENCE = arrondi
    except Exception:
        pass


def create_window(title, width, height, resizable=False):
    """Crée une fenêtre Sodio centrée, nette (DPI) et sans clignotement."""
    root = tk.Tk()
    root.withdraw()
    init_ui(root)
    root.title(title)
    root.configure(bg=BG_MAIN)
    root.resizable(resizable, resizable)
    w, h = S(width), S(height)
    x = (root.winfo_screenwidth() - w) // 2
    y = (root.winfo_screenheight() - h) // 3
    root.geometry(f'{w}x{h}+{x}+{max(y, 20)}')
    try:
        if os.path.exists(ICON_ICO):
            root.iconbitmap(ICON_ICO)
    except Exception:
        pass
    root.update_idletasks()
    style_titlebar(root)
    return root


def show_window(root):
    """Affiche la fenêtre au premier plan puis relâche le topmost."""
    root.deiconify()
    root.attributes('-topmost', True)
    root.after(250, lambda: root.attributes('-topmost', False))
    root.focus_force()


def launch(script, *args):
    """Lance un script Sodio dans un processus indépendant, sans console (pythonw)."""
    import subprocess
    exe = sys.executable
    if exe.lower().endswith('python.exe'):
        candidate = exe[:-len('python.exe')] + 'pythonw.exe'
        if os.path.exists(candidate):
            exe = candidate
    try:
        subprocess.Popen([exe, os.path.join(PYTHON_DIR, script), *args], cwd=BASE_DIR,
                         creationflags=0x08000000, close_fds=True)
    except Exception as exc:
        print(f"Impossible d'ouvrir {script}: {exc}")
