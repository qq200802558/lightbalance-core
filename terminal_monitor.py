"""
轻衡系统 · 实时监控终端面板
═══════════════════════════════════════
在终端中持续刷新显示系统内部完整运转状态。

用法：
  python terminal_monitor.py              ← 完整监控面板
  python terminal_monitor.py --compact    ← 精简模式
  python terminal_monitor.py --tail       ← 仅日志尾随

快捷键（面板聚焦时）：
  Ctrl+C  退出
═══════════════════════════════════════
"""

import sys
import os
import json
import time
from datetime import datetime
from collections import deque

_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.five_elements import FiveElementsAgent
from config import load_config
from core.five_elements.monitor import get_monitor

# ─── 颜色常量（Windows Terminal 支持 ANSI） ─────────────────

class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BG_RED = "\033[101m"
    BG_GREEN = "\033[102m"
    BG_BLUE = "\033[104m"
    BG_DARK = "\033[40m"

    # 按层级的颜色
    LAYER = {
        "input": CYAN,
        "center": MAGENTA,
        "action": YELLOW,
        "output": GREEN,
        "archive": BLUE,
        "error": RED,
    }

    LAYER_ICON = {
        "input": "📥",
        "center": "🧠",
        "action": "⚡",
        "output": "💬",
        "archive": "📦",
        "error": "❌",
    }


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def format_time(ts: str) -> str:
    """截取时间字符串中的 HH:MM:SS"""
    try:
        if "T" in ts:
            return ts.split("T")[1][:8]
        return ts[-8:]
    except Exception:
        return ts


# ─── 监控面板 ──────────────────────────────────────────

