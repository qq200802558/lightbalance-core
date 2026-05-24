"""
轻衡系统 · 实时监控核心引擎
═══════════════════════════════════════
LiveMonitor - 事件总线 + 环形缓冲区 + 文件尾随
═══════════════════════════════════════

职责：
1. 实时接收系统事件（输入/中枢/执行/输出/归档/错误）
2. 维持环形缓冲区，始终保留最近 N 条事件
3. 尾随日志文件，捕获离线写入的日志
4. 向所有订阅的监听器推送实时事件
"""

import threading
import time
import json
import os
from datetime import datetime
from typing import Callable, List, Dict, Optional, Any
from collections import deque


class LogEvent:
    """单条日志事件 - 统一的监控数据单元"""

    def __init__(self, trace_id: str, layer: str, timestamp: str,
                 summary: str, detail: str = "", level: str = "INFO"):
        self.trace_id = trace_id
        self.layer = layer          # input / center / action / output / archive / error
        self.timestamp = timestamp
        self.summary = summary      # 一句话概括
        self.detail = detail        # 详细内容（prompt、响应、决策链等）
        self.level = level          # INFO / WARN / ERROR
        self.event_id = f"{layer}_{int(time.time() * 1000)}_{id(self)}"

    def to_dict(self) -> Dict:
        return {
            "trace_id": self.trace_id,
            "layer": self.layer,
            "timestamp": self.timestamp,
            "summary": self.summary,
            "detail": self.detail,
            "level": self.level,
            "event_id": self.event_id,
        }

    @classmethod
    def from_log_entry(cls, entry: Dict) -> "LogEvent":
        """从 LogKeeper 的日志条目构建事件"""
        layer = entry.get("layer", "unknown")
        data = entry.get("data", {})
        trace_id = entry.get("trace_id", "?")
        timestamp = entry.get("timestamp", datetime.now().isoformat())
        level = entry.get("level", "INFO")

        if layer == "input":
            raw = data.get("raw", "")
            normalized = data.get("normalized", "")
            summary = f"输入: {raw[:80]}"
            detail = json.dumps(data, ensure_ascii=False)
        elif layer == "center":
            action = data.get("selected_action", "")
            chain = data.get("decision_chain", [])
            summary = f"决策: {action[:80]}"
            detail = json.dumps(data, ensure_ascii=False)
        elif layer == "action":
            execute = data.get("execute", "")
            code = data.get("result_code", 0)
            summary = f"执行: {execute[:80]}"
            detail = json.dumps(data, ensure_ascii=False)
        elif layer == "output":
            expr = data.get("expression", "")
            summary = f"输出: {expr[:150]}"
            detail = json.dumps(data, ensure_ascii=False)
        elif layer == "archive":
            summary = "归档: 闭环已归档"
            detail = json.dumps(data, ensure_ascii=False)
        else:
            summary = f"{layer}: {str(data)[:80]}"
            detail = json.dumps(data, ensure_ascii=False)

        return cls(trace_id, layer, timestamp, summary, detail, level)

    def __repr__(self):
        return f"[{self.timestamp[-12:-7]}] [{self.layer.upper():7}] {self.summary[:80]}"


