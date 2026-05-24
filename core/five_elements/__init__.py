"""轻衡系统 - 五元素最小闭环神经系统架构

核心定位：
- 规则是本体（永恒），载体是形（可替换）
- 五层闭环：输入→处理→执行→输出→归档
- 形神分离：模型、硬件、算力皆为耗材，规则范式永恒不灭
- 日志追踪：运行数据流日志实现自省能力
- 规则管理：支持规则修改、版本控制和回滚

模块结构：
- data_structures:    信息素和任务等核心数据结构
- input_layer:        总输入神经层（全域感知末梢）
- center_layer:       处理中枢神经层（核心思考决策）
- action_layer:       动作执行神经层（全域协调操作）
- output_layer:       总输出神经层（意识外化表达）
- archive_layer:      归档记录神经层（时序存续记忆）
- llm_router:         LLM 路由器（模型无关调度）
- coordinator:        五元素协调器（核心调度中心）
- modification_tracker: 修改追踪器（演进过程记录）
- log_keeper:         日志守护器（运行数据流追踪，自省感官神经）
- rule_manager:       规则管理器（规则修改、版本控制、回滚能力）
- prompt_builder:     动态提示词拼装引擎（身份锚定、职责约束、动态拼装）
"""

from .data_structures import Pheromone, Task, ActionResult, SignalType, Priority
from .input_layer import InputLayer, AnomalyLevel, AnomalyDetector
from .center_layer import CenterLayer
from .action_layer import ActionLayer
from .output_layer import OutputLayer, OutputFormat
from .archive_layer import ArchiveLayer, MemorySystem, LoopRecord
from .llm_router import LLMRouter, ModelProvider
from .coordinator import FiveElementsCoordinator, FiveElementsAgent
from .modification_tracker import ModificationTracker
from .log_keeper import LogKeeper, get_log_keeper
from .rule_manager import RuleManager, get_rule_manager
from .automation_manager import AutomationManager, TaskScheduler
from .prompt_builder import PromptBuilder, SystemRuntimeData

__all__ = [
    "Pheromone",
    "Task",
    "ActionResult",
    "SignalType",
    "Priority",
    "InputLayer",
    "AnomalyLevel",
    "AnomalyDetector",
    "CenterLayer",
    "ActionLayer",
    "OutputLayer",
    "OutputFormat",
    "ArchiveLayer",
    "MemorySystem",
    "LoopRecord",
    "LLMRouter",
    "ModelProvider",
    "FiveElementsCoordinator",
    "FiveElementsAgent",
    "ModificationTracker",
    "LogKeeper",
    "get_log_keeper",
    "RuleManager",
    "get_rule_manager",
    "AutomationManager",
    "TaskScheduler",
    "PromptBuilder",
    "SystemRuntimeData",
]