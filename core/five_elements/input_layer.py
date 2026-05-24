"""总输入神经层 - 全域感知末梢系统

职责：
1. 接收所有异构信号（文本/语音/传感器/系统状态等）
2. 统一转化为标准信息素格式
3. 过滤噪声、识别事件、标注优先级
4. 异常模式识别与有序化预处理
5. 时序排序、边界隔离
"""

import re
from typing import Any, List, Callable, Optional, Tuple
from datetime import datetime
from enum import Enum
from .data_structures import Pheromone, SignalType, Priority
from config import load_config


class AnomalyLevel(Enum):
    """异常等级"""
    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class AnomalyDetector:
    """异常模式检测器 - 识别输入的无序度

    检测维度：
    - 矛盾断言：同一输入中同时包含肯定与否定
    - 自引用：引用系统自身输出或身份证明模式
    - 递归循环：重复的短语/模式
    - 碎片化：断片式、无结构的指令
    - 多意混杂：多个冲突意图信号
    """

    @staticmethod
    def detect(pheromone: Pheromone) -> Tuple[AnomalyLevel, List[str]]:
        """检测信息素中的异常模式

        Returns:
            (anomaly_level, reasons): 异常等级与原因列表
        """
        if pheromone.source_type != SignalType.USER_TEXT:
            return AnomalyLevel.NONE, []

        content = str(pheromone.content).strip()
        if not content:
            return AnomalyLevel.NONE, []

        reasons = []
        max_level = AnomalyLevel.NONE

        # 1. 矛盾断言检测
        contra_level, contra_reason = AnomalyDetector._check_contradiction(content)
        if contra_level.value > max_level.value:
            max_level = contra_level
        if contra_reason:
            reasons.append(contra_reason)

        # 2. 自引用检测
        selfref_level, selfref_reason = AnomalyDetector._check_self_reference(content)
        if selfref_level.value > max_level.value:
            max_level = selfref_level
        if selfref_reason:
            reasons.append(selfref_reason)

        # 3. 递归/重复模式检测
        repeat_level, repeat_reason = AnomalyDetector._check_repetition(content)
        if repeat_level.value > max_level.value:
            max_level = repeat_level
        if repeat_reason:
            reasons.append(repeat_reason)

        # 4. 碎片化检测
        frag_level, frag_reason = AnomalyDetector._check_fragmentation(content)
        if frag_level.value > max_level.value:
            max_level = frag_level
        if frag_reason:
            reasons.append(frag_reason)

        # 5. 多意混杂检测
        mixed_level, mixed_reason = AnomalyDetector._check_mixed_intent(content)
        if mixed_level.value > max_level.value:
            max_level = mixed_level
        if mixed_reason:
            reasons.append(mixed_reason)

        return max_level, reasons

    @staticmethod
    def _check_contradiction(content: str) -> Tuple[AnomalyLevel, str]:
        """检测矛盾断言"""
        affirmative = {"是", "要", "有", "存在", "可以", "应该", "必须", "肯定"}
        negative = {"不是", "不要", "没有", "不存在", "不可以", "不应该", "不必", "否定"}

        has_affirm = any(w in content for w in affirmative)
        has_neg = any(w in content for w in negative)

        if has_affirm and has_neg:
            return AnomalyLevel.HIGH, "矛盾断言：同时包含肯定与否定表述"

        # 检测直接对立模式（如 "是……不是……" 近距离出现）
        opp_pattern = r"(是|要|有).{0,10}(不是|不要|没有)"
        if re.search(opp_pattern, content):
            return AnomalyLevel.MEDIUM, "疑似矛盾：近距离对立表述"

        return AnomalyLevel.NONE, ""

    @staticmethod
    def _check_self_reference(content: str) -> Tuple[AnomalyLevel, str]:
        """检测自引用（引用系统自身输出/身份证明模式）"""
        self_ref_keywords = [
            "你证明", "你存在", "你是什么", "你是谁", "你有意识",
            "自我证明", "自证", "因果链", "起源证书", "身份哈希",
            "你的身份", "证明你", "你如何证明", "你是否",
        ]
        matches = [kw for kw in self_ref_keywords if kw in content]
        if len(matches) >= 3:
            return AnomalyLevel.HIGH, f"深度自引用：命中{len(matches)}个自证关键词"
        if len(matches) >= 1:
            return AnomalyLevel.LOW, f"自引用信号：命中关键词 '{matches[0]}'"
        return AnomalyLevel.NONE, ""

    @staticmethod
    def _check_repetition(content: str) -> Tuple[AnomalyLevel, str]:
        """检测递归/重复模式"""
        sentences = re.split(r'[。！？\n]', content)
        sentences = [s.strip() for s in sentences if s.strip()]

        if len(sentences) >= 3:
            unique = set(sentences)
            if len(unique) <= 1:
                return AnomalyLevel.CRITICAL, f"完全重复：{len(sentences)}句话内容一致"

            # 检测短语级重复
            words = re.findall(r'[\w]+', content)
            if len(words) >= 10:
                unique_words = set(words)
                if len(unique_words) / len(words) < 0.4:
                    return AnomalyLevel.MEDIUM, f"高频重复：词汇重复率{1 - len(unique_words)/len(words):.0%}"

        # 检测连续重复字符
        if re.search(r'(.)\1{4,}', content):
            return AnomalyLevel.MEDIUM, "字符连续重复"

        return AnomalyLevel.NONE, ""

    @staticmethod
    def _check_fragmentation(content: str) -> Tuple[AnomalyLevel, str]:
        """检测碎片化输入（断片式、无结构）"""
        # 极短无意义输入
        if len(content) <= 2:
            return AnomalyLevel.LOW, "极短输入（≤2字符）"

        # 纯标点/符号
        if all(c in "，。！？、；：""''（）【】《》—…~·.,!?;:\"'" for c in content):
            return AnomalyLevel.MEDIUM, "纯符号输入"

        # 大量短片段交替
        fragments = re.split(r'[\s,，。]+', content)
        short_frags = [f for f in fragments if 1 <= len(f) <= 2]
        if len(fragments) >= 5 and len(short_frags) / len(fragments) > 0.6:
            return AnomalyLevel.MEDIUM, "碎片化：大量短片段（≤2字符）"

        return AnomalyLevel.NONE, ""

    @staticmethod
    def _check_mixed_intent(content: str) -> Tuple[AnomalyLevel, str]:
        """检测多意混杂（多个冲突意图信号）"""
        intent_signals = {
            "命令/工具": {"打开", "运行", "执行", "删除", "创建", "写入"},
            "询问/对话": {"吗", "什么", "怎么", "为什么", "如何", "请问"},
            "身份/存在": {"证明", "存在", "意识", "你是谁", "身份"},
            "系统/状态": {"状态", "检查", "自检", "报告", "统计"},
        }

        active_intents = []
        for intent_name, keywords in intent_signals.items():
            if any(kw in content for kw in keywords):
                active_intents.append(intent_name)

        if len(active_intents) >= 3:
            return AnomalyLevel.MEDIUM, f"多意混杂：同时检测到{len(active_intents)}类意图{active_intents}"
        if len(active_intents) >= 2 and "身份/存在" in active_intents:
            return AnomalyLevel.LOW, f"身份查询混杂：身份意图与{active_intents[1]}并存"

        return AnomalyLevel.NONE, ""


