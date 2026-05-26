"""兼容层 — 指向 app/gui_b（增强版）"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from app.gui_b import run, main
