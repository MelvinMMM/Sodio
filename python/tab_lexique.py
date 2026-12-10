"""Panneau « Lexique personnel » : utilisé par l'onglet du tableau de bord et par la fenêtre de l'icône."""
import tkinter as tk
import ui_theme as T
import ui_kit as K


def _word_key(data):
    if 'mots_cles_perso' in data:
        return 'mots_cles_perso'
    return 'mots_cles_phoenix' if 'mots_cles_phoenix' in data else 'mots_cles_perso'


def build_lexique_panel(parent, bg=None):
    """Retourne (panel, entry, listbox, count_label, remove_fn). Le moteur recharge à chaud."""
    bg = bg or parent.cget('bg')
    panel = tk.Frame(parent, bg=bg)
    data = T.load_json(T.LEXIQUE_PATH, {'termes_metier': [], 'mots_cles_perso': []})
    key = _word_key(data)
    words = list(data.get(key, []))
    var = tk.StringVar()

    tk.Label(panel, text='Nouveau mot ou nom propre', font=T.f(10, 'bold'), fg=T.TEXT,
             bg=bg).pack(anchor='w', pady=(0, T.S(8)))
    row = tk.Frame(panel, bg=bg)
    row.pack(fill='x')
    status = tk.Label(panel, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=bg)
    card = K.RoundCard(panel, pad=(12, 12), bg=bg)
    list_frame, listbox = K.make_listbox(card.body)
    bar = tk.Frame(panel, bg=bg)
    count = tk.Label(bar, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=bg)

    def persist():
        data[key] = words
        T.save_json(T.LEXIQUE_PATH, data)

    def refresh(select=None):
        listbox.delete(0, 'end')
        for w in words:
            listbox.insert('end', f'   {w}')
        if select is not None and select < len(words):
            listbox.see(select)
            listbox.itemconfig(select, fg=T.GOLD)
        count.config(text=f'{len(words)} mot(s) dans ton lexique')

    def add(event=None):
        word = var.get().strip()
        if not word:
            return
        if any(word.lower() == w.lower() for w in words):
            status.config(text=f'« {word} » est déjà dans le lexique.', fg=T.TEXT_MUTED)
            return
        words.append(word)
        persist()
        var.set('')
        status.config(text=f'✓ « {word} » ajouté — actif immédiatement', fg=T.SUCCESS)
        refresh(len(words) - 1)

    def remove(event=None):
        sel = listbox.curselection()
        if not sel:
            return
        removed = words.pop(sel[0])
        persist()
        status.config(text=f'« {removed} » supprimé.', fg=T.TEXT_MUTED)
        refresh()

    K.RoundButton(row, 'Ajouter', add, 'primary', height=40).pack(side='right', padx=(T.S(10), 0))
    entry_card = K.make_entry(row, var, bg=bg)
    entry_card.pack(side='left', fill='x', expand=True)
    entry_card.entry.bind('<Return>', add)
    listbox.bind('<Delete>', remove)

    status.pack(anchor='w', pady=(T.S(8), T.S(10)))
    card.pack(fill='both', expand=True)
    list_frame.pack(fill='both', expand=True)
    bar.pack(fill='x', pady=(T.S(10), 0))
    count.pack(side='left')
    K.RoundButton(bar, 'Supprimer la sélection', remove, 'danger', height=34, size=9).pack(side='right')
    refresh()
    return panel, entry_card.entry


def build_lexique_tab(parent):
    frame = K.page(parent, 'Lexique personnel', 'Mots magiques, noms de projets et termes reconnus à la perfection')
    panel, _entry = build_lexique_panel(frame, bg=T.BG_MAIN)
    panel.pack(fill='both', expand=True)
    return frame
