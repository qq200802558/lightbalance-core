#!/usr/bin/env python
"""⚡ 轻衡系统 — 唯一启动入口

双击运行 → 守护程序进系统托盘 → 右键菜单管理一切。
.pyw 后缀 = 无控制台窗口。
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from guardian.tray import run

if __name__ == "__main__":
    run()
