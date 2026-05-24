#!/usr/bin/env python3
"""轻衡系统 CLI - 五元素闭环神经系统验证入口

用法：
  python five_cli.py "你好"                    ← 纯文本对话
  python five_cli.py --status                 ← 查看系统状态（含时间线）
  python five_cli.py --dashboard              ← 完整状态仪表盘（含因果链）
  python five_cli.py --stats                  ← 查看归档统计
  python five_cli.py --memory "关键词"         ← 查询记忆
  python five_cli.py --loop                    ← 执行一轮完整闭环测试
  python five_cli.py --interactive            ← 交互模式
  python five_cli.py --monitor                ← 实时监控面板（按 Ctrl+C 退出）
  python five_cli.py --monitor --tail         ← 仅日志尾随模式
  python five_cli.py --monitor --compact      ← 紧凑单行监控
"""

import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(ROOT))

from core.five_elements import FiveElementsAgent, FiveElementsCoordinator
from config import load_config


def print_status(agent: FiveElementsAgent):
    """打印系统状态"""
    status = agent.get_status()
    print("\n=== 轻衡系统 系统状态 ===")
    print(f"当前时间: {status.get('current_time', 'N/A')}")
    print(f"会话开始: {status.get('session_start_time', 'N/A')}")
    print(f"运行状态: {'运行中' if status['running'] else '空闲'}")
    print(f"输入缓冲区: {status['input_buffer_size']} 条")
    print(f"紧急信号: {'有' if status['has_urgent'] else '无'}")
    print(f"待处理任务: {status['pending_tasks']} 个")
    print(f"运行中任务: {status['running_tasks']} 个")
    print(f"LLM 可用: {'是' if status['llm_available'] else '否'}")
    print(f"当前 Provider: {status['current_provider']}")
    print()
    stats = status.get('archive_stats', {})
    print(f"总闭环数: {stats.get('total_loops', 0)}")
    print(f"已完成: {stats.get('completed', 0)}")
    print(f"中断: {stats.get('interrupted', 0)}")
    print(f"首次归档: {stats.get('first_loop_time', 'N/A')}")
    print(f"最近归档: {stats.get('last_loop_time', 'N/A')}")
    if stats.get('recent_loop_times'):
        print(f"最近5轮时间: {', '.join(stats['recent_loop_times'])}")


def print_stats(agent: FiveElementsAgent):
    """打印归档统计"""
    stats = agent.get_status().get('archive_stats', {})
    print("\n=== 归档统计 ===")
    print(f"总闭环数: {stats.get('total_loops', 0)}")
    print(f"已完成: {stats.get('completed', 0)}")
    print(f"中断: {stats.get('interrupted', 0)}")
    if stats.get('most_used_tools'):
        print(f"常用工具: {', '.join(stats['most_used_tools'][:5])}")


def query_memory(agent: FiveElementsAgent, query: str):
    """查询记忆"""
    results = agent.query_memory(query)
    print(f"\n=== 记忆查询: '{query}' ===")
    if not results:
        print("无相关记忆")
    else:
        for r in results:
            print(f"- {r.get('input_preview', 'N/A')[:80]}")


def test_loop(agent: FiveElementsAgent):
    """执行测试闭环"""
    print("\n=== 执行测试闭环 ===")
    print("测试输入: 查看系统状态")

    result = agent.chat("查看系统状态")

    print(f"\n结果: {result}")
    print("\n闭环完成，查看状态:")
    print_status(agent)


def interactive_mode(agent: FiveElementsAgent):
    """交互模式"""
    print("\n=== 轻衡系统 交互模式 ===")
    print("输入 'quit' 或 'exit' 退出")
    print("输入 'status' 查看系统状态")
    print("输入 'stats' 查看归档统计")
    print()

    while True:
        try:
            user_input = input("用户> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n退出")
            break

        if not user_input:
            continue

        if user_input.lower() in ('quit', 'exit', '退出'):
            print("再见")
            break

        if user_input.lower() == 'status':
            print_status(agent)
            continue

        if user_input.lower() == 'stats':
            print_stats(agent)
            continue

        if user_input.lower() == 'clear':
            agent = FiveElementsAgent(load_config())
            print("系统已重置")
            continue

        print("\n处理中...")
        result = agent.chat(user_input)
        print(f"\n结果: {result}\n")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    command = sys.argv[1]

    if command == "--status":
        cfg = load_config()
        agent = FiveElementsAgent(cfg)
        print_status(agent)
        return

    if command == "--dashboard":
        from status_dashboard import show_dashboard, show_causal
        show_dashboard()
        show_causal()
        return

    if command == "--stats":
        cfg = load_config()
        agent = FiveElementsAgent(cfg)
        print_stats(agent)
        return

    if command == "--memory" and len(sys.argv) >= 3:
        cfg = load_config()
        agent = FiveElementsAgent(cfg)
        query_memory(agent, sys.argv[2])
        return

    if command == "--loop":
        cfg = load_config()
        agent = FiveElementsAgent(cfg)
        test_loop(agent)
        return

    if command == "--monitor":
        from terminal_monitor import MonitorPanel, tail_mode, compact_mode
        if len(sys.argv) > 2 and sys.argv[2] in ("--tail", "-t"):
            tail_mode()
        elif len(sys.argv) > 2 and sys.argv[2] in ("--compact", "-c"):
            compact_mode()
        else:
            panel = MonitorPanel()
            panel.run()
        return

    if command == "--interactive":
        cfg = load_config()
        agent = FiveElementsAgent(cfg)
        interactive_mode(agent)
        return

    user_input = command
    if len(sys.argv) > 2:
        user_input = " ".join(sys.argv[1:])

    cfg = load_config()
    agent = FiveElementsAgent(cfg)

    print(f"\n用户: {user_input}")
    print("\n处理中...")

    result = agent.chat(user_input)
    print(f"\n结果: {result}")


if __name__ == "__main__":
    main()
