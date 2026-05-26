"""进化引擎 — 差分感知 + 变异生成 + 沙箱验证"""
from .diff_sensor import DiffSensor, DiffSignal, OutputQualitySensor, ExecPerformanceSensor, RuleConflictSensor, UserInteractionSensor, AggregatedDiffSensor
from .diff_history import record_diff_cycle, get_summary, get_recent_cycles
from . import tools

__all__ = [
    "DiffSensor", "DiffSignal",
    "OutputQualitySensor", "ExecPerformanceSensor",
    "RuleConflictSensor", "UserInteractionSensor",
    "AggregatedDiffSensor",
    "record_diff_cycle", "get_summary", "get_recent_cycles",
    "tools",
]
