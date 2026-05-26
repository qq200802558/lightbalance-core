#!/usr/bin/env python3
"""五元素 CLI 兼容入口 — 转发到 app/five_cli"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.five_cli import main

if __name__ == "__main__":
    main()
