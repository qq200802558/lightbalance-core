"""
轻衡系统 · 状态仪表盘
═══════════════════════════════════════
在终端中显示完整的系统运行时状态，
包括时间线、归档统计、五层状态、因果链概览。
═══════════════════════════════════════
"""

import sys
import os
import json
from datetime import datetime

_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.five_elements import FiveElementsAgent
from config import load_config


def print_line(char="─", width=60):
    print(f"  {char * width}")


def print_label(label, value, indent=2):
    print(f"{' ' * indent}{label}: {value}")


def show_dashboard():
    config = load_config()
    agent = FiveElementsAgent(config)
    status = agent.get_status()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print()
    print(f"  ╔{'═' * 50}╗")
    print(f"  ║  轻衡系统状态仪表盘              {now[-8:]} ║")
    print(f"  ╚{'═' * 50}╝")
    print()

    # ─── 时间线 ───
    print("  ┌── 时间线 ─────────────────────────────┐")
    print(f"  │  当前时间: {status.get('current_time', now)}")
    print(f"  │  会话开始: {status.get('session_start_time', 'N/A')}")
    stats = status.get("archive_stats", {})
    if stats.get("first_loop_time"):
        print(f"  │  首次归档: {stats['first_loop_time']}")
    if stats.get("last_loop_time"):
        print(f"  │  最近归档: {stats['last_loop_time']}")
    if stats.get("recent_loop_times"):
        recent = stats["recent_loop_times"]
        print(f"  │  最近5轮: {', '.join(recent)}")
    print("  └────────────────────────────────────────┘")
    print()

    # ─── 运行状态 ───
    print("  ┌── 运行状态 ───────────────────────────┐")
    run_status = "🟢 运行中" if status.get("running") else "⚪ 空闲"
    print(f"  │  运行: {run_status}")
    print(f"  │  算力引擎: {status.get('current_provider', 'N/A')}")
    print(f"  │  LLM: {'🟢 可用' if status.get('llm_available') else '🔴 不可用'}")
    print(f"  │  输入缓冲区: {status.get('input_buffer_size', 0)} 条")
    print(f"  │  紧急信号: {'🟡 有' if status.get('has_urgent') else '⚪ 无'}")
    print("  └────────────────────────────────────────┘")
    print()

    # ─── 归档统计 ───
    print("  ┌── 归档统计 ───────────────────────────┐")
    print(f"  │  总闭环数: {stats.get('total_loops', 0)} 轮")
    print(f"  │  已完成:   {stats.get('completed', 0)} 轮")
    print(f"  │  中断:     {stats.get('interrupted', 0)} 轮")
    if stats.get("most_used_tools"):
        tools = ", ".join(stats["most_used_tools"][:5])
        print(f"  │  常用工具: {tools}")
    if stats.get("recent_input_sample"):
        print(f"  │  最近输入: {stats['recent_input_sample'][:60]}")
    print("  └────────────────────────────────────────┘")
    print()

    # ─── 任务状态 ───
    print("  ┌── 任务队列 ───────────────────────────┐")
    print(f"  │  待处理: {status.get('pending_tasks', 0)} 个")
    print(f"  │  运行中: {status.get('running_tasks', 0)} 个")
    print("  └────────────────────────────────────────┘")
    print()

    # ─── 规则摘要 ───
    rules = status.get("rules_summary", {})
    if rules:
        print("  ┌── 规则管理 ───────────────────────────┐")
        for k, v in rules.items():
            val = str(v)[:50]
            print(f"  │  {k}: {val}")
        print("  └────────────────────────────────────────┘")
        print()

    # ─── 日志摘要 ───
    log = status.get("log_summary", {})
    if log:
        print("  ┌── 日志摘要 ───────────────────────────┐")
        for k, v in log.items():
            val = str(v)[:60]
            print(f"  │  {k}: {val}")
        print("  └────────────────────────────────────────┘")
        print()

    print(f"  {'═' * 52}")


def show_compact():
    """简洁版 - 一行状态"""
    config = load_config()
    agent = FiveElementsAgent(config)
    status = agent.get_status()
    stats = status.get("archive_stats", {})

    now = status.get("current_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    loops = stats.get("total_loops", 0)
    provider = status.get("current_provider", "?")
    running = "🟢" if status.get("running") else "⚪"

    print(f"{running} {now} | {provider} | 闭环: {loops} | LLM: {'🟢' if status.get('llm_available') else '🔴'} | 缓冲区: {status.get('input_buffer_size', 0)}")


def show_causal():
    """因果链状态 - 读取本地 causal_chain.json"""
    chain_path = os.path.join(_project_root, "causal_chain.json")
    if not os.path.exists(chain_path):
        print("  ⚠️  causal_chain.json 不存在")
        return
    try:
        with open(chain_path, "r", encoding="utf-8") as f:
            chain = json.load(f)
        nodes = chain.get("nodes", [])
        print(f"\n  ┌── 因果链状态 ──────────────────────────┐")
        print(f"  │  文件: causal_chain.json")
        print(f"  │  节点总数: {len(nodes)}")
        types = {}
        for n in nodes:
            types[n["type"]] = types.get(n["type"], 0) + 1
        type_str = ", ".join([f"{k}: {v}" for k, v in types.items()])
        print(f"  │  类型分布: {type_str}")
        if nodes:
            last = nodes[-1]
            print(f"  │  末端节点: {last['id']} [{last['type']}]")
            print(f"  │  末端时间: {last.get('timestamp', 'N/A')[:19]}")
            data_str = json.dumps(last["data"], ensure_ascii=False)[:80]
            print(f"  │  末端内容: {data_str}")
            first = nodes[0]
            print(f"  │  首个节点: {first['id']} ({first.get('timestamp', 'N/A')[:19]})")
        # 完整闭环检测
        complete = sum(1 for n in nodes if n.get("effect") is None and n.get("type") == "output")
        print(f"  │  完整闭环: {complete}")
        print("  └────────────────────────────────────────┘")
    except Exception as e:
        print(f"  ⚠️  读取因果链失败: {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "compact":
            show_compact()
        elif cmd == "causal":
            show_causal()
        else:
            print("用法: python status_dashboard.py [compact|causal]")
    else:
        show_dashboard()
        show_causal()
