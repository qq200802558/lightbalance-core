#!/usr/bin/env python
"""vB 实例启动入口 — 设置身份后启动 gui_b（增强版）"""

import os
import sys

os.environ["INSTANCE_ID"] = "vB"
os.environ["PEER_PORT"] = "9001"

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

if __name__ == "__main__":
    from guardian.singleton import ensure_single_instance
    ensure_single_instance(f"lightbalance_{os.environ['INSTANCE_ID']}")
    from app.gui_b import run
    run()
