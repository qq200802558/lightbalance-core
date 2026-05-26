"""轻衡系统 B 界面 — 增强版聊天窗口（五元素闭环）

chat_window: FiveElementsAgent + 数据流可视化 + 工作流面板
启动命令:
  py -m app.gui_b
"""

import sys
import os

# 修复 Qt DPI 问题 - 必须在导入任何 PySide6 模块之前设置
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
os.environ['QT_SCALE_FACTOR'] = '1'
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['QT_DPI_AWARENESS'] = '0'


def run():
    """启动桌面聊天窗口（供 releases/vA/vB 调用）"""
    # 防重复启动检查
    from guardian.singleton import ensure_single_instance
    ensure_single_instance("lightbalance_gui_b")
    
    from guardian.error_dialog import setup_excepthook
    setup_excepthook("gui_b")

    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, ROOT_DIR)
    
    try:
        from ui.chat_window import run as _run
        ret = _run()
        return ret
    except ImportError as e:
        from guardian.error_dialog import show_error
        from guardian.error_channel import EC
        EC.emit_error("gui_b", f"缺少依赖模块: {e}")
        show_error("轻衡系统 · 启动失败", f"缺少依赖模块: {e}\n\npip install pyside6")
        return 1
    except Exception as e:
        from guardian.error_dialog import show_error
        from guardian.error_channel import EC
        import traceback as tb_mod
        EC.emit_error("gui_b", f"启动失败: {e}", tb_mod.format_exc())
        show_error("轻衡系统 · 启动失败", f"启动失败: {e}")
        return 1


def main():
    """与 run() 等价，提供别名"""
    return run()


if __name__ == "__main__":
    sys.exit(main())
