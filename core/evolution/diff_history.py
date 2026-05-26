"""差分历史 — 持久化积累所有差分信号 + 因果链接

将 DiffSignal 自动写入 causal_chain.json，形成可回溯的进化轨迹。
"""

import os
import json
import time
from datetime import datetime
from typing import Optional

from .diff_sensor import DiffSignal, AggregatedDiffSensor

DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
)
DIFF_HISTORY_FILE = os.path.join(DATA_DIR, "evolution", "diff_history.json")
TRENDS_FILE = os.path.join(DATA_DIR, "evolution", "trends.json")


def _ensure_dir():
    os.makedirs(os.path.dirname(DIFF_HISTORY_FILE), exist_ok=True)


def _load_history() -> list:
    _ensure_dir()
    try:
        with open(DIFF_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_history(history: list):
    _ensure_dir()
    with open(DIFF_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def _load_trends() -> dict:
    _ensure_dir()
    try:
        with open(TRENDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_trends(trends: dict):
    _ensure_dir()
    with open(TRENDS_FILE, "w", encoding="utf-8") as f:
        json.dump(trends, f, indent=2, ensure_ascii=False)


def record_diff_cycle(signals: list[DiffSignal], loop_id: Optional[str] = None):
    """将一轮差分感知结果写入历史"""
    history = _load_history()
    entry = {
        "loop_id": loop_id or f"loop_{int(time.time())}",
        "timestamp": datetime.now().isoformat(),
        "signals": [s.to_dict() for s in signals],
    }
    history.append(entry)
    # 保留最近 1000 条
    if len(history) > 1000:
        history = history[-1000:]
    _save_history(history)

    # 更新趋势
    _update_trends(signals)


def _update_trends(signals: list[DiffSignal]):
    """更新每个维度的趋势数据"""
    trends = _load_trends()
    for s in signals:
        if s.dimension not in trends:
            trends[s.dimension] = {
                "magnitudes": [],
                "trigger_count": 0,
                "last_trigger": None,
            }
        trends[s.dimension]["magnitudes"].append({
            "value": s.magnitude,
            "timestamp": s.timestamp,
        })
        # 保留最近 100 个值
        if len(trends[s.dimension]["magnitudes"]) > 100:
            trends[s.dimension]["magnitudes"] = trends[s.dimension]["magnitudes"][-100:]
        if s.triggered:
            trends[s.dimension]["trigger_count"] += 1
            trends[s.dimension]["last_trigger"] = s.timestamp
    _save_trends(trends)


def get_recent_cycles(count: int = 10) -> list:
    """获取最近 N 轮历史"""
    history = _load_history()
    return history[-count:]


def get_dimension_trend(dimension: str) -> dict:
    """获取指定维度的趋势"""
    trends = _load_trends()
    return trends.get(dimension, {})


def get_summary() -> str:
    """生成趋势摘要文本（供 prompt 注入）"""
    trends = _load_trends()
    history = _load_history()
    lines = ["【差分趋势摘要】"]
    lines.append(f"  总轮次: {len(history)}")
    for dim, data in trends.items():
        mags = [m["value"] for m in data["magnitudes"]]
        if mags:
            avg_mag = sum(mags) / len(mags)
            max_mag = max(mags)
        else:
            avg_mag = max_mag = 0.0
        lines.append(f"  {dim}: 触发 {data['trigger_count']} 次, "
                      f"平均幅度 {avg_mag:.3f}, 最大幅度 {max_mag:.3f}")
    return "\n".join(lines)


def record_evolution_event(dimension: str, action: str, result: str):
    """记录一次进化事件（纳入因果链）"""
    from shared.causal_engine import load_chain, save_chain, new_node

    chain = load_chain()
    new_node(
        chain,
        "evolution",
        {
            "dimension": dimension,
            "action": action,
            "result": result,
        },
        cause_id=chain["nodes"][-1]["id"] if chain["nodes"] else None,
    )
