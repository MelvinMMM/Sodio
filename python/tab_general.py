"""Onglet « Général & Audio » du tableau de bord Sodio."""
import tkinter as tk
import ui_theme as T
import ui_kit as K

HOTKEY_PRESETS = ['F2', 'F4', 'F6', 'F8', 'F9', 'CTRL+SPACE', 'CTRL+SHIFT+SPACE']
AUTO_LABEL = 'Automatique (micro par défaut de Windows)'


def _microphones():
    labels = [AUTO_LABEL]
    try:
        import sounddevice as sd
        for idx, d in enumerate(sd.query_devices()):
            if d.get('max_input_channels', 0) > 0:
                labels.append(f"[{idx}] {d.get('name', f'Micro {idx}')[:46]}")
    except Exception:
        pass
    return labels


def build_general_tab(parent, cfg, save_fn):
    frame = K.page(parent, 'Général & Audio', 'Microphone, raccourci global et retours visuels')

    # --- Microphone
    card = K.RoundCard(frame)
    card.pack(fill='x', pady=(0, T.S(12)))
    K.card_title(card.body, "Microphone d'enregistrement", 'Appliqué instantanément, sans redémarrer Sodio')
    mics = _microphones()
    cur = cfg.get('microphone_index')
    start = next((m for m in mics if cur is not None and m.startswith(f'[{cur}]')), AUTO_LABEL)
    mic_var = tk.StringVar(value=start)

    def on_mic():
        val = mic_var.get()
        cfg['microphone_index'] = int(val.split(']')[0][1:]) if val.startswith('[') else None
        save_fn(cfg)

    K.make_combo(card.body, mic_var, mics, width=52, command=on_mic).pack(anchor='w', pady=(T.S(10), 0))

    # --- Raccourci
    card = K.RoundCard(frame)
    card.pack(fill='x', pady=(0, T.S(12)))
    K.card_title(card.body, 'Raccourci clavier global', 'Une touche pour démarrer / arrêter la dictée')
    row = tk.Frame(card.body, bg=T.BG_CARD)
    row.pack(fill='x', pady=(T.S(10), 0))
    current = cfg.get('hotkey', 'f4').upper()
    values = HOTKEY_PRESETS if current in HOTKEY_PRESETS else [current] + HOTKEY_PRESETS
    hk_var = tk.StringVar(value=current)

    def on_hk():
        cfg['hotkey'] = hk_var.get().lower()
        save_fn(cfg)

    K.make_combo(row, hk_var, values, width=22, command=on_hk).pack(side='left')
    K.RoundButton(row, 'Détecter ma touche…', lambda: T.launch('sodio_dialogs.py', 'hotkey'),
                  'ghost', height=34, size=9).pack(side='left', padx=(T.S(10), 0))

    # --- Retours
    card = K.RoundCard(frame)
    card.pack(fill='x')
    snd_var = tk.BooleanVar(value=cfg.get('audio_feedback', False))
    hud_var = tk.BooleanVar(value=cfg.get('floating_hud', True))

    def on_toggle():
        cfg['audio_feedback'] = snd_var.get()
        cfg['floating_hud'] = hud_var.get()
        save_fn(cfg)

    K.switch_row(card.body, 'Bip sonore au démarrage et à l\u2019arrêt', snd_var, on_toggle,
                 hint='Désactivé par défaut').pack(fill='x')
    tk.Frame(card.body, bg=T.BORDER, height=1).pack(fill='x', pady=T.S(12))
    K.switch_row(card.body, 'Mini-badge visuel discret', hud_var, on_toggle,
                 hint='Rouge = dictée  ·  Bleu = appel / son PC  ·  Jaune = transcription').pack(fill='x')
    return frame