class LiveMonitor:
    """实时监控引擎

    用法：
        monitor = LiveMonitor()
        monitor.start()                    # 启动文件尾随后台线程
        monitor.subscribe(my_callback)     # 注册事件接收器
        monitor.push_event(event)          # 手动推送事件（由 coordinator 调用）
        monitor.get_recent(20)             # 获取最近 N 条事件
        monitor.get_stats()                # 获取统计摘要
        monitor.stop()
    """

    def __init__(self, log_dir: str = None, max_events: int = 500):
        self._log_dir = log_dir or os.path.join(
            os.path.expanduser("~"), "Documents", "LightBalance", "logs"
        )
        self._max_events = max_events

        # 环形缓冲区
        self._events: deque[LogEvent] = deque(maxlen=max_events)

        # 按层索引（用于快速统计）
        self._layer_counts: Dict[str, int] = {}
        self._error_count = 0

        # 监听器
        self._listeners: List[Callable[[LogEvent], None]] = []

        # 文件尾随
        self._tailer_thread: Optional[threading.Thread] = None
        self._running = False
        self._last_tail_pos: Dict[str, int] = {}

        # 统计
        self._start_time = datetime.now().isoformat()
        self._lock = threading.Lock()

    # ─── 事件推送 ─────────────────────────────────

    def push_event(self, event: LogEvent):
        """推送一条事件到总线"""
        with self._lock:
            self._events.append(event)
            self._layer_counts[event.layer] = self._layer_counts.get(event.layer, 0) + 1
            if event.level == "ERROR":
                self._error_count += 1

        # 通知所有监听器
        for listener in self._listeners:
            try:
                listener(event)
            except Exception as e:
                print(f"[Monitor] 监听器异常: {e}")

    def push_raw(self, layer: str, summary: str, detail: str = "",
                 trace_id: str = "", level: str = "INFO"):
        """快捷方法：直接按参数推送事件"""
        ts = datetime.now().isoformat()
        event = LogEvent(
            trace_id=trace_id or f"auto_{int(time.time())}",
            layer=layer,
            timestamp=ts,
            summary=summary,
            detail=detail,
            level=level,
        )
        self.push_event(event)
        return event

    # ─── 订阅 ─────────────────────────────────────

    def subscribe(self, callback: Callable[[LogEvent], None]):
        """注册事件监听器"""
        self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[LogEvent], None]):
        """取消注册"""
        if callback in self._listeners:
            self._listeners.remove(callback)

    # ─── 查询 ─────────────────────────────────────

    def get_recent(self, n: int = 20, layer: str = None) -> List[LogEvent]:
        """获取最近 N 条事件，可选按层过滤"""
        with self._lock:
            all_events = list(self._events)
        if layer:
            all_events = [e for e in all_events if e.layer == layer]
        return all_events[-n:]

    def get_by_trace(self, trace_id: str) -> List[LogEvent]:
        """按 trace_id 获取完整因果链"""
        with self._lock:
            return [e for e in self._events if e.trace_id == trace_id]

    def get_stats(self) -> Dict:
        """获取监控统计"""
        with self._lock:
            event_count = len(self._events)
            return {
                "monitor_start": self._start_time,
                "total_events": event_count,
                "by_layer": dict(self._layer_counts),
                "errors": self._error_count,
                "listeners": len(self._listeners),
                "tailer_running": self._running,
            }

    def clear(self):
        """清空事件缓冲区"""
        with self._lock:
            self._events.clear()
            self._layer_counts.clear()
            self._error_count = 0

    # ─── 文件尾随 ─────────────────────────────────

    def _tail_log_file(self, filepath: str):
        """尾随单个日志文件的新增行"""
        if not os.path.exists(filepath):
            return

        last_pos = self._last_tail_pos.get(filepath, 0)
        file_size = os.path.getsize(filepath)
        if file_size < last_pos:
            last_pos = 0

        with open(filepath, "r", encoding="utf-8") as f:
            f.seek(last_pos)
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    event = LogEvent.from_log_entry(entry)
                    self.push_event(event)
                except (json.JSONDecodeError, Exception):
                    pass
            self._last_tail_pos[filepath] = f.tell()

    def _tailer_loop(self):
        """尾随线程主循环"""
        while self._running:
            try:
                today = datetime.now().strftime("%Y%m%d")
                log_file = os.path.join(self._log_dir, f"{today}.log")
                if os.path.exists(log_file):
                    self._tail_log_file(log_file)
            except Exception:
                pass
            time.sleep(0.5)  # 500ms 轮询

    def start(self):
        """启动文件尾随线程"""
        if self._running:
            return
        self._running = True
        self._tailer_thread = threading.Thread(target=self._tailer_loop, daemon=True)
        self._tailer_thread.start()

    def stop(self):
        """停止尾随线程"""
        self._running = False
        if self._tailer_thread:
            self._tailer_thread.join(timeout=2)
            self._tailer_thread = None


# 全局单例
_monitor_instance: Optional[LiveMonitor] = None


def get_monitor() -> LiveMonitor:
    """获取全局 LiveMonitor 实例"""
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = LiveMonitor()
        _monitor_instance.start()
    return _monitor_instance
