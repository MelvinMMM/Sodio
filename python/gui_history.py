"""
Onglet Historique (24 h) du tableau de bord Sodio (Sonic-Audio).
Inspecter, réécouter (Play/Stop), copier et retranscrire à la demande les enregistrements.
"""
import os
import math
import threading
import tkinter as tk
import pyperclip
import ui_theme as T
import ui_kit as K
from history_manager import load_history, play_audio, stop_audio, update_entry_text, BASE_DIR


def _text_lines(text):
    total = 0
    for para in (text or '').splitlines() or ['']:
        total += max(1, math.ceil(len(para) / 76))
    return max(1, min(4, total))


def build_history_tab(parent, cfg=None):
    frame = K.page(parent, 'Historique des dictées', 'Tes 20 dernières dictées — audio conservé 24 h')
    K.RoundButton(frame.header_right, 'Actualiser', lambda: refresh_list(), 'secondary',
                  height=34, size=9).pack()

    banner_row = tk.Frame(frame, bg=T.BG_MAIN)
    banner_row.pack(side='bottom', fill='x', pady=(T.S(6), 0))
    status = tk.Label(banner_row, text='', font=T.f(9), bg=T.BG_MAIN, fg=T.GOLD)
    status.pack(anchor='w')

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

    def _bind_wheel(_e=None):
        canvas.bind_all('<MouseWheel>', on_wheel)

    def _unbind_wheel(_e=None):
        try:
            canvas.unbind_all('<MouseWheel>')
        except Exception:
            pass

    holder.bind('<Enter>', _bind_wheel)
    holder.bind('<Leave>', _unbind_wheel)
    frame.bind('<Destroy>', _unbind_wheel)

    def show_msg(msg, color=T.GOLD):
        if not status.winfo_exists():
            return
        status.config(text=msg, fg=color)
        frame.after(4000, lambda: status.winfo_exists() and status.config(text=''))

    def retranscribe(entry, txt_widget, btn):
        audio_rel = entry.get('audio_file')
        path = os.path.join(BASE_DIR, audio_rel) if audio_rel else None
        if not path or not os.path.exists(path):
            show_msg("Audio indisponible : le fichier a expiré ou a été purgé.", T.DANGER)
            return
        active_cfg = T.load_json(T.CONFIG_PATH) or cfg or {}
        engine = active_cfg.get('engine', 'local_whisper')
        engine_label = 'Whisper local' if engine == 'local_whisper' else 'Gemini'
        btn.set_enabled(False)
        btn.set_text('En cours…')
        show_msg(f'Retranscription avec {engine_label} en cours…', T.VIOLET_HOVER)

        def work():
            try:
                from transcriber import Transcriber
                with open(path, 'rb') as fh:
                    wav = fh.read()
                t = Transcriber(
                    engine=engine,
                    local_model_size=active_cfg.get('local_model_size', 'small'),
                    device=active_cfg.get('device', 'auto'),
                    api_key=active_cfg.get('api_key', '') or '',
                    model_name=active_cfg.get('model_name') or 'gemini-flash-lite-latest'
                )
                text, latency = t.transcribe(wav, entry.get('duration_seconds', 0.0))
                if text:
                    update_entry_text(entry.get('id'), text, latency)
                    pyperclip.copy(text)

                    def ok():
                        if not frame.winfo_exists():
                            return
                        txt_widget.config(state='normal', height=_text_lines(text))
                        txt_widget.delete('1.0', 'end')
                        txt_widget.insert('end', text)
                        txt_widget.config(state='disabled')
                        done()
                        show_msg(f'✓ Retranscrit en {latency:.2f}s et copié dans le presse-papier', T.SUCCESS)
                    frame.after(0, ok)
                else:
                    frame.after(0, lambda: (done(), show_msg('Échec : aucun texte retourné.', T.DANGER)))
            except Exception as ex:
                frame.after(0, lambda: (done(), show_msg(f'Erreur : {str(ex)[:50]}', T.DANGER)))

        def done():
            if frame.winfo_exists():
                btn.set_enabled(True)
                btn.set_text('Retranscrire')
        threading.Thread(target=work, daemon=True).start()

    def refresh_list():
        stop_audio()
        for w in inner.winfo_children():
            w.destroy()
        entries = load_history()
        if not entries:
            tk.Label(inner, text='Aucune dictée enregistrée pour le moment.', font=T.f(10),
                     fg=T.TEXT_MUTED, bg=T.BG_MAIN).pack(pady=T.S(40))
            return
        for entry in reversed(entries[-20:]):
            card = K.RoundCard(inner, pad=(16, 12))
            card.pack(fill='x', pady=(0, T.S(10)))
            b = card.body
            ts = entry.get('timestamp', '')[:16].replace('T', '  ')
            meta = (f"{ts}   ·   {entry.get('duration_seconds', 0.0):.1f}s audio   ·   "
                    f"{entry.get('latency_seconds', 0.0):.2f}s calcul   ·   {entry.get('model', 'whisper')}")
            tk.Label(b, text=meta, font=T.f(8, 'bold'), fg=T.GOLD, bg=T.BG_CARD).pack(anchor='w')
            txt_val = entry.get('text', '')
            box = tk.Text(b, bg=T.BG_CARD, fg=T.TEXT, font=T.f(10), relief='flat', bd=0,
                          highlightthickness=0, wrap='word', height=_text_lines(txt_val),
                          padx=0, pady=0, cursor='arrow')
            box.insert('end', txt_val)
            box.config(state='disabled')
            box.pack(fill='x', pady=(T.S(6), T.S(10)))
            bar = tk.Frame(b, bg=T.BG_CARD)
            bar.pack(fill='x')
            if entry.get('audio_file'):
                af = entry['audio_file']
                K.RoundButton(bar, 'Écouter', lambda f=af: play_audio(f), 'secondary', height=30, size=9).pack(side='left')
                K.RoundButton(bar, 'Stop', stop_audio, 'ghost', height=30, size=9).pack(side='left', padx=(T.S(6), 0))
                re_btn = K.RoundButton(bar, 'Retranscrire', None, 'ghost', height=30, size=9)
                re_btn._command = lambda e=entry, tb=box, rb=re_btn: retranscribe(e, tb, rb)
                re_btn.pack(side='left', padx=(T.S(6), 0))

            def copy(text=txt_val):
                pyperclip.copy(text)
                show_msg('✓ Texte copié dans le presse-papier', T.SUCCESS)
            K.RoundButton(bar, 'Copier', copy, 'secondary', height=30, size=9).pack(side='right')

    refresh_list()
    return frame
