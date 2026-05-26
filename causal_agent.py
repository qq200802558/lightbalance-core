"""因果代理兼容入口 — 转发到 app/causal_agent"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.causal_agent import CausalAgent, main

if __name__ == "__main__":
    main()
