"""
Onglet « Appels & Audio PC » du tableau de bord Sodio (Sonic-Audio).
Démarre/arrête l'écoute double piste (Micro + Son PC WASAPI) et affiche l'historique
texte structuré [MM:SS] Toi / Interlocuteur (zéro audio conservé, zéro Ctrl+V automatique).
"""
import time
import math
import tkinter as tk
from tkinter import filedialog
import pyperclip
import ui_theme as T
import ui_kit as K
from call_history import (
    load_calls, delete_call, format_duration,
    read_call_state, send_engine_command,
)
from call_transcriber import format_ts

CYAN = '#00D4FF'
CALL_HOTKEYS = ['F6', 'F7', 'F8', 'F9', 'F10', 'CTRL+SHIFT+A']


def _calc_box_height(turns, fallback_text):
    lines = (sum(max(1, math.ceil((len(t.get('text', '')) + 24) / 76)) for t in turns)
             if turns else max(1, len((fallback_text or '').splitlines())))
    return max(3, min(10, lines))


def build_calls_tab(parent, cfg, save_fn):
    frame = K.page(parent, 'Audio PC & Appels',
                   'Transcris vidéos, podcasts, réunions ou appels — texte seul, aucun collage automatique')
    K.RoundButton(frame.header_right, 'Actualiser', lambda: refresh_list(), 'secondary',
                  height=34, size=9).pack()

    # ------------------------------------------------ Carte de contrôle live
    ctrl = K.RoundCard(frame, radius=16, pad=(18, 14))
    ctrl.pack(fill='x', pady=(0, T.S(14)))
    cb = ctrl.body

    top_row = tk.Frame(cb, bg=T.BG_CARD)
    top_row.pack(fill='x')
    left_info = tk.Frame(top_row, bg=T.BG_CARD)
    left_info.pack(side='left', fill='x', expand=True)
    state_dot = tk.Label(left_info, text='●', font=T.f(11), fg=CYAN, bg=T.BG_CARD)
    state_dot.pack(side='left')
    state_lbl = tk.Label(left_info, text='Prêt pour un appel ou un flux audio PC',
                         font=T.f(10, 'bold'), fg=T.TEXT, bg=T.BG_CARD)
    state_lbl.pack(side='left', padx=(T.S(8), 0))

    last_state = {'val': 'idle'}

    def on_toggle_click():
        send_engine_command('toggle_call')
        show_msg('Commande envoyée au moteur Sodio…', CYAN)

    btn_toggle = K.RoundButton(top_row, "Démarrer l'écoute", on_toggle_click, 'primary', height=36, size=9)
    btn_toggle.pack(side='right')

    tk.Frame(cb, bg=T.BORDER, height=1).pack(fill='x', pady=T.S(12))

    opts_row = tk.Frame(cb, bg=T.BG_CARD)
    opts_row.pack(fill='x')
    mic_var = tk.BooleanVar(value=cfg.get('call_capture_mic', True))

    def on_mic_opt():
        cfg['call_capture_mic'] = mic_var.get()
        save_fn(cfg)

    sw = K.switch_row(opts_row, 'Inclure mon micro (Toi + Interlocuteur)', mic_var, on_mic_opt,
                      hint='Désactive pour transcrire uniquement le son PC (vidéo, podcast). Préviens ton interlocuteur en appel.')
    sw.pack(side='left', fill='x', expand=True)

    hk_box = tk.Frame(opts_row, bg=T.BG_CARD)
    hk_box.pack(side='right', padx=(T.S(16), 0))
    tk.Label(hk_box, text='Raccourci', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_CARD).pack(side='left', padx=(0, T.S(8)))
    cur_hk = cfg.get('call_hotkey', 'f6').upper()
    hk_vals = CALL_HOTKEYS if cur_hk in CALL_HOTKEYS else [cur_hk] + CALL_HOTKEYS
    hk_var = tk.StringVar(value=cur_hk)

    def on_hk():
        new_hk = hk_var.get().lower()
        if new_hk == cfg.get('hotkey', 'f4').lower():
            show_msg('Choisis une touche différente de la dictée rapide.', T.DANGER)
            hk_var.set(cfg.get('call_hotkey', 'f6').upper())
            return
        cfg['call_hotkey'] = new_hk
        save_fn(cfg)
        show_msg(f'✓ Raccourci Appel défini sur {new_hk.upper()}', T.SUCCESS)

    K.make_combo(hk_box, hk_var, hk_vals, width=13, command=on_hk).pack(side='left')

    # ------------------------------------------------ Bandeau de retour bas
    banner_row = tk.Frame(frame, bg=T.BG_MAIN)
    banner_row.pack(side='bottom', fill='x', pady=(T.S(6), 0))
    status = tk.Label(banner_row, text='', font=T.f(9), bg=T.BG_MAIN, fg=T.GOLD)
    status.pack(anchor='w')

    def show_msg(msg, color=T.GOLD):
        if not status.winfo_exists():
            return
        status.config(text=msg, fg=color)
        frame.after(4000, lambda: status.winfo_exists() and status.config(text=''))

    # ------------------------------------------------ Liste scrollable des appels
    holder = tk.Frame(frame, bg=T.BG_MAIN)
    holder.pack(fill='both', expand=True)
    canvas = tk.Canvas(holder, bg=T.BG_MAIN, highlightthickness=0, bd=0)
    sb = K.make_scrollbar(holder, canvas.yview, on_main=True)
    inner = tk.Frame(canvas, bg=T.BG_MAIN)
    inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
    win = canvas.create_window((0, 0), window=inner, anchor='nw')
    canvas.bind('<Configure>', lambda e: canvas.itemconfig(win, width=e.width))
    canvas.configure(yscrollcommand=sb.set)
    canvas.pack(side='left', fill='both', expand=True)
    sb.pack(side='right', fill='y', padx=(T.S(6), 0))

    def on_wheel(event):
        if canvas.winfo_exists():
            canvas.yview_scroll(int(-event.delta / 120), 'units')

    def _unbind_wheel(_e=None):
        try: canvas.unbind_all('<MouseWheel>')
        except Exception: pass

    holder.bind('<Enter>', lambda e: canvas.bind_all('<MouseWheel>', on_wheel))
    holder.bind('<Leave>', _unbind_wheel)
    frame.bind('<Destroy>', _unbind_wheel)

    def _export_txt(entry):
        ts_clean = entry.get('timestamp', '')[:16].replace('T', '_').replace(':', 'h')
        path = filedialog.asksaveasfilename(
            title='Exporter la transcription',
            defaultextension='.txt',
            initialfile=f'appel_sodio_{ts_clean}.txt',
            filetypes=[('Fichier texte', '*.txt'), ('Markdown', '*.md')],
        )
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write(entry.get('formatted_text', ''))
                show_msg('✓ Transcription exportée avec succès', T.SUCCESS)
            except Exception as exc:
                show_msg(f'Erreur export : {str(exc)[:50]}', T.DANGER)

    def refresh_list():
        for w in inner.winfo_children():
            w.destroy()
        calls = load_calls()
        if not calls:
            tk.Label(inner, text="Aucun appel transcrit pour le moment.\nAppuie sur ton raccourci ou clique sur « Démarrer l'écoute ».",
                     font=T.f(10), fg=T.TEXT_MUTED, bg=T.BG_MAIN, justify='center').pack(pady=T.S(36))
            return

        for entry in reversed(calls):
            card = K.RoundCard(inner, pad=(16, 12))
            card.pack(fill='x', pady=(0, T.S(10)))
            b = card.body

            ts = entry.get('timestamp', '')[:16].replace('T', '  ')
            dur = format_duration(entry.get('duration_seconds', 0))
            turns = entry.get('turns', [])
            src = entry.get('source_mode', 'Micro + Son PC')
            lat = entry.get('latency_seconds', 0.0)
            meta = f'{ts}   ·   {dur}   ·   {len(turns)} échange(s)   ·   {src}   ·   {lat:.1f}s calcul'
            tk.Label(b, text=meta, font=T.f(8, 'bold'), fg=T.GOLD, bg=T.BG_CARD).pack(anchor='w')

            formatted = entry.get('formatted_text', '')
            box_wrap = tk.Frame(b, bg='#0D0818')
            box_wrap.pack(fill='x', pady=(T.S(8), T.S(10)))
            box = tk.Text(
                box_wrap, bg='#0D0818', fg=T.TEXT, font=T.f(10), relief='flat', bd=0,
                highlightthickness=0, wrap='word', height=_calc_box_height(turns, formatted),
                padx=T.S(10), pady=T.S(8), spacing3=T.S(4), cursor='arrow',
            )
            box.tag_configure('ts', foreground='#857B9E', font=T.f(9))
            box.tag_configure('toi', foreground=T.GOLD, font=T.f(10, 'bold'))
            box.tag_configure('other', foreground=CYAN, font=T.f(10, 'bold'))
            box.tag_configure('body', foreground=T.TEXT, font=T.f(10))
            if turns:
                for i, turn in enumerate(turns):
                    if i > 0:
                        box.insert('end', '\n')
                    box.insert('end', f"[{format_ts(turn.get('start', 0))}] ", 'ts')
                    spk = turn.get('speaker', 'Interlocuteur')
                    box.insert('end', f'{spk} : ', 'toi' if spk == 'Toi' else 'other')
                    box.insert('end', turn.get('text', ''), 'body')
            else:
                box.insert('end', formatted, 'body')
            box.config(state='disabled')
            if len(turns) > 6:
                inner_sb = K.make_scrollbar(box_wrap, box.yview)
                inner_sb.pack(side='right', fill='y')
                box.configure(yscrollcommand=inner_sb.set)
            box.pack(side='left', fill='both', expand=True)

            bar = tk.Frame(b, bg=T.BG_CARD)
            bar.pack(fill='x')

            def _copy(txt=formatted):
                pyperclip.copy(txt)
                show_msg('✓ Dialogue complet copié — prêt à coller dans une IA !', T.SUCCESS)

            def _delete(cid=entry.get('id')):
                delete_call(cid)
                refresh_list()
                show_msg('Transcription supprimée.', T.TEXT_MUTED)

            K.RoundButton(bar, 'Copier le dialogue', _copy, 'primary', height=30, size=9).pack(side='left')
            K.RoundButton(bar, 'Exporter .txt', lambda e=entry: _export_txt(e),
                          'secondary', height=30, size=9).pack(side='left', padx=(T.S(8), 0))
            K.RoundButton(bar, 'Supprimer', _delete, 'danger', height=30, size=9).pack(side='right')

    def _poll_live_state():
        if not frame.winfo_exists():
            return
        st = read_call_state()
        cur = st.get('state', 'idle')
        hk_txt = hk_var.get().upper()
        if cur == 'recording':
            elapsed = max(0, time.time() - float(st.get('started_at') or time.time()))
            ctrl.set_border(CYAN)
            state_dot.config(fg=CYAN)
            state_lbl.config(text=f"Écoute en cours  ·  {format_ts(elapsed)}  ({st.get('source_mode', '')})", fg=CYAN)
            btn_toggle.set_text('Arrêter et transcrire')
            btn_toggle.set_enabled(True)
        elif cur == 'processing':
            ctrl.set_border(T.GOLD)
            state_dot.config(fg=T.GOLD)
            state_lbl.config(text='Transcription double piste en cours…', fg=T.GOLD)
            btn_toggle.set_text('Transcription…')
            btn_toggle.set_enabled(False)
        else:
            ctrl.set_border(T.BORDER)
            state_dot.config(fg=T.SUCCESS)
            state_lbl.config(text=f'Prêt  ·  Raccourci {hk_txt}', fg=T.TEXT)
            btn_toggle.set_text("Démarrer l'écoute")
            btn_toggle.set_enabled(True)
            if last_state['val'] == 'processing':
                refresh_list()
                show_msg('✓ Nouvelle transcription d\u2019appel prête !', T.SUCCESS)
        last_state['val'] = cur
        frame.after(900, _poll_live_state)

    refresh_list()
    _poll_live_state()
    return frame