class MonitorPanel:
    """终端实时监控面板"""

    def __init__(self):
        self._agent = None
        self._monitor = get_monitor()
        self._last_status = {}
        self._event_buffer = deque(maxlen=20)
        self._running = True

        # 当前正在处理的操作
        self._current_operation = ""
        self._current_detail = ""
        self._last_refresh = time.time()

    def _init_agent(self):
        """延迟初始化 agent"""
        if self._agent is None:
            config = load_config()
            self._agent = FiveElementsAgent(config)
            # 注册监控订阅：新事件立即进入显示缓冲区
            self._monitor.subscribe(self._on_event)

    def _on_event(self, event):
        """监控事件回调"""
        ts = format_time(event.timestamp)
        layer = event.layer
        icon = Color.LAYER_ICON.get(layer, "📋")
        color = Color.LAYER.get(layer, Color.WHITE)
        summary = event.summary[:120]

        line = f"{color}{icon} [{ts}] [{layer.upper():7}] {summary}{Color.RESET}"
        self._event_buffer.append(line)

        # 更新当前操作
        if layer in ("input", "center", "action", "output"):
            self._current_operation = f"{icon} {layer.upper()}: {summary[:80]}"
            self._current_detail = event.detail[:500]
        elif layer == "error":
            self._current_operation = f"{Color.RED}❌ 错误: {summary}{Color.RESET}"

    # ─── 各区域渲染 ─────────────────────────────────

    def _render_header(self):
        """渲染顶部标题"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"{Color.BOLD}{Color.CYAN}╔{'═'*70}╗{Color.RESET}",
            f"{Color.BOLD}{Color.CYAN}║  轻衡系统 · 实时监控面板{' ' * 30}{now}{' ' * 8}║{Color.RESET}",
            f"{Color.BOLD}{Color.CYAN}╚{'═'*70}╝{Color.RESET}",
        ]
        return "\n".join(lines)

    def _render_status(self):
        """渲染系统状态区域"""
        if not self._agent:
            return f"  {Color.DIM}系统未初始化...{Color.RESET}\n"

        try:
            status = self._agent.get_status()
            self._last_status = status
        except Exception:
            status = self._last_status

        stats = status.get("archive_stats", {})
        total_loops = stats.get("total_loops", 0)
        current_time = status.get("current_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        session_start = status.get("session_start_time", "?")
        provider = status.get("current_provider", "?")
        llm_status = "🟢 可用" if status.get("llm_available") else "🔴 不可用"
        run_status = "🟢 运行中" if status.get("running") else "⚪ 空闲"
        first_loop = stats.get("first_loop_time", "")
        last_loop = stats.get("last_loop_time", "")
        recent_times = stats.get("recent_loop_times", [])
        errors = status.get("log_summary", {}).get("errors", 0)

        monitor_stats = self._monitor.get_stats()
        event_count = monitor_stats.get("total_events", 0)
        by_layer = monitor_stats.get("by_layer", {})

        lines = [
            f"{Color.BOLD}┌─ 运行状态 {'─'*57}┐{Color.RESET}",
            f"  {Color.CYAN}运行状态:{Color.RESET} {run_status}    {Color.CYAN}算力引擎:{Color.RESET} {provider}    {Color.CYAN}LLM:{Color.RESET} {llm_status}",
            f"  {Color.CYAN}总闭环数:{Color.RESET} {total_loops} 轮    {Color.CYAN}会话开始:{Color.RESET} {format_time(session_start) if session_start != '?' else '?'}",
            f"  {Color.CYAN}实时事件:{Color.RESET} {event_count} 条    {Color.CYAN}缓冲区:{Color.RESET} {len(self._event_buffer)} 条    {Color.CYAN}错误:{Color.RESET} {errors if errors else 0}",
            f"",
            f"  {Color.DIM}首次归档:{Color.RESET} {format_time(first_loop) if first_loop else 'N/A'}    {Color.DIM}最近归档:{Color.RESET} {format_time(last_loop) if last_loop else 'N/A'}",
            f"  {Color.DIM}最近闭环:{Color.RESET} {' → '.join([format_time(t) for t in recent_times]) if recent_times else 'N/A'}",
        ]

        # 各层级事件计数
        if by_layer:
            parts = []
            for l in ["input", "center", "action", "output", "archive", "error"]:
                c = by_layer.get(l, 0)
                icon = Color.LAYER_ICON.get(l, "·")
                clr = Color.LAYER.get(l, Color.WHITE)
                if c:
                    parts.append(f"{clr}{icon} {l}:{c}{Color.RESET}")
            if parts:
                lines.append(f"  {' | '.join(parts)}")

        lines.append(f"{Color.BOLD}└{'─'*68}┘{Color.RESET}")
        return "\n".join(lines)

    def _render_current_operation(self):
        """渲染当前操作区"""
        if not self._current_operation:
            return f"{Color.BOLD}{Color.DIM}┌─ 当前操作 {'─'*56}┐{Color.RESET}\n  ⏳ 等待新一轮闭环...\n{Color.BOLD}{Color.DIM}└{'─'*68}┘{Color.RESET}\n"

        op = self._current_operation[:100]
        detail_lines = self._current_detail.split("\n")
        detail_str = "\n".join([f"  {d[:120]}" for d in detail_lines[:5]])

        lines = [
            f"{Color.BOLD}┌─ 当前操作 {'─'*56}┐{Color.RESET}",
            f"  {op}",
        ]
        if detail_str:
            lines.append(f"  {Color.DIM}───{Color.RESET}")
            lines.append(f"  {Color.DIM}{detail_str}{Color.RESET}")
        lines.append(f"{Color.BOLD}└{'─'*68}┘{Color.RESET}")
        return "\n".join(lines)

    def _render_log_feed(self):
        """渲染实时日志区域"""
        lines = [f"{Color.BOLD}┌─ 实时日志流 ({len(self._event_buffer)} 条) {'─'*42}┐{Color.RESET}"]

        events = list(self._event_buffer)
        start = max(0, len(events) - 14)  # 最多显示14条保持可见
        for event in events[start:]:
            lines.append(f"  {event}")

        # 如果缓冲区为空，显示提示
        if not events:
            lines.append(f"  {Color.DIM}尚无事件，等待系统活动或尾随历史日志...{Color.RESET}")

        fill = max(0, 16 - len(events[start:]))
        for _ in range(fill):
            lines.append(f"  {Color.DIM}·{Color.RESET}")

        lines.append(f"{Color.BOLD}└{'─'*68}┘{Color.RESET}")
        return "\n".join(lines)

    def _render_footer(self):
        """渲染底部提示"""
        return (
            f"{Color.DIM}  Ctrl+C 退出  |  刷新间隔 1s  |  "
            f"事件缓冲区: {len(self._event_buffer)}/{self._event_buffer.maxlen}{Color.RESET}"
        )

    def _refresh(self):
        """刷新整个面板"""
        clear_screen()
        parts = [
            self._render_header(),
            self._render_status(),
            self._render_current_operation(),
            self._render_log_feed(),
            self._render_footer(),
        ]
        print("\n".join(parts))

    def run(self):
        """运行监控面板主循环"""
        self._init_agent()
        try:
            while self._running:
                self._refresh()
                time.sleep(1)
        except KeyboardInterrupt:
            self._running = False
        finally:
            clear_screen()
            print(f"{Color.GREEN}监控面板已退出{Color.RESET}")

    def stop(self):
        self._running = False


# ─── 日志尾随模式 ─────────────────────────────────────

def tail_mode():
    """简洁的日志尾随模式"""
    monitor = get_monitor()
    config = load_config()
    agent = FiveElementsAgent(config)
    print(f"{Color.GREEN}📋 日志尾随模式 - 实时显示系统活动{Color.RESET}")
    print(f"{Color.DIM}按 Ctrl+C 退出{Color.RESET}\n")
    try:
        while True:
            events = monitor.get_recent(5)
            for event in events[-1:]:
                ts = format_time(event.timestamp)
                icon = Color.LAYER_ICON.get(event.layer, "·")
                clr = Color.LAYER.get(event.layer, Color.WHITE)
                print(f"{clr}{icon} [{ts}] [{event.layer.upper():7}] {event.summary[:120]}{Color.RESET}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print(f"\n{Color.GREEN}尾随模式已退出{Color.RESET}")


# ─── 紧凑模式 ──────────────────────────────────────────

def compact_mode():
    """紧凑单行状态"""
    monitor = get_monitor()
    config = load_config()
    agent = FiveElementsAgent(config)
    print(f"{Color.GREEN}📊 紧凑监控模式 - 按 Ctrl+C 退出{Color.RESET}\n")
    try:
        while True:
            try:
                status = agent.get_status()
                stats = status.get("archive_stats", {})
                loops = stats.get("total_loops", 0)
                monitor_stats = monitor.get_stats()
                events = monitor_stats.get("total_events", 0)
                errors = monitor_stats.get("errors", 0)
                ts = status.get("current_time", "")[-8:]
                provider = status.get("current_provider", "?")[:8]
                running = "🟢" if status.get("running") else "⚪"
                llm = "🟢" if status.get("llm_available") else "🔴"

                recent = monitor.get_recent(3)
                activity = ""
                for e in reversed(recent):
                    icon = Color.LAYER_ICON.get(e.layer, "·")
                    activity = f"{icon} {e.summary[:60]}"

                print(f"\r{running} {ts} | {provider} | 闭环:{loops} | 事件:{events} | 错误:{errors} | 最近: {activity:<80}", end="")
            except Exception:
                pass
            time.sleep(1)
    except KeyboardInterrupt:
        print(f"\n{Color.GREEN}紧凑模式已退出{Color.RESET}")


# ─── 入口 ────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
        if mode in ("--tail", "-t"):
            tail_mode()
        elif mode in ("--compact", "-c"):
            compact_mode()
        else:
            print(f"用法: python terminal_monitor.py [--tail|--compact]")
    else:
        panel = MonitorPanel()
        panel.run()
