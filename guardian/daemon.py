#!/usr/bin/env python3
"""守护终端入口 — 转发到 tray.py（终端调试用）"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from guardian.tray import run

if __name__ == "__main__":
    run()
