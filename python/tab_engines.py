"""Onglet « Moteurs IA » du tableau de bord Sodio : Whisper local ou Gemini cloud."""
import time
import threading
import webbrowser
import tkinter as tk
import ui_theme as T
import ui_kit as K
from gemini_models import (
    merge_model_lists,
    fetch_available_gemini_models,
    ping_gemini_model,
)

WHISPER_MODELS = ['small', 'base', 'tiny', 'medium']
WHISPER_NOTES = {
    'small': 'Recommandé : excellente précision en français, réponse en moins de 0,4 s',
    'base': 'Équilibré : très rapide (~0,2 s) et léger en mémoire',
    'tiny': 'Ultra-rapide : vitesse maximale (~0,1 s) pour les dictées simples',
    'medium': 'Haute fidélité : vocabulaire complexe et longs discours',
}


def _engine_card(parent, title, subtitle, engine_id, select):
    """Carte cliquable : bord violet + pastille « ACTIF » quand le moteur est sélectionné."""
    card = K.RoundCard(parent, radius=16, pad=(20, 16))
    head = tk.Frame(card.body, bg=T.BG_CARD, cursor='hand2')
    head.pack(fill='x')
    left = tk.Frame(head, bg=T.BG_CARD, cursor='hand2')
    left.pack(side='left')
    t_lbl = tk.Label(left, text=title, font=T.f(12, 'bold'), fg=T.TEXT, bg=T.BG_CARD, cursor='hand2')
    t_lbl.pack(anchor='w')
    s_lbl = tk.Label(left, text=subtitle, font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_CARD, cursor='hand2')
    s_lbl.pack(anchor='w')
    badge = tk.Label(head, text='', font=T.f(9, 'bold'), fg=T.SUCCESS, bg=T.BG_CARD)
    badge.pack(side='right')
    for w in (head, left, t_lbl, s_lbl, badge):
        w.bind('<Button-1>', lambda e: select(engine_id))
    card.badge, card.title_lbl = badge, t_lbl
    return card


