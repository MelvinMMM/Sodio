"""
Lanceur graphique « Changer le raccourci » — délègue à dialog_hotkey (thème Sodio).
"""
import os
import sys

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)

from dialog_hotkey import open_hotkey_dialog


if __name__ == '__main__':
    open_hotkey_dialog()
