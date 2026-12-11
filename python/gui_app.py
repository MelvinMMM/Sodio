"""
Tableau de bord principal de Sodio (Sonic-Audio) — thème Violet Améthyste & Or.
Interface lissée : rendu net (DPI), cartes arrondies, navigation à fondu, interrupteurs animés.
"""
import os
import sys
import subprocess
import ctypes
import tkinter as tk

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PYTHON_DIR)
os.chdir(BASE_DIR)
if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)

import ui_theme as T          # doit être importé avant toute fenêtre (active le rendu DPI net)
import ui_kit as K
import gui_tabs

CONFIG_PATH = T.CONFIG_PATH
PID_FILE = os.path.join(BASE_DIR, 'sodio.pid')
WINDOW_TITLE = "Sodio (Sonic-Audio)"

TABS = [
    ('general', 'Général & Audio', '\uE713'),
    ('keys', 'Moteurs IA', '\uE945'),
    ('lexique', 'Lexique perso', '\uE8F1'),
    ('history', 'Historique (24 h)', '\uE81C'),
    ('calls', 'Audio PC & Appels', '\uE717'),
    ('legal', 'Confidentialité', '\uE72E'),
]


class SodioDashboard:
    def __init__(self, root):
        self.root = root
        self.cfg = self.load_config()
        self._cfg_mtime = self._get_cfg_mtime()
        self.current_tab = None
        self.nav_buttons = {}
        self._stop_armed = False
        self.root.protocol('WM_DELETE_WINDOW', self.root.destroy)
        self.setup_ui()
        self.select_tab('general')
        self.start_engine_status_monitor()

    # ------------------------------------------------------------ config / état
    def _get_cfg_mtime(self):
        try:
            return os.path.getmtime(CONFIG_PATH)
        except OSError:
            return 0.0

    def load_config(self):
        return T.load_json(CONFIG_PATH)

    def save_config(self, new_cfg):
        self.cfg = new_cfg
        try:
            T.save_json(CONFIG_PATH, self.cfg)
            self._cfg_mtime = self._get_cfg_mtime()
        except Exception as e:
            print(f'Erreur sauvegarde config: {e}')

    def is_engine_running(self):
        """Vérifie instantanément si le moteur d'écoute en tâche de fond tourne."""
        try:
            with open(PID_FILE, 'r') as fh:
                content = fh.read().strip()
            if content.isdigit():
                handle = ctypes.windll.kernel32.OpenProcess(0x0400, False, int(content))
                if handle:
                    ctypes.windll.kernel32.CloseHandle(handle)
                    return True
        except Exception:
            pass
        return False

    # ------------------------------------------------------------ interface
    def setup_ui(self):
        S = T.S
        self.sidebar = tk.Frame(self.root, bg=T.BG_SIDEBAR, width=S(250))
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)
        tk.Frame(self.root, bg=T.BORDER, width=1).pack(side='left', fill='y')

        brand = tk.Frame(self.sidebar, bg=T.BG_SIDEBAR, padx=S(20), pady=S(22))
        brand.pack(fill='x')
        try:
            tk.Label(brand, image=K.load_logo(S(38)), bg=T.BG_SIDEBAR).pack(side='left', padx=(0, S(12)))
        except Exception:
            pass
        col = tk.Frame(brand, bg=T.BG_SIDEBAR)
        col.pack(side='left')
        tk.Label(col, text='Sodio', font=T.f(16, 'bold'), fg=T.GOLD, bg=T.BG_SIDEBAR).pack(anchor='w')
        tk.Label(col, text='Sonic-Audio', font=T.f(9), fg=T.VIOLET, bg=T.BG_SIDEBAR).pack(anchor='w')

        nav = tk.Frame(self.sidebar, bg=T.BG_SIDEBAR)
        nav.pack(fill='x', padx=S(12))
        for tab_id, label, icon in TABS:
            btn = K.RoundButton(nav, label, lambda t=tab_id: self.select_tab(t), 'nav',
                                icon=icon, anchor='w', height=42, radius=11)
            btn.pack(fill='x', pady=S(2))
            self.nav_buttons[tab_id] = btn

        # Pied de la barre latérale : statut au-dessus du bouton d'arrêt
        foot = tk.Frame(self.sidebar, bg=T.BG_SIDEBAR, padx=S(14), pady=S(14))
        foot.pack(side='bottom', fill='x')
        status = tk.Frame(foot, bg=T.BG_SIDEBAR)
        status.pack(fill='x', pady=(0, S(10)))
        self.status_dot = tk.Label(status, text='●', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_SIDEBAR)
        self.status_dot.pack(side='left')
        self.status_label = tk.Label(status, text='Vérification…', font=T.f(9, 'bold'),
                                     fg=T.TEXT_MUTED, bg=T.BG_SIDEBAR)
        self.status_label.pack(side='left', padx=(S(8), 0))
        self.btn_stop = K.RoundButton(foot, 'Arrêter Sodio', self.stop_all, 'danger', height=36, size=9)
        self.btn_stop.pack(fill='x')

        hero = K.RoundCard(self.sidebar, fill='#150D26', radius=14, pad=(14, 14), bg=T.BG_SIDEBAR)
        hero.pack(side='bottom', fill='x', padx=S(12))
        self.btn_bg = K.RoundButton(hero.body, 'Démarrer en arrière-plan', self.run_in_background,
                                    'primary', height=40, size=9)
        self.btn_bg.pack(fill='x')
        self.hero_note = tk.Label(
            hero.body, text="Ferme cette fenêtre et garde Sodio actif\nprès de l'horloge Windows.",
            font=T.f(8), fg=T.TEXT_MUTED, bg='#150D26', justify='center')
        self.hero_note.pack(fill='x', pady=(S(8), 0))

        self.content_area = tk.Frame(self.root, bg=T.BG_MAIN)
        self.content_area.pack(side='right', fill='both', expand=True)

    def start_engine_status_monitor(self):
        """Met à jour le statut du moteur et synchronise les modifications externes de config.json."""
        def _check():
            if not self.root.winfo_exists():
                return
            mtime = self._get_cfg_mtime()
            if mtime != self._cfg_mtime:
                self._cfg_mtime = mtime
                self.cfg = self.load_config()
                if self.current_tab == 'general':
                    self.select_tab('general')

            if self.is_engine_running():
                hk = self.cfg.get('hotkey', 'f4').upper()
                self.status_dot.config(fg=T.SUCCESS)
                self.status_label.config(text=f'Moteur actif  ·  {hk}', fg=T.TEXT)
                self.btn_bg.set_text('Minimiser en arrière-plan')
            else:
                self.status_dot.config(fg=T.TEXT_MUTED)
                self.status_label.config(text='Moteur en attente', fg=T.TEXT_MUTED)
                self.btn_bg.set_text('Démarrer en arrière-plan')
            self.root.after(1500, _check)
        _check()

    # ------------------------------------------------------------ actions
    def run_in_background(self):
        """Active le moteur en tâche de fond puis ferme le tableau de bord."""
        if not self.is_engine_running():
            run_script = os.path.join(PYTHON_DIR, 'run.py')
            pythonw = sys.executable.replace('python.exe', 'pythonw.exe')
            if not os.path.exists(pythonw):
                pythonw = 'pythonw.exe'
            subprocess.Popen([pythonw, run_script], cwd=BASE_DIR, creationflags=0x08000000)
        hk = self.cfg.get('hotkey', 'f4').upper()
        self.hero_note.config(text=f'✓ Sodio tourne en arrière-plan\nAppuie sur {hk} pour dicter.', fg=T.SUCCESS)
        self.root.after(1500, self.root.destroy)

    def stop_all(self):
        """Arrête le moteur : un premier clic arme le bouton, le second confirme (sans pop-up)."""
        if not self._stop_armed:
            self._stop_armed = True
            self.btn_stop.set_text('Confirmer l\u2019arrêt ?')
            self.root.after(3000, self._disarm_stop)
            return
        stop_script = os.path.join(BASE_DIR, 'arreter_sodio.bat')
        if os.path.exists(stop_script):
            subprocess.Popen(['cmd.exe', '/c', stop_script], cwd=BASE_DIR, creationflags=0x08000000)
        self.root.destroy()
        sys.exit(0)

    def _disarm_stop(self):
        if self.root.winfo_exists():
            self._stop_armed = False
            self.btn_stop.set_text('Arrêter Sodio')

    def select_tab(self, tab_id):
        builders = {
            'general': lambda: gui_tabs.build_general_tab(self.content_area, self.cfg, self.save_config),
            'keys': lambda: gui_tabs.build_keys_tab(self.content_area, self.cfg, self.save_config),
            'lexique': lambda: gui_tabs.build_lexique_tab(self.content_area),
            'history': lambda: gui_tabs.build_history_tab(self.content_area, self.cfg),
            'calls': lambda: gui_tabs.build_calls_tab(self.content_area, self.cfg, self.save_config),
            'legal': lambda: gui_tabs.build_legal_tab(self.content_area),
        }
        if tab_id not in builders:
            return
        self.current_tab = tab_id
        for tid, btn in self.nav_buttons.items():
            btn.set_active(tid == tab_id)
        for widget in self.content_area.winfo_children():
            widget.destroy()
        self.cfg = self.load_config()
        self._cfg_mtime = self._get_cfg_mtime()
        builders[tab_id]().pack(fill='both', expand=True)


def focus_existing_dashboard():
    """Ramène au premier plan le tableau de bord déjà ouvert (évite les doublons)."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def open_dashboard(tab='general'):
    if not T.acquire_single_instance('dashboard'):
        focus_existing_dashboard()
        return
    root = T.create_window(WINDOW_TITLE, 980, 700, resizable=True)
    root.minsize(T.S(900), T.S(640))
    app = SodioDashboard(root)
    if tab in app.nav_buttons:
        app.select_tab(tab)
    T.show_window(root)
    root.mainloop()


if __name__ == '__main__':
    start_tab = 'general'
    if '--tab' in sys.argv:
        try:
            start_tab = sys.argv[sys.argv.index('--tab') + 1]
        except IndexError:
            pass
    open_dashboard(start_tab)
