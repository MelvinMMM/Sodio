"""
Fenêtre « Changer de microphone » — thème Sodio.
Liste tous les micros d'entrée Windows, marque le micro actuel et enregistre en un clic.
Le moteur de dictée applique le changement à chaud (aucun redémarrage).
"""
import tkinter as tk
import ui_theme as T
import ui_kit as K


def _list_inputs():
    import sounddevice as sd
    try:
        apis = sd.query_hostapis()
    except Exception:
        apis = []
    devices = []
    for idx, dev in enumerate(sd.query_devices()):
        if dev.get('max_input_channels', 0) > 0:
            api = ''
            try:
                api = apis[dev['hostapi']]['name'].replace('Windows ', '')
            except Exception:
                pass
            devices.append((idx, dev.get('name', f'Micro {idx}'), api))
    try:
        default_idx = sd.default.device[0]
    except Exception:
        default_idx = None
    return devices, default_idx


def open_mic_dialog():
    if not T.acquire_single_instance('mic'):
        return
    root = T.create_window('Sodio — Microphone', 620, 560)
    K.build_header(root, 'Microphone', 'Choisis le micro utilisé pour la dictée')
    footer = K.build_footer(root)
    body = tk.Frame(root, bg=T.BG_MAIN, padx=T.S(22), pady=T.S(18))
    body.pack(fill='both', expand=True)

    status = tk.Label(body, text='Détection des micros…', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_MAIN)
    status.pack(anchor='w', pady=(0, T.S(10)))

    card = K.RoundCard(body, pad=(12, 12))
    card.pack(fill='both', expand=True)
    list_frame, listbox = K.make_listbox(card.body)
    list_frame.pack(fill='both', expand=True)

    entries = [None]  # index 0 = « Automatique »

    def save():
        sel = listbox.curselection()
        if not sel:
            return
        T.update_config(microphone_index=entries[sel[0]])
        status.config(text='✓ Micro enregistré — appliqué instantanément', fg=T.SUCCESS)
        btn_save.set_enabled(False)
        root.after(700, root.destroy)

    btn_save = K.RoundButton(footer, 'Enregistrer', save, 'primary')
    btn_save.pack(side='right')
    K.RoundButton(footer, 'Annuler', root.destroy, 'secondary').pack(side='right', padx=(0, T.S(8)))
    btn_save.set_enabled(False)
    listbox.bind('<<ListboxSelect>>', lambda e: btn_save.set_enabled(True))
    listbox.bind('<Double-Button-1>', lambda e: save())
    root.bind('<Return>', lambda e: save())
    root.bind('<Escape>', lambda e: root.destroy())

    T.show_window(root)
    root.update()

    current = T.load_json(T.CONFIG_PATH).get('microphone_index')
    try:
        devices, default_idx = _list_inputs()
    except Exception as exc:
        status.config(text=f'Erreur de détection : {exc}', fg=T.DANGER)
        devices, default_idx = [], None

    listbox.insert('end', '   Automatique — micro par défaut de Windows')
    select_row = 0 if current is None else None
    if current is None:
        listbox.itemconfig(0, fg=T.GOLD)
    for idx, name, api in devices:
        marks = []
        if current == idx:
            marks.append('actuel')
        if default_idx == idx:
            marks.append('défaut Windows')
        suffix = f'   ·   {api}' if api else ''
        tag = f'   ({" · ".join(marks)})' if marks else ''
        listbox.insert('end', f'   [{idx}]  {name}{suffix}{tag}')
        entries.append(idx)
        if current == idx:
            select_row = len(entries) - 1
            listbox.itemconfig(select_row, fg=T.GOLD)
    if select_row is not None:
        listbox.selection_set(select_row)
        listbox.see(select_row)
        btn_save.set_enabled(True)
    status.config(text=f'{len(devices)} micro(s) détecté(s) — double-clic pour valider.',
                  fg=T.TEXT_MUTED)
    root.mainloop()


if __name__ == '__main__':
    open_mic_dialog()
