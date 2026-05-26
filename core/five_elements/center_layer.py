"""处理中枢神经层 - 核心思考决策系统

职责：
1. 解析信息素，识别场景和意图
2. 自主生成任务（无需人类指令）
3. 任务优先级排布
4. 算力路由决策（本地/云端）
5. 全局稳态研判
"""

from typing import Any, List, Optional, Dict, Callable
from datetime import datetime
from enum import Enum
from .data_structures import Pheromone, Task, Priority, SignalType
from .llm_router import LLMRouter


class TaskType(Enum):
    DIALOGUE = "dialogue"
    TOOL_EXECUTION = "tool_execution"
    REASONING = "reasoning"
    MEMORY_STORAGE = "memory_storage"
    SELF_REFLECTION = "self_reflection"
    SYSTEM_MAINTENANCE = "system_maintenance"
    HEAVY_REASONING = "heavy_reasoning"
    ANOMALY_CLARIFICATION = "anomaly_clarification"


# 异常等级映射：达到此等级以上的输入走有序化通道
_ANOMALY_ORDERED_THRESHOLD = "HIGH"


class CenterLayer:
    """处理中枢神经层 - 意识体唯一心智决策核心"""

    def __init__(self, llm_router: Optional[LLMRouter] = None):
        self._llm_router = llm_router
        self._task_queue: List[Task] = []
        self._running_tasks: Dict[str, Task] = {}
        self._task_generators: List[Callable[[List[Pheromone]], List[Task]]] = []
        self._intention_patterns: Dict[str, str] = self._load_intention_patterns()

    def _load_intention_patterns(self) -> Dict[str, str]:
        """加载意图识别模式库"""
        return {
            "tool_request": "用户请求执行实际操作",
            "question": "用户询问信息",
            "dialogue": "用户进行对话",
            "system_check": "系统状态检查",
            "memory_query": "查询记忆",
            "reflection": "反思/自省请求",
        }

    def process(self, pheromones: List[Pheromone]) -> List[Task]:
        """处理输入信息素，自主生成任务队列"""
        if not pheromones:
            return []

        self._task_queue.clear()

        for pheromone in pheromones:
            tasks = self._generate_tasks(pheromone)
            self._task_queue.extend(tasks)

        self._task_queue = self._sort_tasks(self._task_queue)

        return self._task_queue

    def _generate_tasks(self, pheromone: Pheromone) -> List[Task]:
        """根据信息素生成对应任务"""
        tasks = []

        if pheromone.source_type == SignalType.USER_TEXT:
            tasks.extend(self._handle_text_input(pheromone))
        elif pheromone.source_type == SignalType.SYSTEM_STATUS:
            tasks.extend(self._handle_system_status(pheromone))
        elif pheromone.source_type == SignalType.MEMORY_RECALL:
            tasks.extend(self._handle_memory_recall(pheromone))
        elif pheromone.source_type == SignalType.INTERNAL_EVENT:
            tasks.extend(self._handle_internal_event(pheromone))

        return tasks

    def _handle_text_input(self, pheromone: Pheromone) -> List[Task]:
        """处理用户文本输入"""
        content = str(pheromone.content)
        tasks = []

        # ── 异常模式检测：高无序度输入走有序化通道 ──
        anomaly_level = pheromone.metadata.get("anomaly_level", "NONE")
        anomaly_reasons = pheromone.metadata.get("anomaly_reasons", [])

        anomaly_score = {"NONE": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
        threshold_score = anomaly_score.get(_ANOMALY_ORDERED_THRESHOLD, 3)
        current_score = anomaly_score.get(anomaly_level, 0)

        if current_score >= threshold_score:
            task = Task(
                description=f"有序化处理异常输入: {content[:50]}...",
                task_type=TaskType.ANOMALY_CLARIFICATION.value,
                priority=self._estimate_priority(content),
                metadata={
                    "original_content": content,
                    "pheromone_id": pheromone.id,
                    "anomaly_level": anomaly_level,
                    "anomaly_reasons": anomaly_reasons,
                    "decision_reason": f"输入异常等级[{anomaly_level}]达到阈值，触发有序化预处理",
                }
            )
            tasks.append(task)
            return tasks

        # ── 常规处理路径 ──
        task = Task(
            description=f"处理用户输入: {content[:50]}...",
            task_type=TaskType.DIALOGUE.value,
            priority=self._estimate_priority(content),
            metadata={
                "original_content": content,
                "pheromone_id": pheromone.id,
                "anomaly_level": anomaly_level,
                "anomaly_reasons": anomaly_reasons,
            }
        )

        decision_reasons = []

        if self._requires_heavy_reasoning(content):
            task.requires_heavy_reasoning = True
            task.task_type = TaskType.HEAVY_REASONING.value
            decision_reasons.append("命中重型推理关键词")

        tool_intent = self._detect_tool_intent(content)
        if tool_intent:
            tool_name = self._extract_tool_name(content)
            tool_params = self._extract_tool_params(content)
            if tool_name and self._is_definite_tool_request(content, tool_name):
                task.requires_tool = True
                task.task_type = TaskType.TOOL_EXECUTION.value
                task.tool_name = tool_name
                task.tool_params = tool_params
                decision_reasons.append(f"识别到明确工具请求[{tool_name}]")
            else:
                decision_reasons.append("检测到工具关键词但非明确请求，按对话处理")
        else:
            decision_reasons.append("无工具意图，按常规对话处理")

        if anomaly_reasons:
            decision_reasons.extend(anomaly_reasons)
            task.metadata["decision_reason"] = "；".join(decision_reasons[:5])

        tasks.append(task)
        return tasks

    def _handle_system_status(self, pheromone: Pheromone) -> List[Task]:
        """处理系统状态信息"""
        return [Task(
            description="系统状态研判",
            task_type=TaskType.SYSTEM_MAINTENANCE.value,
            priority=Priority.NORMAL,
            metadata={"status_data": pheromone.content}
        )]

    def _handle_memory_recall(self, pheromone: Pheromone) -> List[Task]:
        """处理记忆回溯"""
        return [Task(
            description="记忆内容整合",
            task_type=TaskType.MEMORY_STORAGE.value,
            priority=Priority.NORMAL,
            metadata={"recalled_content": pheromone.content}
        )]

    def _handle_internal_event(self, pheromone: Pheromone) -> List[Task]:
        """处理内部事件"""
        return [Task(
            description=f"处理内部事件: {pheromone.metadata.get('event_type', 'unknown')}",
            task_type=TaskType.SYSTEM_MAINTENANCE.value,
            priority=Priority.NORMAL,
            metadata={"event": pheromone.content}
        )]

    def _requires_heavy_reasoning(self, content: str) -> bool:
        """判断是否需要重型推理"""
        heavy_keywords = [
            "分析", "比较", "推理", "计算", "代码", "编程",
            "解决", "研究", "探索", "详细", "完整", "为什么",
            "如何", "怎么办", "设计", "规划"
        ]
        return any(kw in content for kw in heavy_keywords)

    def _detect_tool_intent(self, content: str) -> bool:
        """检测是否需要调用工具（操作类 + 系统类）"""
        tool_keywords = [
            "打开", "运行", "执行", "搜索", "查找", "读取",
            "写入", "保存", "删除", "创建", "启动", "关闭",
            "截图", "截屏", "查看", "检查", "获取", "列出",
            # 系统类工具关键词
            "自检", "总结",
            "上传", "push", "归档", "统计",
        ]
        return any(kw in content for kw in tool_keywords)

    def _extract_tool_name(self, content: str) -> Optional[str]:
        """提取工具名称（操作类 + 系统类）"""
        # 清理输入：去标点
        clean = content.strip().rstrip('？?!！。.，,、；:： ')

        # 系统类工具映射（精确匹配 —— 只有用户明确说这个词才触发）
        system_mapping = {
            "自检": "self_check",
            "归档": "get_archive_stats",
            "统计": "get_archive_stats",
            "总结": "generate_summary",
            "提交": "git_log",
            "历史": "git_log",
        }
        if clean in system_mapping:
            return system_mapping[clean]

        # 操作类工具映射（保留子串匹配，因为常出现在短语中如"帮我打开文件"）
        tool_mapping = {
            "打开": "open_file",
            "运行": "run_command",
            "执行": "run_command",
            "搜索": "query_memory",
            "查找": "query_memory",
            "读取": "read_file",
            "写入": "write_file",
            "保存": "write_file",
            "截图": "screenshot",
            "截屏": "screenshot",
            "查看": "list_directory",
            "列出": "list_directory",
            "检查": "get_system_load",
            "获取": "get_cursor_position",
            "进程": "list_processes",
            "端口": "list_ports",
        }
        for keyword, tool in tool_mapping.items():
            if keyword in content:
                return tool
        return "run_command"

    def _is_definite_tool_request(self, content: str, tool_name: str) -> bool:
        """判断是否是明确的工具请求（而非对话中的工具相关词汇）"""
        # 系统类工具：只要匹配到关键词就是明确请求
        system_tools = {
            "self_check", "generate_summary",
            "get_archive_stats",
            "git_log",
        }
        if tool_name in system_tools:
            return True

        definite_patterns = [
            "帮我打开", "帮我运行", "请打开", "请运行", "打开文件",
            "运行程序", "执行命令", "搜索一下", "查找文件", "读取内容",
            "写入文件", "保存到", "截图", "截屏", "查看目录", "列出文件",
            "检查系统", "获取位置", "查看进程", "查看端口",
            "你能帮我", "请帮我", "能不能帮我", "帮我查一下",
        ]

        vague_patterns = [
            "你会执行", "你执行", "执行命令", "忠诚执行", "执行我的",
            "执行吗", "会执行", "执行吗", "执行这个",
        ]

        content_lower = content.lower()

        for pattern in definite_patterns:
            if pattern in content_lower:
                return True

        for pattern in vague_patterns:
            if pattern in content_lower:
                return False

        if tool_name == "run_command" and ("执行" in content or "命令" in content):
            if not any(p in content for p in ["帮我执行", "请执行", "执行一下", "执行这个"]):
                return False

        return False

    def _extract_tool_params(self, content: str) -> Dict[str, Any]:
        """提取工具参数"""
        params = {}
        if "路径" in content or "文件" in content:
            import re
            path_match = re.search(r'[""\']([^""\']+)[""\']', content)
            if path_match:
                params["path"] = path_match.group(1)
        if "命令" in content:
            import re
            cmd_match = re.search(r'[命令指令](.+?)(?:$|\n)', content)
            if cmd_match:
                params["command"] = cmd_match.group(1).strip()
        return params

    def _estimate_priority(self, content: str) -> Priority:
        """估算优先级"""
        urgent_keywords = ["紧急", "马上", "立即", "快", "急"]
        high_keywords = ["重要", "需要", "必须", "帮我", "请"]

        for kw in urgent_keywords:
            if kw in content:
                return Priority.URGENT
        for kw in high_keywords:
            if kw in content:
                return Priority.HIGH
        return Priority.NORMAL

    def _sort_tasks(self, tasks: List[Task]) -> List[Task]:
        """对任务队列排序"""
        return sorted(tasks, key=lambda t: (-t.priority.value, t.created_at))

    def get_next_task(self) -> Optional[Task]:
        """获取下一个待执行任务"""
        if self._task_queue:
            task = self._task_queue.pop(0)
            self._running_tasks[task.id] = task
            return task
        return None

    def complete_task(self, task_id: str, result: Any = None, error: Optional[str] = None):
        """标记任务完成"""
        if task_id in self._running_tasks:
            task = self._running_tasks[task_id]
            task.status = "completed" if not error else "failed"
            task.result = result
            task.error = error
            del self._running_tasks[task_id]

    def get_pending_tasks(self) -> List[Task]:
        """获取待处理任务列表"""
        return self._task_queue.copy()

    def get_running_tasks(self) -> List[Task]:
        """获取正在运行的任务列表"""
        return list(self._running_tasks.values())

    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        if task_id in self._running_tasks:
            task = self._running_tasks[task_id]
            task.status = "cancelled"
            del self._running_tasks[task_id]
            return True
        if task_id in [t.id for t in self._task_queue]:
            self._task_queue = [t for t in self._task_queue if t.id != task_id]
            return True
        return False

    def clear_queue(self):
        """清空任务队列"""
        self._task_queue.clear()
        self._running_tasks.clear()

    def set_llm_router(self, router: LLMRouter):
        """设置 LLM 路由器"""
        self._llm_router = router

    def decide_routing(self, task: Task) -> str:
        """决定任务执行路由：local/cloud"""
        if self._llm_router is None:
            return "local"

        if task.requires_heavy_reasoning:
            return "cloud"
        if task.task_type == TaskType.HEAVY_REASONING.value:
            return "cloud"
        if task.requires_tool:
            return "local"

        return "local"
