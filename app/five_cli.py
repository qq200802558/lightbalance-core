#!/usr/bin/env python3
"""轻衡系统 CLI - 五元素闭环神经系统验证入口

用法：
  python -m app.five_cli "你好"
  python -m app.five_cli --status
  python -m app.five_cli --interactive
"""

import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.config import load_config
from core.five_elements import FiveElementsAgent


def print_status(agent: FiveElementsAgent):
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
    stats = agent.get_status().get('archive_stats', {})
    print("\n=== 归档统计 ===")
    print(f"总闭环数: {stats.get('total_loops', 0)}")
    print(f"已完成: {stats.get('completed', 0)}")
    print(f"中断: {stats.get('interrupted', 0)}")
    if stats.get('most_used_tools'):
        print(f"常用工具: {', '.join(stats['most_used_tools'][:5])}")


def query_memory(agent: FiveElementsAgent, query: str):
    results = agent.query_memory(query)
    print(f"\n=== 记忆查询: '{query}' ===")
    if not results:
        print("无相关记忆")
    else:
        for r in results:
            print(f"- {r.get('input_preview', 'N/A')[:80]}")


def test_loop(agent: FiveElementsAgent):
    print("\n=== 执行测试闭环 ===")
    print("测试输入: 查看系统状态")
    result = agent.chat("查看系统状态")
    print(f"\n结果: {result}")
    print("\n闭环完成，查看状态:")
    print_status(agent)


def interactive_mode(agent: FiveElementsAgent):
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

        result = agent.chat(user_input)
        print(f"\n{result}\n")


def print_dashboard(agent: FiveElementsAgent):
    """完整状态仪表盘"""
    from datetime import datetime
    from core.five_elements import get_log_keeper
    from core.five_elements.log_keeper import LogKeeper

    status = agent.get_status()
    print("=" * 60)
    print("  轻衡系统 · 完整状态仪表盘")
    print("=" * 60)

    print(f"\n📋 系统概况")
    print(f"  运行状态 : {'运行中' if status['running'] else '空闲'}")
    print(f"  当前时间 : {status.get('current_time', 'N/A')}")
    print(f"  会话开始 : {status.get('session_start_time', 'N/A')}")
    print(f"  LLM     : {status['current_provider']} ({'可用' if status['llm_available'] else '不可用'})")

    print(f"\n📊 任务队列")
    print(f"  待处理 : {status['pending_tasks']} 个")
    print(f"  运行中 : {status['running_tasks']} 个")
    print(f"  输入缓冲区 : {status['input_buffer_size']} 条")

    print(f"\n📦 归档统计")
    stats = status.get('archive_stats', {})
    print(f"  总闭环数 : {stats.get('total_loops', 0)}")
    print(f"  已完成   : {stats.get('completed', 0)}")
    print(f"  中断     : {stats.get('interrupted', 0)}")
    if stats.get('first_loop_time'):
        print(f"  首次归档 : {stats['first_loop_time']}")
    if stats.get('last_loop_time'):
        print(f"  最近归档 : {stats['last_loop_time']}")

    print(f"\n🔗 因果链")
    try:
        causal = agent.get_causal_chain_summary()
        if causal:
            print(f"  总节点数 : {causal.get('total_nodes', 0)}")
            print(f"  深度     : {causal.get('depth', 0)}")
            if causal.get('recent_nodes'):
                print(f"  最近节点 :")
                for node in causal['recent_nodes'][-5:]:
                    print(f"    [{node.get('type','?')}] {node.get('summary','')[:60]}")
    except Exception as e:
        print(f"  (因果链不可用: {e})")

    print(f"\n📝 最近日志")
    try:
        log_keeper = get_log_keeper()
        logs = log_keeper.get_recent_logs(limit=10)
        for log in logs[:5]:
            ts = log.get('timestamp', '')[:19] if log.get('timestamp') else ''
            layer = log.get('layer', '?')
            summary = log.get('data', {}).get('raw', '')[:60] if isinstance(log.get('data'), dict) else str(log.get('data', ''))[:60]
            print(f"  [{ts}] [{layer}] {summary}")
    except Exception:
        print("  (日志不可用)")

    print(f"\n{'=' * 60}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cfg = load_config()
    agent = FiveElementsAgent(cfg)
    command = sys.argv[1]

    if command == "--status":
        print_status(agent)
    elif command == "--dashboard":
        print_dashboard(agent)
    elif command == "--stats":
        print_stats(agent)
    elif command.startswith("--memory"):
        query = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else ""
        query_memory(agent, query)
    elif command == "--loop":
        test_loop(agent)
    elif command == "--interactive":
        interactive_mode(agent)
    elif command == "--monitor":
        from core.five_elements.monitor import get_monitor
        tail_mode = "--tail" in sys.argv
        compact_mode = "--compact" in sys.argv
        monitor = get_monitor(agent)
        monitor.run_dashboard(tail=tail_mode, compact=compact_mode)
    elif command.startswith("-"):
        print(f"未知参数: {command}")
        print(__doc__)
    else:
        result = agent.chat(" ".join(sys.argv[1:]))
        print(f"\n{result}\n")


if __name__ == "__main__":
    main()
