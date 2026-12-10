"""
Fenêtre « Changer le raccourci » — thème Sodio.
Capture la touche ou combinaison pressée, l'affiche en grand puis l'enregistre.
La bibliothèque `keyboard` n'est chargée que dans cette petite fenêtre, jamais dans le moteur.
"""
import queue
import threading
import tkinter as tk
import ui_theme as T
import ui_kit as K


def _capture(out):
    try:
        import keyboard
        out.put(keyboard.read_hotkey(suppress=False))
    except Exception as exc:
        out.put(f'__error__:{exc}')


def open_hotkey_dialog():
    if not T.acquire_single_instance('hotkey'):
        return
    root = T.create_window('Sodio — Raccourci clavier', 580, 450)
    K.build_header(root, 'Raccourci clavier', 'Touche globale pour démarrer / arrêter la dictée')
    footer = K.build_footer(root)
    body = tk.Frame(root, bg=T.BG_MAIN, padx=T.S(22), pady=T.S(20))
    body.pack(fill='both', expand=True)

    current = T.load_json(T.CONFIG_PATH).get('hotkey', 'f4')
    tk.Label(body, text=f'Raccourci actuel : {current.upper()}', font=T.f(9),
             fg=T.TEXT_MUTED, bg=T.BG_MAIN).pack(anchor='w', pady=(0, T.S(12)))

    card = K.RoundCard(body, radius=18, pad=(20, 22))
    card.pack(fill='x')
    key_label = tk.Label(card.body, text='…', font=T.f(32, 'bold'), fg=T.GOLD, bg=T.BG_CARD)
    key_label.pack(pady=(T.S(6), T.S(6)))
    hint = tk.Label(card.body, text='', font=T.f(10), fg=T.TEXT_MUTED, bg=T.BG_CARD, justify='center')
    hint.pack(pady=(0, T.S(6)))

    status = tk.Label(body, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_MAIN)
    status.pack(anchor='w', pady=(T.S(14), 0))

    state = {'detected': None, 'capturing': False}
    out = queue.Queue()

    def start_capture():
        if state['capturing']:
            return
        state['detected'] = None
        state['capturing'] = True
        key_label.config(text='…', fg=T.GOLD)
        hint.config(text='En écoute — appuie sur ta touche ou ta combinaison\n(ex : F8, Ctrl+M, Alt+Espace)',
                    fg=T.VIOLET_HOVER)
        card.set_border(T.VIOLET)
        status.config(text='')
        btn_save.set_enabled(False)
        btn_retry.set_enabled(False)
        threading.Thread(target=_capture, args=(out,), daemon=True).start()

    def poll():
        if not root.winfo_exists():
            return
        try:
            value = out.get_nowait()
        except queue.Empty:
            root.after(80, poll)
            return
        state['capturing'] = False
        btn_retry.set_enabled(True)
        if value.startswith('__error__'):
            key_label.config(text='Erreur', fg=T.DANGER)
            status.config(text=value[10:90], fg=T.DANGER)
        else:
            state['detected'] = value
            key_label.config(text=value.upper().replace('+', '  +  '), fg=T.GOLD)
            hint.config(text='Touche détectée. Enregistrer ou réessayer ?', fg=T.TEXT_MUTED)
            card.set_border(T.GOLD)
            btn_save.set_enabled(True)
        root.after(80, poll)

    def save(_e=None):
        if not state['detected'] or state['capturing']:
            return
        T.update_config(hotkey=state['detected'])
        status.config(text='✓ Raccourci enregistré — appliqué instantanément', fg=T.SUCCESS)
        btn_save.set_enabled(False)
        btn_retry.set_enabled(False)
        root.after(700, root.destroy)

    btn_save = K.RoundButton(footer, 'Enregistrer', save, 'primary')
    btn_save.pack(side='right')
    K.RoundButton(footer, 'Annuler', root.destroy, 'secondary').pack(side='right', padx=(0, T.S(8)))
    btn_retry = K.RoundButton(footer, 'Réessayer', start_capture, 'ghost')
    btn_retry.pack(side='left')
    btn_save.set_enabled(False)
    btn_retry.set_enabled(False)
    root.bind('<Return>', save)

    T.show_window(root)
    root.update()
    start_capture()
    poll()
    root.mainloop()


if __name__ == '__main__':
    open_hotkey_dialog()
