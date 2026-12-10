"""
Catalogue universel et découverte dynamique des modèles Google Gemini pour Sodio.
Regroupe toutes les générations (aliases -latest, 3.x/4.x récents, 2.5 et 2.0 pour les
clés API antérieures) et fournit la configuration optimale sans réflexion (zero-thinking).
"""

# Catalogue complet couvrant toutes les générations (anciennes clés 2.0/2.5 et nouvelles 3.x/4.x)
CURATED_GEMINI_MODELS = [
    # Aliases automatiques recommandés
    'gemini-flash-lite-latest',
    'gemini-flash-latest',
    'gemini-pro-latest',
    # Série 3.5 / 3.6+ / 4 (derniers modèles)
    'gemini-3.5-flash-lite',
    'gemini-3.5-flash',
    'gemini-3.5-transcribe',
    'gemini-3.6-flash',
    'gemini-3.7-flash',
    'gemini-3.8-flash',
    'gemini-4-argon',
    'gemini-4-carbon',
    'gemini-4-hydrogen',
    'gemini-4-neon',
    # Série 3.0 / 3.1
    'gemini-3.1-flash-lite',
    'gemini-3.1-flash-lite-preview',
    'gemini-3-flash-preview',
    'gemini-3.1-pro-preview',
    # Série 2.5 (accessible aux clés API antérieures)
    'gemini-2.5-flash-lite',
    'gemini-2.5-flash',
    'gemini-2.5-pro',
    # Série 2.0 (legacy)
    'gemini-2.0-flash-lite',
    'gemini-2.0-flash',
]

# Chaîne de secours rapide et fiable si le modèle choisi renvoie 404/429/503
FALLBACK_MODELS = [
    'gemini-flash-lite-latest',
    'gemini-3.5-flash-lite',
    'gemini-3.1-flash-lite',
    'gemini-3-flash-preview',
    'gemini-2.5-flash-lite',
    'gemini-2.5-flash',
]

# Mots-clés des modèles non adaptés à la transcription audio -> texte
_EXCLUDED_TOKENS = (
    '-tts', 'image', 'nano-banana', 'embedding', 'imagen', 'veo',
    'robotics', 'computer-use', 'customtools', 'aqa', 'bisociate',
)

# Cache en mémoire du mode zero-thinking validé pour chaque modèle ('minimal' | 'budget0' | None)
_THINKING_MODE_CACHE = {}


def is_transcription_model(model_name):
    """Retourne True si le modèle Gemini est compatible transcription texte/audio."""
    low = (model_name or '').strip().lower()
    if 'gemini' not in low:
        return False
    return not any(tok in low for tok in _EXCLUDED_TOKENS)


def merge_model_lists(live_models=None, current_model=None):
    """Fusionne le catalogue complet, les modèles live de l'API et le modèle actif sans doublons."""
    ordered = []
    seen = set()

    def _add(name):
        clean = (name or '').strip().replace('models/', '')
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)

    # 1. Garder en tête les modèles du catalogue complet
    for m in CURATED_GEMINI_MODELS:
        _add(m)
    # 2. Ajouter automatiquement tout nouveau modèle futur détecté via l'API Google
    for m in (live_models or []):
        if is_transcription_model(m):
            _add(m)
    # 3. Préserver le modèle actuellement configuré même s'il est personnalisé
    if current_model:
        _add(current_model)
    return ordered


def fetch_available_gemini_models(api_key):
    """Interroge Google AI Studio (client.models.list) et retourne les modèles Gemini compatibles."""
    key = (api_key or '').strip()
    if not key or key == 'VOTRE_CLE_GEMINI_AI_STUDIO':
        return []
    from google import genai
    client = genai.Client(api_key=key)
    found = []
    for m in client.models.list():
        name = (getattr(m, 'name', '') or '').replace('models/', '').strip()
        actions = getattr(m, 'supported_actions', None) or []
        if actions and 'generateContent' not in actions:
            continue
        if is_transcription_model(name):
            found.append(name)
    return found


def get_thinking_strategies(model_name):
    """Retourne la liste ordonnée des modes zero-thinking à tenter pour ce modèle.

    - Gemini 3.x / 4.x / -latest : thinking_level=MINIMAL en priorité (budget=0 rejeté sur 3.5+)
    - Gemini 2.5 : thinking_budget=0 en priorité
    - Modèles 2.0 / 1.5 / transcribe : aucun thinking_config (non supporté)
    """
    if model_name in _THINKING_MODE_CACHE:
        cached = _THINKING_MODE_CACHE[model_name]
        return [cached] if cached is None else [cached, None]

    low = (model_name or '').lower()
    if any(tag in low for tag in ('transcribe', '2.0', '1.5', '1.0')):
        return [None]
    if '2.5' in low:
        return ['budget0', None]
    return ['minimal', 'budget0', None]


def build_thinking_config(types_module, mode):
    """Construit l'objet types.ThinkingConfig correspondant au mode demandé."""
    if mode is None:
        return None
    if mode == 'minimal' and hasattr(types_module, 'ThinkingLevel'):
        return types_module.ThinkingConfig(thinking_level=types_module.ThinkingLevel.MINIMAL)
    if mode == 'budget0':
        return types_module.ThinkingConfig(thinking_budget=0)
    return None


def remember_thinking_mode(model_name, mode):
    """Mémorise le mode zero-thinking validé pour éviter tout essai inutile aux appels suivants."""
    _THINKING_MODE_CACHE[model_name] = mode


def is_thinking_argument_error(err_text):
    """Détecte une erreur 400 liée à un paramètre ThinkingConfig incompatible avec ce modèle."""
    low = (err_text or '').lower()
    return ('400' in low or 'invalid_argument' in low) and (
        'thinking' in low or 'invalid argument' in low or 'budget' in low
    )


def ping_gemini_model(api_key, model_name):
    """Teste la clé et l'accès au modèle choisi avec le mode zéro-réflexion adapté."""
    import time
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key)
    t0 = time.perf_counter()
    last_err = None
    for mode in get_thinking_strategies(model_name):
        try:
            kw = dict(temperature=0.0, max_output_tokens=16)
            tc = build_thinking_config(types, mode)
            if tc is not None:
                kw['thinking_config'] = tc
            r = client.models.generate_content(
                model=model_name, contents='ping', config=types.GenerateContentConfig(**kw)
            )
            if r is not None:
                remember_thinking_mode(model_name, mode)
                return True, f'✓ {model_name} prêt ({time.perf_counter() - t0:.2f} s)'
        except Exception as exc:
            last_err = str(exc)
            if mode is not None and is_thinking_argument_error(last_err):
                continue
            break
    err = last_err or 'Réponse inattendue.'
    low = err.lower()
    if '404' in low or 'not_found' in low or 'no longer available' in low:
        return False, f'Modèle indisponible pour cette clé ({model_name})'
    if 'api_key_invalid' in low or '403' in low:
        return False, 'Clé API invalide ou accès refusé.'
    if '429' in low or 'resource_exhausted' in low:
        return False, 'Quota temporairement atteint sur ce modèle.'
    return False, f'Erreur : {err[:55]}'
