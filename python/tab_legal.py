"""Onglet « Confidentialité » du tableau de bord Sodio."""
import tkinter as tk
import ui_theme as T
import ui_kit as K

POINTS = [
    ('Traitement en mémoire', 'Tes flux vocaux transitent uniquement dans la RAM de ton PC.'),
    ('Zéro stockage externe', "Aucun audio n'est conservé sur des serveurs tiers."),
    ('Mode local 100 % hors-ligne', 'Avec Whisper local, rien ne quitte ta machine.'),
    ('Connexion directe et chiffrée', 'En mode Gemini, échange direct avec Google AI Studio via ta clé.'),
    ('Maîtrise totale', 'Ta clé API, ton historique local (purgé après 24 h) et tes propres règles.'),
]


def build_legal_tab(parent):
    frame = K.page(parent, 'Confidentialité', 'Tes données restent les tiennes')
    card = K.RoundCard(frame, pad=(22, 18))
    card.pack(fill='x')
    for i, (title, text) in enumerate(POINTS):
        row = tk.Frame(card.body, bg=T.BG_CARD)
        row.pack(fill='x', pady=(0 if i == 0 else T.S(14), 0))
        tk.Label(row, text='✓', font=T.f(12, 'bold'), fg=T.SUCCESS, bg=T.BG_CARD).pack(side='left', anchor='n', padx=(0, T.S(14)))
        col = tk.Frame(row, bg=T.BG_CARD)
        col.pack(side='left', fill='x')
        tk.Label(col, text=title, font=T.f(10, 'bold'), fg=T.TEXT, bg=T.BG_CARD).pack(anchor='w')
        tk.Label(col, text=text, font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_CARD).pack(anchor='w')
    return frame
