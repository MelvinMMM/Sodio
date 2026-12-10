"""
Fenêtre de configuration de la clé API Google Gemini — thème Sodio (Violet & Or).
"""
import os
import sys
import webbrowser
import threading
import tkinter as tk

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)

import ui_theme as T
import ui_kit as K


def load_current_key():
    return T.load_json(T.CONFIG_PATH).get('api_key', '')


def save_api_key(new_key):
    cfg = T.load_json(T.CONFIG_PATH)
    cfg['api_key'] = new_key.strip()
    cfg.setdefault('model_name', 'gemini-flash-lite-latest')
    cfg.setdefault('hotkey', 'f4')
    T.save_json(T.CONFIG_PATH, cfg)


def test_gemini_key(key):
    """Teste rapidement la clé API avec un appel léger."""
    if not key or key.strip() in ['VOTRE_CLE_GEMINI_AI_STUDIO', '']:
        return False, "La clé ne peut pas être vide."
    try:
        from google import genai
        client = genai.Client(api_key=key.strip())
        response = client.models.generate_content(model='gemini-flash-lite-latest', contents='ping')
        if response and response.text:
            return True, "✓ Clé valide — connexion à Gemini Flash-Lite réussie."
        return False, "Réponse inattendue de Gemini."
    except Exception as e:
        err = str(e)
        if "API_KEY_INVALID" in err or "400" in err:
            return False, "Clé invalide (vérifie-la sur Google AI Studio)."
        if "PERMISSION_DENIED" in err or "403" in err:
            return False, "Accès refusé (vérifie tes autorisations)."
        return False, f"Erreur : {err[:80]}"


def show_api_dialog():
    if not T.acquire_single_instance('api'):
        return
    root = T.create_window('Sodio — Clé API Gemini', 580, 470)
    K.build_header(root, 'Clé API Gemini', 'Configuration de ta clé personnelle Google AI Studio')
    footer = K.build_footer(root)
    body = tk.Frame(root, bg=T.BG_MAIN, padx=T.S(22), pady=T.S(18))
    body.pack(fill='both', expand=True)

    tk.Label(body, text="Ta clé reste stockée localement dans config.json et utilise ton quota\n"
                        "gratuit Google AI Studio.", font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_MAIN,
             justify='left').pack(anchor='w', pady=(0, T.S(14)))
    tk.Label(body, text='Clé API Google Gemini', font=T.f(10, 'bold'), fg=T.TEXT,
             bg=T.BG_MAIN).pack(anchor='w', pady=(0, T.S(8)))

    key_var = tk.StringVar(value=load_current_key())
    row = tk.Frame(body, bg=T.BG_MAIN)
    row.pack(fill='x')
    masked = [True]

    def toggle_mask():
        masked[0] = not masked[0]
        entry_card.entry.configure(show='•' if masked[0] else '')
        btn_eye.set_text('Afficher' if masked[0] else 'Masquer')

    btn_eye = K.RoundButton(row, 'Afficher', toggle_mask, 'secondary', height=40)
    btn_eye.pack(side='right', padx=(T.S(10), 0))
    entry_card = K.make_entry(row, key_var, show='•', mono=True)
    entry_card.pack(side='left', fill='x', expand=True)

    status = tk.Label(body, text='', font=T.f(9), fg=T.TEXT_MUTED, bg=T.BG_MAIN,
                      justify='left', wraplength=T.S(520))
    status.pack(anchor='w', pady=(T.S(12), T.S(10)))

    actions = tk.Frame(body, bg=T.BG_MAIN)
    actions.pack(fill='x')

    def on_test():
        status.config(text='Test de connexion en cours…', fg=T.GOLD)

        def _do():
            ok, msg = test_gemini_key(key_var.get().strip())
            root.after(0, lambda: status.config(text=msg, fg=T.SUCCESS if ok else T.DANGER))
        threading.Thread(target=_do, daemon=True).start()

    K.RoundButton(actions, 'Tester la clé', on_test, 'secondary').pack(side='left')
    K.RoundButton(actions, 'Obtenir une clé gratuite ↗',
                  lambda: webbrowser.open('https://aistudio.google.com/app/apikey'),
                  'ghost').pack(side='left', padx=(T.S(8), 0))

    def on_save():
        save_api_key(key_var.get())
        status.config(text='✓ Clé API enregistrée', fg=T.SUCCESS)
        root.after(700, root.destroy)

    K.RoundButton(footer, 'Enregistrer', on_save, 'primary').pack(side='right')
    K.RoundButton(footer, 'Annuler', root.destroy, 'secondary').pack(side='right', padx=(0, T.S(8)))
    entry_card.entry.bind('<Return>', lambda e: on_save())
    root.bind('<Escape>', lambda e: root.destroy())

    T.show_window(root)
    entry_card.entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    show_api_dialog()