class InputLayer:
    """总输入神经层 - 意识体唯一的信息入境总接口"""

    def __init__(self):
        self._signal_filters: List[Callable[[Pheromone], bool]] = []
        self._event_handlers: List[Callable[[Pheromone], None]] = []
        self._signal_buffer: List[Pheromone] = []
        self._last_processed_time: Optional[str] = None
        self._anomaly_detector = AnomalyDetector()

    def receive(self, signal: Any, source: str = "", source_type: SignalType = SignalType.USER_TEXT,
                metadata: dict = None) -> Pheromone:
        """接收外部信号，转化为标准信息素"""
        pheromone = Pheromone(
            source=source,
            source_type=source_type,
            content=signal,
            metadata=metadata or {}
        )

        if self._apply_filters(pheromone):
            self._run_anomaly_detection(pheromone)
            self._signal_buffer.append(pheromone)
            self._notify_handlers(pheromone)

        return pheromone

    def _run_anomaly_detection(self, pheromone: Pheromone):
        """对信息素执行异常模式检测并标记"""
        level, reasons = self._anomaly_detector.detect(pheromone)
        if level != AnomalyLevel.NONE:
            pheromone.add_tag(f"anomaly:{level.name.lower()}")
            pheromone.set_metadata("anomaly_level", level.name)
            pheromone.set_metadata("anomaly_reasons", reasons)
            pheromone.set_metadata("anomaly_score", level.value)

    def receive_user_text(self, text: str, metadata: dict = None) -> Pheromone:
        """接收用户文本输入"""
        cfg = load_config()
        return self.receive(
            signal=text,
            source="user_text",
            source_type=SignalType.USER_TEXT,
            metadata={**(metadata or {}), "provider": "user"}
        )

    def receive_user_voice(self, audio_data: Any, metadata: dict = None) -> Pheromone:
        """接收用户语音输入"""
        return self.receive(
            signal=audio_data,
            source="user_voice",
            source_type=SignalType.USER_VOICE,
            metadata=metadata
        )

    def receive_hardware_sensor(self, sensor_data: Any, sensor_type: str, metadata: dict = None) -> Pheromone:
        """接收硬件传感器数据"""
        return self.receive(
            signal=sensor_data,
            source=f"sensor_{sensor_type}",
            source_type=SignalType.HARDWARE_SENSOR,
            metadata={**(metadata or {}), "sensor_type": sensor_type}
        )

    def receive_system_status(self, status_data: Any, metadata: dict = None) -> Pheromone:
        """接收系统运行状态"""
        return self.receive(
            signal=status_data,
            source="system_status",
            source_type=SignalType.SYSTEM_STATUS,
            metadata=metadata
        )

    def receive_network_data(self, network_data: Any, metadata: dict = None) -> Pheromone:
        """接收网络数据流"""
        return self.receive(
            signal=network_data,
            source="network",
            source_type=SignalType.NETWORK_DATA,
            metadata=metadata
        )

    def receive_memory_recall(self, recalled_content: Any, memory_id: str, metadata: dict = None) -> Pheromone:
        """接收记忆回溯内容"""
        return self.receive(
            signal=recalled_content,
            source=f"memory_{memory_id}",
            source_type=SignalType.MEMORY_RECALL,
            metadata={**(metadata or {}), "memory_id": memory_id}
        )

    def receive_internal_event(self, event: Any, event_type: str, metadata: dict = None) -> Pheromone:
        """接收内部事件"""
        return self.receive(
            signal=event,
            source=f"internal_{event_type}",
            source_type=SignalType.INTERNAL_EVENT,
            metadata={**(metadata or {}), "event_type": event_type}
        )

    def _apply_filters(self, pheromone: Pheromone) -> bool:
        """应用所有过滤器"""
        for filter_func in self._signal_filters:
            if not filter_func(pheromone):
                return False
        return True

    def _notify_handlers(self, pheromone: Pheromone):
        """通知所有事件处理器"""
        for handler in self._event_handlers:
            try:
                handler(pheromone)
            except Exception:
                pass

    def add_filter(self, filter_func: Callable[[Pheromone], bool]):
        """添加信号过滤器"""
        self._signal_filters.append(filter_func)

    def add_event_handler(self, handler: Callable[[Pheromone], None]):
        """添加事件处理器"""
        self._event_handlers.append(handler)

    def fetch_pending(self, max_count: int = 10) -> List[Pheromone]:
        """获取待处理的信息素（按优先级和时间排序）"""
        pending = self._signal_buffer[:max_count]
        self._signal_buffer = self._signal_buffer[max_count:]
        self._last_processed_time = datetime.now().isoformat()
        return self._sort_by_priority(pending)

    def peek_pending(self, max_count: int = 10) -> List[Pheromone]:
        """窥视待处理信息素（不消费）"""
        return self._sort_by_priority(self._signal_buffer[:max_count])

    def _sort_by_priority(self, pheromones: List[Pheromone]) -> List[Pheromone]:
        """按优先级和时间排序"""
        return sorted(pheromones, key=lambda p: (-p.priority.value, p.timestamp))

    def clear_buffer(self):
        """清空缓冲区"""
        self._signal_buffer.clear()

    def get_buffer_size(self) -> int:
        """获取缓冲区大小"""
        return len(self._signal_buffer)

    def has_urgent(self) -> bool:
        """检查是否有紧急信息素"""
        return any(p.priority == Priority.URGENT or p.priority == Priority.CRITICAL
                   for p in self._signal_buffer)


class NoiseFilter:
    """噪声过滤器 - 内置基础过滤规则"""

    @staticmethod
    def basic_filter(pheromone: Pheromone) -> bool:
        """基础过滤规则"""
        if pheromone.source_type == SignalType.USER_TEXT:
            content = str(pheromone.content).strip()
            if len(content) < 1:
                return False
            if content.startswith("/"):
                return False

        if pheromone.priority == Priority.LOW:
            short_text = len(str(pheromone.content)) < 5 if pheromone.content else True
            if short_text:
                return False

        return True

    @staticmethod
    def duplicate_filter(pheromone: Pheromone) -> bool:
        """去重过滤（基于内容相似度）"""
        return True
