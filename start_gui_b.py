"""轻衡系统 B 界面 - 修复 DPI 问题的入口脚本

必须在导入任何 PySide6 模块之前设置环境变量！
"""

import sys
import os

# 必须在导入任何 PySide6 之前设置这些环境变量
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
os.environ['QT_SCALE_FACTOR'] = '1'
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['QT_DPI_AWARENESS'] = '0'

# 添加项目路径
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)

# 防重复启动检查
from guardian.singleton import ensure_single_instance
ensure_single_instance("lightbalance_gui_b")

# 现在可以安全地导入其他模块
from app.gui_b import run

if __name__ == "__main__":
    sys.exit(run())