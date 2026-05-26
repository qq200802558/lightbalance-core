#!/usr/bin/env python3
"""GUI A 兼容入口 — 转发到 app/gui_a（经典三栏）"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.gui_a import run

if __name__ == "__main__":
    run()
