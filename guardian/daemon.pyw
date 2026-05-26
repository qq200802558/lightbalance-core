#!/usr/bin/env python
"""轻衡守护 — 双击进托盘（无控制台窗口）"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from guardian.tray import run

if __name__ == "__main__":
    run()