def build_keys_tab(parent, cfg, save_fn):
    frame = K.page(parent, 'Moteurs de transcription', 'Choisis comment Sodio transforme ta voix en texte')
    engine_var = tk.StringVar(value=cfg.get('engine', 'local_whisper'))
    cards = {}

    def refresh_cards():
        active = engine_var.get()
        for eid, card in cards.items():
            on = eid == active
            card.set_border(T.VIOLET if on else T.BORDER)
            card.badge.config(text='●  ACTIF' if on else '')
            card.title_lbl.config(fg=T.GOLD if on else T.TEXT)

    def select(engine_id):
        engine_var.set(engine_id)
        cfg['engine'] = engine_id
        save_fn(cfg)
        refresh_cards()

    # ------------------------------------------------ Whisper local
    local = _engine_card(frame, 'Whisper local', 'Instantané et privé — tout reste sur ton PC', 'local_whisper', select)
    local.pack(fill='x', pady=(0, T.S(12)))
    cards['local_whisper'] = local
    lb = local.body
    has_cuda = False
    try:
        import ctranslate2
        has_cuda = ctranslate2.get_cuda_device_count() > 0
    except Exception:
        pass
    tk.Label(lb, text='●  Accélération NVIDIA CUDA active' if has_cuda else '●  Mode processeur (INT8)',
             font=T.f(9), fg=T.SUCCESS if has_cuda else T.TEXT_MUTED, bg=T.BG_CARD).pack(anchor='w', pady=(T.S(10), T.S(8)))

    row = tk.Frame(lb, bg=T.BG_CARD)
    row.pack(fill='x')
    tk.Label(row, text='Taille du modèle', font=T.f(10), fg=T.TEXT, bg=T.BG_CARD).pack(side='left')
    cur = cfg.get('local_model_size', 'small')
    wh_var = tk.StringVar(value=cur if cur in WHISPER_MODELS else 'small')
    note = tk.Label(lb, text=WHISPER_NOTES[wh_var.get()], font=T.f(9), fg=T.VIOLET_HOVER, bg=T.BG_CARD)

    def on_whisper():
        cfg['local_model_size'] = wh_var.get()
        note.config(text=WHISPER_NOTES.get(wh_var.get(), ''))
        save_fn(cfg)

    K.make_combo(row, wh_var, WHISPER_MODELS, width=12, command=on_whisper).pack(side='left', padx=(T.S(12), 0))
    note.pack(anchor='w', pady=(T.S(8), T.S(10)))

    wh_bar = tk.Frame(lb, bg=T.BG_CARD)
    wh_bar.pack(fill='x')
    wh_status = tk.Label(wh_bar, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_CARD)

    def test_local():
        btn_wh_test.set_enabled(False)
        btn_wh_test.set_text('Test en cours…')
        wh_status.config(text='Amorçage et mesure…', fg=T.TEXT_MUTED)
        size = wh_var.get()

        def _work():
            try:
                import numpy as np
                from transcriber import Transcriber
                t = Transcriber(engine='local_whisper', local_model_size=size)
                audio = np.zeros(16000, dtype=np.float32)
                t0 = time.time()
                list(t.local_model.transcribe(audio, language='fr', vad_filter=False)[0])
                msg, color = f'✓ Moteur local validé en {(time.time() - t0) * 1000:.0f} ms', T.SUCCESS
            except Exception as ex:
                msg, color = f'Erreur : {str(ex)[:60]}', T.DANGER
            frame.after(0, lambda: frame.winfo_exists() and (
                btn_wh_test.set_text('Tester la vitesse'),
                btn_wh_test.set_enabled(True),
                wh_status.config(text=msg, fg=color),
            ))

        threading.Thread(target=_work, daemon=True).start()

    btn_wh_test = K.RoundButton(wh_bar, 'Tester la vitesse', test_local, 'secondary', height=34, size=9)
    btn_wh_test.pack(side='left')
    wh_status.pack(side='left', padx=(T.S(12), 0))

    # ------------------------------------------------ Gemini cloud
    gem = _engine_card(frame, 'Google Gemini', 'Moteur cloud multimodal — mode zéro réflexion activé', 'gemini', select)
    gem.pack(fill='x')
    cards['gemini'] = gem
    gb = gem.body
    key_var = tk.StringVar(value=cfg.get('api_key', ''))
    entry_card = K.make_entry(gb, key_var, show='•', mono=True)
    entry_card.pack(fill='x', pady=(T.S(12), T.S(8)))

    gem_bar = tk.Frame(gb, bg=T.BG_CARD)
    gem_bar.pack(fill='x')
    gem_status = tk.Label(gem_bar, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_CARD)

    def save_key_quiet(_e=None):
        val = key_var.get().strip()
        if val != cfg.get('api_key', ''):
            cfg['api_key'] = val
            save_fn(cfg)
            gem_status.config(text='✓ Clé enregistrée', fg=T.SUCCESS)

    entry_card.entry.bind('<FocusOut>', save_key_quiet)
    entry_card.entry.bind('<Return>', save_key_quiet)

    def toggle_show():
        hidden = entry_card.entry.cget('show') == '•'
        entry_card.entry.config(show='' if hidden else '•')
        btn_show.set_text('Masquer' if hidden else 'Afficher')

    def sync_models(show_feedback=False):
        key = key_var.get().strip()
        if not key or key == 'VOTRE_CLE_GEMINI_AI_STUDIO':
            if show_feedback:
                gem_status.config(text='Renseigne ta clé API pour actualiser.', fg=T.TEXT_MUTED)
            return
        if show_feedback:
            btn_sync.set_enabled(False)
            gem_status.config(text='Synchronisation des modèles Google…', fg=T.TEXT_MUTED)

        def _work():
            try:
                live = fetch_available_gemini_models(key)
                merged = merge_model_lists(live, mod_var.get())
                msg, color = f'✓ {len(merged)} modèles disponibles (dont {len(live)} live)', T.SUCCESS
            except Exception as ex:
                merged, msg, color = None, f'Synchro impossible : {str(ex)[:45]}', T.DANGER

            def _done():
                if not frame.winfo_exists():
                    return
                if merged:
                    mod_combo.combo.configure(values=merged)
                if show_feedback:
                    btn_sync.set_enabled(True)
                    gem_status.config(text=msg, fg=color)
            frame.after(0, _done)

        threading.Thread(target=_work, daemon=True).start()

    def test_key():
        key = key_var.get().strip()
        if not key:
            gem_status.config(text='Renseigne ta clé API d\u2019abord.', fg=T.DANGER)
            return
        chosen = mod_var.get().strip() or 'gemini-flash-lite-latest'
        btn_gem_test.set_enabled(False)
        btn_gem_test.set_text('Test…')
        gem_status.config(text=f'Test de {chosen}…', fg=T.TEXT_MUTED)

        def _work():
            ok, msg = ping_gemini_model(key, chosen)

            def _done():
                if not frame.winfo_exists():
                    return
                btn_gem_test.set_text('Tester la clé')
                btn_gem_test.set_enabled(True)
                gem_status.config(text=msg, fg=T.SUCCESS if ok else T.DANGER)
                if ok:
                    cfg['api_key'] = key
                    save_fn(cfg)
                    sync_models(show_feedback=False)
            frame.after(0, _done)

        threading.Thread(target=_work, daemon=True).start()

    btn_show = K.RoundButton(gem_bar, 'Afficher', toggle_show, 'secondary', height=34, size=9)
    btn_show.pack(side='left')
    btn_gem_test = K.RoundButton(gem_bar, 'Tester la clé', test_key, 'secondary', height=34, size=9)
    btn_gem_test.pack(side='left', padx=(T.S(8), 0))
    K.RoundButton(gem_bar, 'Clé gratuite ↗',
                  lambda: webbrowser.open('https://aistudio.google.com/app/apikey'),
                  'ghost', height=34, size=9).pack(side='left', padx=(T.S(4), 0))
    gem_status.pack(side='left', padx=(T.S(10), 0))

    row = tk.Frame(gb, bg=T.BG_CARD)
    row.pack(fill='x', pady=(T.S(12), 0))
    tk.Label(row, text='Modèle Gemini', font=T.f(10), fg=T.TEXT, bg=T.BG_CARD).pack(side='left')
    cur_m = cfg.get('model_name', 'gemini-flash-lite-latest')
    models = merge_model_lists(current_model=cur_m)
    mod_var = tk.StringVar(value=cur_m if cur_m in models else models[0])

    def on_model():
        cfg['model_name'] = mod_var.get()
        save_fn(cfg)

    mod_combo = K.make_combo(row, mod_var, models, width=30, command=on_model)
    mod_combo.pack(side='left', padx=(T.S(12), 0))
    btn_sync = K.RoundButton(row, '↻ Liste API', lambda: sync_models(show_feedback=True),
                             'ghost', height=34, size=9)
    btn_sync.pack(side='left', padx=(T.S(8), 0))

    refresh_cards()
    sync_models(show_feedback=False)
    return frame
