"""差分感知器 — 进化引擎的"眼睛"

职责：
  1. 从多维度量化感知系统状态与历史基线的偏差
  2. 输出标准化的 DiffSignal，供变异生成器使用
  3. 每轮主循环结束后自动采样

使用方式：
  sensor = OutputQualitySensor()
  signals = sensor.collect()
  for sig in signals:
      if sig.triggered:
          print(f"维度 {sig.dimension} 触发: {sig.evidence}")
"""

import os
import json
import time
import statistics
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass
class DiffSignal:
    """差分信号 — 一个维度的量化偏差报告"""
    dimension: str
    magnitude: float
    threshold: float
    evidence: str
    triggered: bool
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self):
        return {
            "dimension": self.dimension,
            "magnitude": round(self.magnitude, 4),
            "threshold": self.threshold,
            "evidence": self.evidence,
            "triggered": self.triggered,
            "timestamp": self.timestamp,
        }


# ── 历史基线存储 ─────────────────────────────────────

class BaselineStore:
    """历史基线存储 — 读写 data/evolution/baselines.json"""

    FILE = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "data", "evolution", "baselines.json",
    )

    def __init__(self):
        self._data = self._load()

    def _load(self):
        os.makedirs(os.path.dirname(self.FILE), exist_ok=True)
        try:
            with open(self.FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def save(self):
        os.makedirs(os.path.dirname(self.FILE), exist_ok=True)
        with open(self.FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, dimension: str, key: str, default=None):
        return self._data.get(dimension, {}).get(key, default)

    def set(self, dimension: str, key: str, value):
        if dimension not in self._data:
            self._data[dimension] = {}
        self._data[dimension][key] = value
        self.save()

    def append(self, dimension: str, key: str, value, maxlen: int = 100):
        """追加到列表基线，超出 maxlen 丢弃最旧"""
        if dimension not in self._data:
            self._data[dimension] = {}
        if key not in self._data[dimension]:
            self._data[dimension][key] = []
        self._data[dimension][key].append(value)
        if len(self._data[dimension][key]) > maxlen:
            self._data[dimension][key] = self._data[dimension][key][-maxlen:]
        self.save()

    def get_list(self, dimension: str, key: str):
        return self._data.get(dimension, {}).get(key, [])


# ── 阈值配置 ──────────────────────────────────────────

THRESHOLDS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "evolution", "thresholds.json",
)

DEFAULT_THRESHOLDS = {
    "output_quality": {
        "score_drop_ratio": 0.20,
        "min_samples": 10,
    },
    "exec_performance": {
        "slow_ms": 300,
        "min_samples": 5,
    },
    "rule_conflict": {
        "enabled": True,
    },
    "user_interaction": {
        "shortening_rounds": 3,
        "min_samples": 5,
    },
}


