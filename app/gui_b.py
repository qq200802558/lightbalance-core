"""轻衡系统 B 界面 — 增强版聊天窗口（五元素闭环）

chat_window: FiveElementsAgent + 数据流可视化 + 工作流面板
启动命令:
  py -m app.gui_b
"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)


def run():
    """启动桌面聊天窗口（供 releases/vA/vB 调用）"""
    try:
        from ui.chat_window import run as _run
        _run()
    except ImportError as e:
        print(f"[ERROR] 导入模块失败: {e}")
        print("请确保已安装依赖: pip install pyside6")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] 启动失败: {e}")
        sys.exit(1)


def main():
    """与 run() 等价，提供别名"""
    run()


if __name__ == "__main__":
    main()
