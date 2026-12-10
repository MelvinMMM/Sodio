"""
Lanceur graphique « Changer de microphone » — délègue à dialog_mic (thème Sodio).
"""
import os
import sys

PYTHON_DIR = os.path.dirname(os.path.abspath(__file__))
if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)

from dialog_mic import open_mic_dialog


if __name__ == '__main__':
    open_mic_dialog()
