#!/usr/bin/env python
"""vA 实例启动入口 — 设置身份后转发到主入口"""

import os
import sys

os.environ["INSTANCE_ID"] = "vA"
os.environ["PEER_PORT"] = "9002"

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

if __name__ == "__main__":
    from app.chat_app import run
    run()
