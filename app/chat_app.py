#!/usr/bin/env python
"""轻衡系统 - 桌面聊天客户端启动脚本"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

def main():
    """启动桌面聊天窗口"""
    try:
        from ui.chat_window import run
        run()
    except ImportError as e:
        print(f"[ERROR] 导入模块失败: {e}")
        print("请确保已安装依赖: pip install pyside6")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] 启动失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
