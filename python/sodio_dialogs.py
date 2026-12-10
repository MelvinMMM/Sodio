"""
Point d'entrée unique des fenêtres Sodio lancées depuis l'icône de la zone de notification.

Usage : pythonw sodio_dialogs.py <mic|hotkey|lexique|api>

Chaque fenêtre est un processus léger indépendant (tkinter seul) : le moteur de dictée
n'est jamais ralenti et aucun terminal n'apparaît.
"""
import os
import sys

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)


def main(argv):
    name = argv[1] if len(argv) > 1 else ''
    if name == 'mic':
        from dialog_mic import open_mic_dialog
        open_mic_dialog()
    elif name == 'hotkey':
        from dialog_hotkey import open_hotkey_dialog
        open_hotkey_dialog()
    elif name == 'lexique':
        from dialog_lexique import open_lexique_dialog
        open_lexique_dialog()
    elif name == 'api':
        from changer_cle_api import show_api_dialog
        show_api_dialog()


if __name__ == '__main__':
    main(sys.argv)
