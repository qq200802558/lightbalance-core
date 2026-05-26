"""捕获程序退出时的堆栈跟踪"""

import sys
import os
import atexit
import traceback

# 设置环境变量
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
os.environ['QT_SCALE_FACTOR'] = '1'
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['QT_DPI_AWARENESS'] = '0'

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)

def trace_exit():
    """在程序退出时打印堆栈跟踪"""
    print("\n" + "="*60)
    print("程序即将退出")
    print("="*60)
    print("堆栈跟踪:")
    traceback.print_stack()
    print("="*60 + "\n")
    
    # 写入日志文件
    with open("exit_trace.log", "w", encoding="utf-8") as f:
        f.write("\n" + "="*60 + "\n")
        f.write("程序退出时间: " + str(datetime.now()) + "\n")
        f.write("="*60 + "\n")
        f.write("堆栈跟踪:\n")
        traceback.print_stack(file=f)
        f.write("="*60 + "\n")

# 注册退出处理函数
atexit.register(trace_exit)

from datetime import datetime

print("启动应用程序...")

from app.gui_b import run

try:
    sys.exit(run())
except Exception as e:
    print(f"异常: {type(e).__name__}: {e}")
    traceback.print_exc()