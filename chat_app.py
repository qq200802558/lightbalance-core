#!/usr/bin/env python3
"""GUI B 兼容入口 — 转发到 app/gui_b（增强版五元素）"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.gui_b import main

if __name__ == "__main__":
    main()
