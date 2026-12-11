# Sodio (Sonic-Audio) — V2

<p align="center">
  <img src="assets/sodio_logo.png" alt="Sodio Logo" width="180" style="border-radius: 24px; box-shadow: 0 8px 32px rgba(157, 78, 221, 0.4);" />
  <br>
  <em>Application Windows ultra-rapide de dictée vocale & transcription Audio PC — Version 2.2</em>
</p>

---

Application Windows de dictée vocale instantanée conçue pour capturer et retranscrire la parole en texte directement à l'emplacement du curseur dans n'importe quel logiciel.

Propulsée par un double moteur d'intelligence artificielle :
1. **Local Whisper (Par défaut) :** Exécution 100% locale sur la machine (accélération GPU NVIDIA CUDA float16 ou CPU INT8 via `faster-whisper`), garantissant une réponse quasi-instantanée, zéro latence réseau, zéro quota et une confidentialité absolue hors-ligne.
2. **Google Gemini Flash-Lite :** Moteur cloud multimodal connecté pour utilisation distante ou fallback.

* **Compatibilité :** Windows 10 / 11 uniquement (non compatible macOS)
* **Auteur :** Melvin Mateta
* **Portfolio :** [https://melvinmateta.netlify.app/](https://melvinmateta.netlify.app/)

---

## Nouveautés de la V2

* **Refonte complète de l'interface (UI lissée) :** Nouveau kit graphique anti-aliasé (cartes arrondies, boutons à fondu, interrupteurs animés, menus déroulants arrondis), rendu net sur écrans haute densité (DPI), icônes vectorielles `Segoe Fluent Icons` et barre de titre sombre native Windows 11.
* **Pilule flottante dynamique transparente (Win32 Layered) :** Remplacement de l'ancien carré par une pilule translucide sans bord crénelé (`UpdateLayeredWindow` per-pixel alpha), click-through, 0 % CPU au repos, avec **5 barres d'onde réactives en temps réel à la voix** (rouge) et une onde dorée fluide pendant la transcription (jaune/or).
* **Zéro terminal depuis les icônes cachées :** Toutes les actions de la zone de notification (changement de micro, capture du raccourci clavier, gestion du lexique, clé API Gemini) ouvrent désormais des fenêtres natives aux couleurs de Sodio.
* **Optimisation & isolation des processus :** Chaque fenêtre tourne dans un processus léger indépendant (`pythonw.exe`) pour garantir zéro ralentissement sur le moteur de dictée Whisper CUDA, avec tests de vitesse/API asynchrones et synchronisation à chaud.

---

## Caractéristiques Principales

* **Vitesse Instantanée :** Traitement in-memory ultra-rapide (< 0.3s sur GPU NVIDIA CUDA).
* **100% Souverain & Hors-Ligne :** Aucune dépendance aux serveurs distants en mode local Whisper.
* **Déclenchement Global :** Raccourci clavier universel non-bloquant (`F4` par défaut, personnalisable) sans voler le focus de la fenêtre active.
* **Pilule HUD Dynamique :** Indicateur flottant transparent et réactif à la voix (rouge = dictée, bleu = audio PC / appel, jaune/or = transcription), 0 % CPU au repos.
* **System Tray Windows :** Intégration complète dans la zone de notification avec menu contextuel et fenêtres de configuration dédiées.
* **Lexique Personnalisé :** Retranscription fidèle du vocabulaire technique, noms propres, acronymes et termes spécifiques avec amorçage Whisper.
* **Tableau de Bord Moderne V2 :** Interface sombre Violet & Or pour piloter les moteurs IA, régler le micro, tester la vitesse et gérer le vocabulaire.
* **Transcription Audio PC & Appels (WASAPI Loopback) :** Capture directement la sortie audio de Windows (vidéos YouTube, podcasts, tutoriels, réunions, appels) avec ou sans votre microphone en parallèle (`Toi` / `Interlocuteur`) via raccourci dédié (`F6` par défaut), pour obtenir une transcription chronologique stockée en texte seul sans audio lourd ni collage automatique.
* **Historique Local (24h) :** Réécoute des dictées, réinjection, retranscription à la demande et copie en un clic, avec purge automatique quotidienne.

---

## Stack Technique

* **Langage & Runtime :** Python 3.10+ (compatible `pythonw.exe` pour exécution silencieuse en arrière-plan).
* **IA Locale :** `faster-whisper` (CTranslate2, CUDA 12, CuDNN, INT8 / FP16).
* **IA Cloud :** Google Gemini Flash-Lite multimodal (`google-genai` / REST API).
* **Audio & Capture :** `sounddevice` (enregistrement in-memory 16 kHz mono + analyse temps réel du niveau vocal), `scipy` / `wave`.
* **Interface Graphique & HUD :** `tkinter` + `Pillow` (composants arrondis anti-aliasés sur mesure), Win32 Layered API (`UpdateLayeredWindow` per-pixel alpha), `pystray` (System Tray Windows).
* **Interactions Windows :** `keyboard` (hook global low-level), `pyperclip` et simulation de frappe pour l'injection directe.

---

## Démarrage Rapide

### 1. Installation des dépendances

```bash
pip install -r requirements.txt
```

### 2. Lancement de l'application

* **Lancement discret (recommandé) :** Double-cliquez sur `lancer_silencieux.vbs` ou utilisez le raccourci sur le Bureau.
* **Lancement avec console :** Double-cliquez sur `lancer_sodio.bat` pour visualiser les logs en direct.
* **Arrêt de l'application :** Exécutez `arreter_sodio.bat` ou quittez depuis le menu de l'icône dans la zone de notification.

### 3. Utilisation au quotidien

1. Placez votre curseur dans n'importe quel champ de saisie (navigateur, éditeur de code, traitement de texte, messagerie, etc.).
2. Appuyez sur le raccourci clavier (**F4** par défaut).
3. Dictez naturellement votre texte.
4. Réappuyez sur le raccourci : le texte transcrit et ponctué est injecté directement à la position du curseur.

---

## Structure du Projet

```text
Sodio/
  assets/                  # Identité visuelle (logo, icônes ICO & PNG)
  config/                  # Configuration active et lexique de mots-clés
  history/                 # Journal local et flux audio temporaires (purge 24h)
  python/                  # Moteur applicatif Python
    run.py                 # Lanceur principal avec verrou PID mono-instance
    main.py                # Orchestrateur central et écoute globale
    win_hotkeys.py         # Raccourcis noyau Win32 (RegisterHotKey) & réarmement après Win+L / veille
    transcriber.py         # Moteur de transcription (Whisper Local CUDA / Gemini zéro-réflexion)
    gemini_models.py       # Catalogue multi-générations Gemini, découverte API live et ThinkingConfig
    audio_recorder.py      # Capture audio in-memory 16 kHz (+ tap non-bloquant pour les appels)
    call_recorder.py       # Capture double piste synchronisée (Micro + Son PC WASAPI Loopback)
    call_transcriber.py    # Transcription chronologique Toi / Interlocuteur et déduplication d'écho
    call_history.py        # Stockage texte seul des appels (history/calls.json) et passerelle IPC
    tab_calls.py           # Onglet Dashboard « Appels & Audio PC » (copie & export .txt)
    injector.py            # Injection du texte transcrit au curseur
    floating_hud.py        # Pilule flottante transparente Win32 réactive à la voix (0 % CPU au repos)
    hud_renderer.py        # Rendu anti-aliasé PIL/NumPy de la pilule dynamique (Rouge / Or)
    hud_win32.py           # Déclarations Win32 Layered Window (per-pixel alpha, click-through)
    tray_app.py            # Icône et menu dans la zone de notification Windows
    gui_app.py             # Tableau de bord principal
    gui_tabs.py            # Façade des onglets (tab_general, tab_engines, tab_lexique, tab_legal)
    gui_history.py         # Visualiseur et lecteur d'historique des dictées
    ui_theme.py            # Thème Violet & Or, DPI haute densité et barre Windows 11 sombre
    ui_kit.py              # Composants anti-aliasés (cartes arrondies, boutons à fondu)
    ui_controls.py         # Contrôles stylés (interrupteurs, menus déroulants, champs, gabarits)
    sodio_dialogs.py       # Lanceur des fenêtres rapides (micro, raccourci, lexique, clé API)
    dialog_mic.py          # Fenêtre « Changer de microphone »
    dialog_hotkey.py       # Fenêtre « Changer le raccourci »
    dialog_lexique.py      # Fenêtre « Lexique personnel »
    history_manager.py     # Gestion de l'historique local et purge automatique
    lexique_manager.py     # Gestion du lexique et des termes personnalisés
    sound_effects.py       # Gestion des retours sonores (optionnel)
  lancer_silencieux.vbs    # Lancement furtif en arrière-plan
  lancer_sodio.bat         # Lancement avec fenêtre de logs
  arreter_sodio.bat        # Arrêt complet et propre de Sodio
```

---

## Sécurité & Confidentialité

* En mode **Local Whisper**, toutes les données audio et transcriptions restent 100% locales sur votre machine. Aucun paquet n'est envoyé sur internet.
* En mode **Cloud Gemini**, les requêtes transitent directement via l'API officielle Google AI Studio avec votre clé privée.
* Les fichiers de configuration sensibles (`config.json`), l'historique et les enregistrements sont exclus du suivi Git via `.gitignore`.
* Les enregistrements audio conservés pour consultation locale sont automatiquement supprimés après 24 heures, et les fichiers audio temporaires du mode Audio PC sont supprimés immédiatement après transcription.
* **Usage responsable (Audio PC & Appels) :** Si vous utilisez la capture audio pour retranscrire un appel ou une réunion avec d'autres personnes, pensez à prévenir vos interlocuteurs et à recueillir leur consentement au préalable, conformément à la réglementation en vigueur.
