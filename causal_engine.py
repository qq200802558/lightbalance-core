"""因果链引擎兼容入口 — 转发到 shared/causal_engine"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from shared.causal_engine import *
