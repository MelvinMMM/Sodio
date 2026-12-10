"""
Fenêtre « Lexique personnel » — thème Sodio.
Ajoute / supprime des mots techniques et noms propres ; le moteur recharge le lexique à chaud.
"""
import tkinter as tk
import ui_theme as T
import ui_kit as K
from tab_lexique import build_lexique_panel


def open_lexique_dialog():
    if not T.acquire_single_instance('lexique'):
        return
    root = T.create_window('Sodio — Lexique personnel', 580, 620)
    K.build_header(root, 'Lexique personnel', 'Mots techniques et noms propres à transcrire fidèlement')
    footer = K.build_footer(root)
    body = tk.Frame(root, bg=T.BG_MAIN, padx=T.S(22), pady=T.S(18))
    body.pack(fill='both', expand=True)

    panel, entry = build_lexique_panel(body, bg=T.BG_MAIN)
    panel.pack(fill='both', expand=True)
    K.RoundButton(footer, 'Fermer', root.destroy, 'secondary').pack(side='right')
    root.bind('<Escape>', lambda e: root.destroy())

    T.show_window(root)
    entry.focus_set()
    root.mainloop()


if __name__ == '__main__':
    open_lexique_dialog()
