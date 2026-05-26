"""进化引擎 CLI — 查看差分状态、趋势、手动触发

用法：
  python -m core.evolution status         查看当前差分状态
  python -m core.evolution trends         查看累积趋势
  python -m core.evolution history        查看最近差分轮次
  python -m core.evolution watch          持续监控（每5秒刷新）
"""

import sys
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def cmd_status():
    from core.evolution.diff_sensor import AggregatedDiffSensor
    sensor = AggregatedDiffSensor()
    print("=" * 55)
    print("  差分感知器 · 实时状态")
    print("=" * 55)
    signals = sensor.collect_all()
    for s in signals:
        icon = "⚠️" if s.triggered else "✓"
        print(f"\n  {icon} [{s.dimension}]")
        print(f"     幅度: {s.magnitude:.4f}  (阈值: {s.threshold})")
        print(f"     触发: {'是' if s.triggered else '否'}")
        print(f"     证据: {s.evidence[:100]}")
    print(f"\n  - 触发维度: {sum(1 for s in signals if s.triggered)}/{len(signals)}")
    print("=" * 55)


def cmd_trends():
    from core.evolution.diff_history import get_summary, get_recent_cycles
    print("=" * 55)
    print("  差分趋势 · 累积数据")
    print("=" * 55)
    print()
    print(get_summary())
    print()
    cycles = get_recent_cycles(5)
    print(f"  最近 {len(cycles)} 轮:")
    for c in reversed(cycles):
        ts = c.get("timestamp", "?")
        triggered = sum(1 for s in c.get("signals", []) if s.get("triggered", False))
        total = len(c.get("signals", []))
        print(f"    [{ts[:19]}] 触发 {triggered}/{total}")
    print("=" * 55)


def cmd_history():
    from core.evolution.diff_history import get_recent_cycles
    cycles = get_recent_cycles(20)
    print(f"历史差分记录: {len(get_recent_cycles(10000))} 轮")
    print(f"最近 20 轮:")
    for c in reversed(cycles):
        ts = c.get("timestamp", "?")
        triggered = sum(1 for s in c.get("signals", []) if s.get("triggered", False))
        total = len(c.get("signals", []))
        loop_id = c.get("loop_id", "")
        print(f"  [{ts[:19]}] {loop_id} 触发 {triggered}/{total}")


def cmd_watch():
    from core.evolution.diff_sensor import AggregatedDiffSensor
    sensor = AggregatedDiffSensor()
    print("持续监控中 (按 Ctrl+C 停止)...")
    try:
        while True:
            signals = sensor.collect_all()
            triggered = [s for s in signals if s.triggered]
            ts = time.strftime("%H:%M:%S")
            if triggered:
                dims = ", ".join(s.dimension for s in triggered)
                print(f"[{ts}] ⚠️ 触发: {dims}")
            else:
                print(f"[{ts}] ✓ 正常")
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n停止监控")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1]
    if cmd == "status":
        cmd_status()
    elif cmd == "trends":
        cmd_trends()
    elif cmd == "history":
        cmd_history()
    elif cmd == "watch":
        cmd_watch()
    else:
        print(f"未知命令: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()
