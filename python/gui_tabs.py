"""
Façade des onglets du tableau de bord Sodio (Sonic-Audio).
Chaque onglet vit dans son propre module (< 250 lignes) : tab_general, tab_engines,
tab_lexique, tab_legal et gui_history.
"""
from tab_general import build_general_tab
from tab_engines import build_keys_tab
from tab_lexique import build_lexique_tab
from tab_legal import build_legal_tab
from tab_calls import build_calls_tab


def build_history_tab(parent, cfg=None):
    import gui_history
    return gui_history.build_history_tab(parent, cfg)