def load_thresholds():
    try:
        with open(THRESHOLDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        os.makedirs(os.path.dirname(THRESHOLDS_FILE), exist_ok=True)
        with open(THRESHOLDS_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_THRESHOLDS, f, indent=2, ensure_ascii=False)
        return dict(DEFAULT_THRESHOLDS)


# ── 基类 ──────────────────────────────────────────────

class DiffSensor:
    """差分感知器基类"""

    def __init__(self):
        self.baseline = BaselineStore()
        self.thresholds = load_thresholds()

    def collect(self) -> List[DiffSignal]:
        """收集当前所有差分信号，由子类实现"""
        raise NotImplementedError

    def record_sample(self, dimension: str, key: str, value):
        """记录一次采样值到基线"""
        self.baseline.append(dimension, key, value)


# ── 维度1: 输出质量感知 ─────────────────────────────

class OutputQualitySensor(DiffSensor):
    """感知输出质量偏差（回答长度、代码正确率等 vs 历史均值）"""

    DIMENSION = "output_quality"

    def collect(self) -> List[DiffSignal]:
        signals = []
        scores = self.baseline.get_list(self.DIMENSION, "scores")
        cfg = self.thresholds.get(self.DIMENSION, {})

        if len(scores) < cfg.get("min_samples", 10):
            signals.append(DiffSignal(
                dimension=self.DIMENSION,
                magnitude=0.0,
                threshold=cfg.get("score_drop_ratio", 0.20),
                evidence=f"样本不足 ({len(scores)}/{cfg.get('min_samples', 10)})",
                triggered=False,
            ))
            return signals

        recent = scores[-5:]
        historical = scores[:-5]
        recent_avg = statistics.mean(recent)
        historical_avg = statistics.mean(historical)

        if historical_avg == 0:
            drop_ratio = 0.0
        else:
            drop_ratio = (historical_avg - recent_avg) / abs(historical_avg)

        threshold = cfg.get("score_drop_ratio", 0.20)
        triggered = drop_ratio > threshold

        signals.append(DiffSignal(
            dimension=self.DIMENSION,
            magnitude=drop_ratio,
            threshold=threshold,
            evidence=(
                f"历史均分 {historical_avg:.1f}，近期均分 {recent_avg:.1f}，"
                f"下降 {drop_ratio*100:.1f}%"
            ),
            triggered=triggered,
        ))
        return signals


# ── 维度2: 执行性能感知 ─────────────────────────────

class ExecPerformanceSensor(DiffSensor):
    """感知工具执行性能退化"""

    DIMENSION = "exec_performance"

    def collect(self) -> List[DiffSignal]:
        signals = []
        times = self.baseline.get_list(self.DIMENSION, "exec_times_ms")
        cfg = self.thresholds.get(self.DIMENSION, {})

        if len(times) < cfg.get("min_samples", 5):
            signals.append(DiffSignal(
                dimension=self.DIMENSION,
                magnitude=0.0,
                threshold=cfg.get("slow_ms", 300),
                evidence=f"样本不足 ({len(times)}/{cfg.get('min_samples', 5)})",
                triggered=False,
            ))
            return signals

        recent = times[-5:]
        historical = times[:-5]
        recent_avg = statistics.mean(recent) if recent else 0
        historical_avg = statistics.mean(historical) if historical else 0

        slowdown = recent_avg - historical_avg
        threshold = cfg.get("slow_ms", 300)
        triggered = slowdown > threshold

        signals.append(DiffSignal(
            dimension=self.DIMENSION,
            magnitude=slowdown,
            threshold=threshold,
            evidence=(
                f"历史平均 {historical_avg:.0f}ms，近期平均 {recent_avg:.0f}ms，"
                f"变慢 {slowdown:.0f}ms"
            ),
            triggered=triggered,
        ))
        return signals


# ── 维度3: 规则冲突感知 ─────────────────────────────

class RuleConflictSensor(DiffSensor):
    """感知规则之间的逻辑冲突"""

    DIMENSION = "rule_conflict"

    def collect(self) -> List[DiffSignal]:
        signals = []
        cfg = self.thresholds.get(self.DIMENSION, {})
        if not cfg.get("enabled", True):
            signals.append(DiffSignal(
                dimension=self.DIMENSION,
                magnitude=0.0,
                threshold=0.0,
                evidence="规则冲突检测已禁用",
                triggered=False,
            ))
            return signals

        conflicts = self.baseline.get_list(self.DIMENSION, "conflicts")
        has_conflict = len(conflicts) > 0
        last_conflict = conflicts[-1] if conflicts else ""

        signals.append(DiffSignal(
            dimension=self.DIMENSION,
            magnitude=float(len(conflicts)),
            threshold=0.0,
            evidence=f"检测到 {len(conflicts)} 条规则冲突，最近: {last_conflict}",
            triggered=has_conflict,
        ))
        return signals


# ── 维度4: 用户交互衰减感知 ─────────────────────────

class UserInteractionSensor(DiffSensor):
    """感知用户交互质量的衰减"""

    DIMENSION = "user_interaction"

    def collect(self) -> List[DiffSignal]:
        signals = []
        lengths = self.baseline.get_list(self.DIMENSION, "user_reply_lengths")
        cfg = self.thresholds.get(self.DIMENSION, {})

        if len(lengths) < cfg.get("min_samples", 5):
            signals.append(DiffSignal(
                dimension=self.DIMENSION,
                magnitude=0.0,
                threshold=float(cfg.get("shortening_rounds", 3)),
                evidence=f"样本不足 ({len(lengths)}/{cfg.get('min_samples', 5)})",
                triggered=False,
            ))
            return signals

        recent = lengths[-cfg.get("shortening_rounds", 3):]
        if len(recent) < 2:
            signals.append(DiffSignal(
                dimension=self.DIMENSION,
                magnitude=0.0,
                threshold=float(cfg.get("shortening_rounds", 3)),
                evidence="连续对话轮次不足",
                triggered=False,
            ))
            return signals

        is_shortening = all(recent[i] > recent[i+1] for i in range(len(recent)-1))
        first_len = recent[0]
        last_len = recent[-1]

        signals.append(DiffSignal(
            dimension=self.DIMENSION,
            magnitude=(first_len - last_len) / max(first_len, 1),
            threshold=float(cfg.get("shortening_rounds", 3)),
            evidence=(
                f"用户回复长度: {recent}，"
                f"持续缩短: {'是' if is_shortening else '否'}"
            ),
            triggered=is_shortening and len(recent) >= cfg.get("shortening_rounds", 3),
        ))
        return signals


# ── 聚合感知器 ────────────────────────────────────

class AggregatedDiffSensor:
    """聚合所有维度的差分感知器 — 对外统一入口"""

    def __init__(self):
        self.sensors = [
            OutputQualitySensor(),
            ExecPerformanceSensor(),
            RuleConflictSensor(),
            UserInteractionSensor(),
        ]

    def collect_all(self) -> List[DiffSignal]:
        """收集所有维度的差分信号"""
        all_signals = []
        for sensor in self.sensors:
            try:
                all_signals.extend(sensor.collect())
            except Exception as e:
                all_signals.append(DiffSignal(
                    dimension=getattr(sensor, "DIMENSION", "unknown"),
                    magnitude=0.0,
                    threshold=0.0,
                    evidence=f"感知器异常: {e}",
                    triggered=False,
                ))
        return all_signals

    def has_triggered(self) -> bool:
        """是否有任何维度触发了进化阈值"""
        return any(s.triggered for s in self.collect_all())

    def triggered_signals(self) -> List[DiffSignal]:
        """只返回已触发的信号"""
        return [s for s in self.collect_all() if s.triggered]

    def summary(self) -> str:
        """生成人类可读的摘要，供 PromptBuilder 注入"""
        signals = self.collect_all()
        lines = ["【差分感知摘要】"]
        triggered_count = 0
        for s in signals:
            icon = "⚠️" if s.triggered else "✓"
            if s.triggered:
                triggered_count += 1
            lines.append(f"  {icon} {s.dimension}: {s.evidence[:80]}")
        lines.append(f"  触发维度: {triggered_count}/{len(signals)}")
        return "\n".join(lines)
