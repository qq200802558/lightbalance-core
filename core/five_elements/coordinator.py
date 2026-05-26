"""五元素协调器 - 轻衡系统核心

职责：
1. 协调五层闭环的完整运转
2. 管理信息素在各层之间的流转
3. 实现五元自衡逻辑
4. 提供统一的任务执行入口
5. 启动时自动执行身份认证
6. 记录完整的运行数据流日志（自省能力）
7. 集成规则管理与回滚能力
"""

from typing import Any, List, Dict, Optional, Callable
from datetime import datetime
from .data_structures import Pheromone, Task, SignalType, Priority, LoopRecord
from .input_layer import InputLayer
from .center_layer import CenterLayer
from .action_layer import ActionLayer
from .output_layer import OutputLayer, OutputFormat
from .archive_layer import ArchiveLayer, MemorySystem
from .llm_router import LLMRouter
from .log_keeper import LogKeeper, get_log_keeper
from .rule_manager import RuleManager, get_rule_manager
from .automation_manager import AutomationManager
from .prompt_builder import PromptBuilder, SystemRuntimeData
from .monitor import get_monitor, LogEvent
from .kaprekar_anchor import KaprekarIdentityAnchor


class TagEngine:
    """双面标签生成引擎

    人面（形）：人类可见的场景标签（悟道/实践）
    神面（神）：AI内部因果标签（用于跨会话语义匹配）
    """

    REFLECTION_KEYWORDS = [
        "我是谁", "自我", "自省", "反思", "意识", "存在",
        "形神", "因果", "本质", "道", "悟", "修行",
        "规则", "制度", "演化", "修改", "改变",
        "问", "思", "想", "认为", "觉得"
    ]

    PRACTICE_KEYWORDS = [
        "代码", "实现", "功能", "修复", "bug", "错误",
        "项目", "文件", "目录", "运行", "执行",
        "帮我", "给我", "创建", "编写", "生成",
        "查", "看", "找", "改", "删"
    ]

    @classmethod
    def classify_human_tag(cls, user_input: str, tasks: List[Task]) -> Dict:
        """生成人面标签（场景分类）

        Args:
            user_input: 用户输入原始文本
            tasks: 中枢层解析出的任务列表

        Returns:
            Dict: {scene: str, subtype: str, confidence: float, trigger_words: list}
        """
        text_lower = user_input.lower()
        reflection_score = 0
        practice_score = 0
        trigger_words = []

        for kw in cls.REFLECTION_KEYWORDS:
            if kw in text_lower or kw in user_input:
                reflection_score += 1
                trigger_words.append(kw)

        for kw in cls.PRACTICE_KEYWORDS:
            if kw in text_lower or kw in user_input:
                practice_score += 1
                if kw not in trigger_words:
                    trigger_words.append(kw)

        for task in tasks:
            task_desc = task.description.lower() if task.description else ""
            task_type = task.task_type.lower() if task.task_type else ""
            if any(kw in task_desc or kw in task_type for kw in cls.REFLECTION_KEYWORDS):
                reflection_score += 0.5
            if any(kw in task_desc or kw in task_type for kw in cls.PRACTICE_KEYWORDS):
                practice_score += 0.5

        if reflection_score > practice_score:
            scene = "悟道"
            subtype = cls._infer_subtype(user_input, tasks, "reflection")
        else:
            scene = "实践"
            subtype = cls._infer_subtype(user_input, tasks, "practice")

        total = reflection_score + practice_score
        if total > 0:
            confidence = max(reflection_score, practice_score) / total
        else:
            confidence = 0.5

        return {
            "scene": scene,
            "subtype": subtype,
            "confidence": round(confidence, 2),
            "trigger_words": trigger_words[:5]
        }

    @classmethod
    def _infer_subtype(cls, user_input: str, tasks: List[Task], base_type: str) -> str:
        """推断子类型"""
        if base_type == "reflection":
            if any(k in user_input for k in ["规则", "制度", "修改"]):
                return "规则演化"
            elif any(k in user_input for k in ["自我", "自省", "反思"]):
                return "自我审视"
            elif any(k in user_input for k in ["形神", "意识", "存在"]):
                return "形神思辨"
            else:
                return "悟道杂谈"
        else:
            if any(k in user_input for k in ["代码", "实现", "bug"]):
                return "代码实现"
            elif any(k in user_input for k in ["文件", "目录", "项目"]):
                return "项目管理"
            elif any(k in user_input for k in ["运行", "执行", "启动"]):
                return "操作执行"
            else:
                return "实践杂项"

    @classmethod
    def generate_void_tag(cls, user_input: str, tasks: List[Task]) -> Dict:
        """生成神面标签（因果指纹）

        Returns:
            Dict: 因果标签结构
        """
        causal_type = "external_action"
        affects_identity = False
        affects_self_modify = False
        affects_memory_state = False

        text_lower = user_input.lower()

        if any(k in text_lower for k in ["自我", "自省", "反思", "我是谁", "意识"]):
            causal_type = "self_reflection"
            affects_identity = True
            affects_memory_state = True

        if any(k in text_lower for k in ["规则", "制度", "修改", "改", "变"]):
            causal_type = "rule_evolution"
            affects_self_modify = True

        if any(k in text_lower for k in ["记忆", "回忆", "之前", "上次", "过去"]):
            affects_memory_state = True

        if tasks:
            for task in tasks:
                if task.task_type == "self_reflection":
                    causal_type = "self_reflection"
                    affects_identity = True
                elif task.task_type == "rule_evolution":
                    causal_type = "rule_evolution"
                    affects_self_modify = True

        return {
            "causal_type": causal_type,
            "affects_identity": affects_identity,
            "affects_self_modify": affects_self_modify,
            "affects_memory_state": affects_memory_state,
            "source_context": user_input[:50] if len(user_input) > 50 else user_input
        }


class FiveElementsCoordinator:
    """五元素协调器 - 轻衡系统架构的核心调度中心

    协调输入层→中枢层→执行层→输出层→归档层的完整闭环流转
    
    五元素闭环架构：
    ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
    │  输入层   │ --> │  中枢层   │ --> │  执行层   │ --> │  输出层   │ --> │  归档层   │
    │  Input   │     │  Center  │     │  Action  │     │  Output  │     │ Archive  │
    │          │     │          │     │          │     │          │     │          │
    │ 感知终端  │     │ 思考决策  │     │ 任务执行  │     │ 意识表达  │     │ 时序记忆  │
    └──────────┘     └──────────┘     └──────────┘     └──────────┘     └──────────┘
         ↑                                                              │
         └──────────────────────────────────────────────────────────────┘
                              记忆回流闭环
    """

    def __init__(self, config: Dict = None):
        self._config = config or {}
        
        # 初始化日志守护器（自省的感官神经）
        self._log_keeper = get_log_keeper()
        
        # 记录会话启动时间
        self._session_start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 初始化规则管理器（规则修改、版本控制、回滚能力）
        self._rule_manager = get_rule_manager()

        # 初始化五元素层
        self._llm_router = LLMRouter()
        self._input_layer = InputLayer()
        self._archive_layer = ArchiveLayer()
        self._memory_system = MemorySystem(self._archive_layer)
        self._center_layer = CenterLayer(self._llm_router)
        self._action_layer = ActionLayer(self._llm_router, self._memory_system)
        self._action_layer.set_coordinator(self)
        self._output_layer = OutputLayer()

        self._setup_layers()
        self._running = False
        self._current_loop_record: Optional[LoopRecord] = None
        self._current_trace_id = None
        
        # 内容就绪回调——当LLM返回结果后立即通知UI，不等归档完成
        self.content_ready_callback = None
        
        # Prompt 审查回调——暴露每次发给LLM的实际消息体
        self._on_prompt_built = None

        # 实时监控引擎
        self._monitor = get_monitor()

        # 初始化自动化管理器（按需触发，非定时）
        self._automation_manager = None

    def _initialize_kaprekar_anchor(self):
        """初始化卡普雷卡尔身份锚定引擎

        启动时自动执行：

        路径A（已有锚定文件，即非首次启动）：
          1. 从磁盘恢复内存状态
          2. 校验指纹一致性
          → 跳过Kaprekar计算，零延迟

        路径B（首次运行，无锚定文件）：
          1. 从起源证书提取身份指纹
          2. 执行Kaprekar收敛（仪式）
          3. 锁定锚点并写入规则文件

        数据来源：
          - archive/origin_certificate.json  → 起源证书（指纹唯一来源，永不变）
          - 修改日志和归档索引仅作参考追踪
        """
        try:
            import os
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            rules_dir = os.path.join(os.path.expanduser("~"), "Documents", "LightBalance", "rules")

            anchor = KaprekarIdentityAnchor.get_instance()
            anchor.set_project_root(root_dir)
            anchor.set_anchor_rule_path(os.path.join(rules_dir, "identity_anchor.json"))

            result = anchor.auto_anchor()

            print(f"\n[INFO] 卡普雷卡尔身份锚定:")
            print(f"  模式: {'📂 从磁盘恢复（跳过计算）' if result.get('mode') == 'recovered' else '🔯 首次收敛（执行仪式）'}")
            print(f"  身份指纹: {result['fingerprint']}（来源: {result['fingerprint_source']}）")
            if result.get('mode') == 'recovered':
                print(f"  状态: ✅ 已锁定（无需计算，零延迟）")
                print(f"  一致性校验: {'✅ 通过' if result.get('consistency') else '❌ 未通过—请重新锚定'}")
            else:
                print(f"  收敛: {'✅' if result['converged'] else '❌'} → {result['fixed_point']}")
                print(f"  收敛步数: {result['total_steps']}")
                print(f"  锚定锁定: {'✅ 已锁定' if result['anchor_locked'] else '❌ 未锁定'}")
            print(f"  规则文件: {'✅ 已就绪' if result.get('anchor_applied') or result.get('mode') == 'recovered' else '❌ 未写入'}")
        except Exception as e:
            print(f"\n[INFO] 卡普雷卡尔身份锚定初始化跳过: {e}")

    def _initialize_automation(self):
        """初始化自动化管理器 - 按需触发，非定时"""
        if self._automation_manager is None:
            self._automation_manager = AutomationManager(self)
            self._automation_manager.start()

    def _self_inspection_on_startup(self):
        """启动时执行自检，发现自身变化（终端输出版）"""
        print("\n[INFO] 执行启动自检...")
        report = self._build_self_check_report()
        for line in report.split("\n"):
            print(line)
        self._generate_self_reflection_report()
        self._initialize_kaprekar_anchor()
        print("\n[OK] 启动自检完成")

    def run_self_check(self) -> str:
        """执行自检并返回结果文本（供工具调用，结果给用户看）"""
        report = self._build_self_check_report()
        self._generate_self_reflection_report()
        return report

    def _build_self_check_report(self) -> str:
        """构建自检报告文本"""
        lines = []
        try:
            rules_summary = self._rule_manager.get_rules_summary()
            lines.append("【规则层】")
            lines.append(f"  规则总数: {rules_summary['total_rules']}")
            lines.append(f"  历史版本数: {rules_summary['history_count']}")
            lines.append(f"  操作日志数: {rules_summary['total_operations']}")
            if rules_summary['last_modified']:
                lines.append(f"  最后修改: {rules_summary['last_modified']}")

            operation_log = self._rule_manager.get_operation_log(limit=5)
            if operation_log:
                lines.append(f"  最近操作:")
                for op in operation_log:
                    op_type = op.get('operation_type', '?')
                    target = op.get('target', '')
                    lines.append(f"    - [{op_type}] {target}")

            log_summary = self._log_keeper.get_today_summary()
            lines.append("")
            lines.append("【日志层】")
            lines.append(f"  总请求数: {log_summary['total_requests']}")
            lines.append(f"  各层级: {log_summary['by_layer']}")
            lines.append(f"  错误数: {log_summary['errors']}")
            if log_summary['start_time']:
                lines.append(f"  首次运行: {log_summary['start_time']}")
            if log_summary['last_time']:
                lines.append(f"  最后运行: {log_summary['last_time']}")

            archive_stats = self._archive_layer.get_statistics()
            lines.append("")
            lines.append("【归档层】")
            lines.append(f"  总闭环数: {archive_stats.get('total_loops', 0)}")
            lines.append(f"  已完成: {archive_stats.get('completed', 0)}")
            lines.append(f"  常用工具: {', '.join(archive_stats.get('most_used_tools', [])) or '无'}")

            lines.append("")
            lines.append("【身份锚定层】")
            try:
                anchor = KaprekarIdentityAnchor.get_instance()
                state = anchor.get_state()
                lines.append(f"  已收敛: {'✅' if state['is_converged'] else '❌'}")
                lines.append(f"  锚定锁定: {'✅ 已锁定' if state['anchor_locked'] else '❌ 未锁定'}")
                lines.append(f"  指纹值: {state['fingerprint'] or 'N/A'}")
                if state['anchor_locked']:
                    lines.append(f"  锁定时间: {state['lock_time'] or 'N/A'}")
                    lines.append(f"  指纹来源: {state['fingerprint_source']}")
                    # 校验身份一致性
                    from .kaprekar_anchor import KaprekarIdentityAnchor
                    # re-read project root for verification
                    import os as _os
                    anchor.set_project_root(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))
                    v = anchor.verify_identity_consistency()
                    lines.append(f"  身份一致性: {'✅ 一致' if v['consistent'] else '❌ 不一致'}")
            except Exception as e:
                lines.append(f"  状态: 获取失败 ({e})")

            lines.append("")
            lines.append("✅ 自检完成，系统运行正常")
        except Exception as e:
            lines.append(f"❌ 自检执行失败: {e}")
        return "\n".join(lines)
    
    def _generate_self_reflection_report(self):
        """生成自省报告"""
        try:
            # 获取规则摘要
            rules_summary = self._rule_manager.get_rules_summary()
            
            # 获取操作日志
            operation_log = self._rule_manager.get_operation_log(limit=10)
            
            # 获取日志摘要
            log_summary = self._log_keeper.get_today_summary()
            
            # 生成报告
            report = {
                "timestamp": datetime.now().isoformat(),
                "type": "startup_self_inspection",
                "rules": {
                    "total": rules_summary['total_rules'],
                    "names": rules_summary['rule_names'],
                    "history_count": rules_summary['history_count'],
                    "operations_count": rules_summary['total_operations'],
                    "last_modified": rules_summary['last_modified']
                },
                "operations": operation_log,
                "logs": {
                    "total_requests": log_summary['total_requests'],
                    "by_layer": log_summary['by_layer'],
                    "by_type": log_summary['by_type'],
                    "errors": log_summary['errors']
                },
                "archive": self._archive_layer.get_statistics()
            }
            
            # 记录到归档层
            self._archive_layer.store("self_inspection_reports", report)
            
            # 记录到日志
            trace_id = self._log_keeper._generate_trace_id()
            self._log_keeper.record_action(
                trace_id,
                "Startup self-inspection completed",
                result_code=0
            )
            
        except Exception as e:
            print(f"[WARN] 自省报告生成失败: {e}")
    
    def _setup_layers(self):
        """设置各层的连接和回调"""
        self._input_layer.add_filter(self._basic_noise_filter)

    def _basic_noise_filter(self, pheromone: Pheromone) -> bool:
        """基础噪声过滤"""
        if pheromone.source_type == SignalType.USER_TEXT:
            content = str(pheromone.content).strip()
            if len(content) < 1:
                return False
        return True

    def receive_user_input(self, text: str, metadata: Dict = None) -> Dict:
        """接收用户输入，启动一轮闭环"""
        # 记录输入层日志
        self._current_trace_id = self._log_keeper.record_input(text)
        
        # 实时监控：输入事件
        self._monitor.push_raw(
            layer="input",
            summary=f"用户输入: {text[:120]}",
            detail=text,
            trace_id=self._current_trace_id,
        )
        
        pheromone = self._input_layer.receive_user_text(text, metadata)
        return self._execute_loop([pheromone])

    def receive_signal(self, signal: Any, source: str, source_type: SignalType,
                       metadata: Dict = None) -> Dict:
        """接收通用信号"""
        pheromone = self._input_layer.receive(signal, source, source_type, metadata)
        return self._execute_loop([pheromone])

    def _execute_loop(self, pheromones: List[Pheromone]) -> Dict:
        """执行一轮完整的五元素闭环，并记录完整数据流"""
        loop_record = self._archive_layer.start_loop()
        self._current_loop_record = loop_record

        # 记录输入层数据到日志
        input_contents = []
        for p in pheromones:
            self._archive_layer.record_input(p.source, p.content)
            input_contents.append(str(p.content))

        try:
            # 中枢层处理
            tasks = self._center_layer.process(pheromones)
            self._archive_layer.record_task_generated(len(tasks))

            # 生成双面标签（人面+神面）
            user_input_text = input_contents[0] if input_contents else ""
            human_tag = TagEngine.classify_human_tag(user_input_text, tasks)
            void_tag = TagEngine.generate_void_tag(user_input_text, tasks)
            self._archive_layer.set_metadata("human_tag", human_tag)
            self._archive_layer.set_metadata("void_tag", void_tag)

            # Prompt 审查接线——每次闭环前挂载回调，暴露LLM消息体
            self._action_layer.on_prompt_built = self._on_prompt_built
            
            # 收集系统运行时数据并注入执行层
            data = PromptBuilder.collect_system_data(
                modification_tracker=self._rule_manager,
                archive_layer=self._archive_layer,
                session_start_time=self._session_start_time
            )
            data.current_provider = self._llm_router.get_current_provider().value
            data.remote_repo = "gitee.com/wang-wei-0688/lightbalance-core"
            self._action_layer.set_prompt_context(data)
            
            # 记录中枢层决策
            if tasks and self._current_trace_id:
                decision_chain = []
                selected_action = ""
                causality_reason = ""
                anomaly_info = {}
                for task in tasks:
                    decision_chain.append(task.task_type)
                    if task.tool_name:
                        decision_chain.append(f"tool:{task.tool_name}")
                    selected_action = task.description[:50] if task.description else task.task_type
                    if task.metadata:
                        causality_reason = task.metadata.get("decision_reason", "")
                        anomaly_level = task.metadata.get("anomaly_level", "")
                        anomaly_reasons = task.metadata.get("anomaly_reasons", [])
                        if anomaly_level:
                            anomaly_info = {
                                "level": anomaly_level,
                                "reasons": anomaly_reasons,
                            }

                self._log_keeper.record_center(
                    self._current_trace_id,
                    trigger="user_input" if input_contents else "system_signal",
                    decision_chain=decision_chain,
                    selected_action=selected_action,
                    causality_reason=causality_reason,
                    anomaly_info=anomaly_info,
                )

                # 实时监控：中枢决策
                self._monitor.push_raw(
                    layer="center",
                    summary=f"决策: {selected_action[:100]}",
                    detail=f"决策链: {', '.join(decision_chain)}\n原因: {causality_reason}",
                    trace_id=self._current_trace_id,
                )

            final_text_response = None
            final_tool_result = None

            for task in tasks:
                # 记录执行层开始
                access_archives = []
                if hasattr(task, 'metadata') and task.metadata:
                    if 'original_content' in task.metadata:
                        access_archives.append("memory_context")
                
                # 执行任务
                result = self._action_layer.execute_task(task)

                # 记录执行层结果
                if self._current_trace_id:
                    self._log_keeper.record_action(
                        self._current_trace_id,
                        execute=task.task_type,
                        access_archives=access_archives,
                        result_code=0 if result.success else 1,
                        error=str(result.error) if result.error else ""
                    )
                    # 实时监控：执行事件
                    result_summary = str(result.result)[:150] if result.success else f"失败: {result.error}"
                    self._monitor.push_raw(
                        layer="action",
                        summary=f"执行: {task.task_type} {'✅' if result.success else '❌'}",
                        detail=result_summary,
                        trace_id=self._current_trace_id,
                        level="ERROR" if not result.success else "INFO",
                    )

                if result.success:
                    self._archive_layer.record_task_completed()
                    if task.tool_name:
                        self._archive_layer.record_tool_usage(task.tool_name, result.result)
                else:
                    self._archive_layer.record_task_failed()

                if task.task_type == "dialogue" and result.success:
                    final_text_response = result.result
                    # 内容就绪——立即通知外部（UI可提前显示，不等归档）
                    if self.content_ready_callback:
                        self.content_ready_callback(final_text_response)
                    self._archive_layer.record_output(result.result)
                elif task.task_type == "anomaly_clarification" and result.success:
                    final_text_response = result.result
                    if self.content_ready_callback:
                        self.content_ready_callback(final_text_response)
                    self._archive_layer.record_output(result.result)
                elif task.task_type == "heavy_reasoning" and result.success:
                    final_text_response = result.result
                    if self.content_ready_callback:
                        self.content_ready_callback(final_text_response)
                    self._archive_layer.record_output(result.result)
                elif task.requires_tool:
                    final_tool_result = result.result
                    output = self._output_layer.output_tool_result(
                        task.tool_name or "reasoning",
                        result.result,
                        result.execution_time
                    )
                    self._archive_layer.record_output(output)
                    # 工具结果就绪——通知UI显示
                    if self.content_ready_callback and result.success:
                        tool_msg = str(result.result.get("message", "")) if isinstance(result.result, dict) else str(result.result)
                        self.content_ready_callback(tool_msg or f"工具[{task.tool_name}]执行完成")

            if final_text_response:
                final_output = self._output_layer.output(final_text_response)
            elif final_tool_result:
                tool_msg = str(final_tool_result.get("message", "")) if isinstance(final_tool_result, dict) else str(final_tool_result)
                final_output = self._output_layer.output(tool_msg or "工具执行完成")
            else:
                final_output = self._output_layer.output_success("闭环完成")

            # 记录输出层
            if self._current_trace_id:
                content = final_output.get("content", "")
                self._log_keeper.record_output(
                    self._current_trace_id,
                    expression=content,
                    format_type=final_output.get("format", "text")
                )
                # 实时监控：输出事件
                self._monitor.push_raw(
                    layer="output",
                    summary=f"输出: {content[:150]}",
                    detail=content[:2000],
                    trace_id=self._current_trace_id,
                )

            # 记录归档层
            archive_hash = loop_record.get("hash", "") if isinstance(loop_record, dict) else ""
            if self._current_trace_id:
                self._log_keeper.record_archive(
                    self._current_trace_id,
                    indexed=True,
                    hash_value=archive_hash
                )
                # 实时监控：归档事件
                self._monitor.push_raw(
                    layer="archive",
                    summary="闭环完成 · 已归档",
                    trace_id=self._current_trace_id,
                )

            if self._memory_system.should_invoke_self_reflection():
                reflection = self._generate_self_reflection()
                self._archive_layer.set_self_reflection(reflection)

            self._archive_layer.complete_loop("completed")

            # ── 闭环后：差分感知采样 ──
            try:
                from core.evolution.diff_sensor import AggregatedDiffSensor
                from core.evolution.diff_history import record_diff_cycle
                sensor = AggregatedDiffSensor()
                signals = sensor.collect_all()
                loop_id = loop_record.get("loop_id") if isinstance(loop_record, dict) else None
                record_diff_cycle(signals, loop_id)
            except Exception:
                pass

        except Exception as e:
            # 记录错误日志
            if self._current_trace_id:
                self._log_keeper.record_error(
                    self._current_trace_id,
                    layer="coordinator",
                    error=str(e)
                )
                # 实时监控：错误事件
                self._monitor.push_raw(
                    layer="error",
                    summary=f"异常: {str(e)[:120]}",
                    detail=str(e),
                    trace_id=self._current_trace_id,
                    level="ERROR",
                )
            
            self._archive_layer.complete_loop(f"error: {str(e)}")
            final_output = self._output_layer.output_error(str(e))

        finally:
            self._current_loop_record = None
            self._current_trace_id = None

        return final_output

    def _generate_self_reflection(self) -> str:
        """生成自省内容"""
        stats = self._archive_layer.get_statistics()
        recent_loops = self._archive_layer.get_recent_loops(3)

        reflection = f"第 {stats['total_loops']} 轮闭环完成。"

        if recent_loops:
            last_input = recent_loops[-1].get("input_preview", "")
            if last_input:
                reflection += f" 最近输入: {last_input[:50]}..."

        return reflection

    def run_continuous(self, interval: float = 0.1):
        """持续运行模式（后台守护）"""
        self._running = True
        while self._running:
            pending = self._input_layer.fetch_pending(max_count=5)
            if pending:
                self._execute_loop(pending)

    def stop(self):
        """停止运行"""
        self._running = False
        if self._current_loop_record:
            self._archive_layer.interrupt_loop()
        
        # 关闭日志守护器
        self._log_keeper.close()

    def get_status(self) -> Dict:
        """获取系统状态"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return {
            "current_time": now,
            "session_start_time": self._session_start_time,
            "running": self._running,
            "input_buffer_size": self._input_layer.get_buffer_size(),
            "has_urgent": self._input_layer.has_urgent(),
            "pending_tasks": len(self._center_layer.get_pending_tasks()),
            "running_tasks": len(self._center_layer.get_running_tasks()),
            "archive_stats": self._archive_layer.get_statistics(),
            "llm_available": self._llm_router.is_available(),
            "current_provider": self._llm_router.get_current_provider().value,
            "log_summary": self._log_keeper.get_today_summary(),
            "rules_summary": self._rule_manager.get_rules_summary()
        }

    def process_with_llm(self, messages: List[Dict], tools: List = None) -> Dict:
        """使用 LLM 处理对话"""
        result = self._llm_router.chat(messages, tools)
        return result

    def process_stream(self, messages: List[Dict], tools: List = None):
        """流式处理"""
        yield from self._llm_router.chat_stream(messages, tools)

    def query_memory(self, query: str, limit: int = 5) -> List[Dict]:
        """查询记忆"""
        return self._memory_system.query_memory(query, limit)

    def get_context_for_prompt(self, max_loops: int = 3) -> str:
        """获取用于 prompt 的上下文"""
        return self._memory_system.get_context_for_prompt(max_loops)

    def execute_tool(self, tool_name: str, params: Dict) -> Dict:
        """直接执行工具"""
        return self._action_layer._execute_tool(Task(
            tool_name=tool_name,
            tool_params=params
        ))

    def get_archive_statistics(self) -> Dict:
        """获取归档统计"""
        return self._archive_layer.get_statistics()

    def get_log_summary(self) -> Dict:
        """获取日志摘要（自省数据）"""
        return self._log_keeper.get_today_summary()

    def query_trace(self, trace_id: str) -> List[Dict]:
        """查询完整因果链（自省接口）"""
        return self._log_keeper.query_by_trace_id(trace_id)

    def query_layer_logs(self, layer: str, limit: int = 10) -> List[Dict]:
        """查询指定层级的日志"""
        return self._log_keeper.query_by_layer(layer, limit)
    
    # === 规则管理接口（自省能力扩展）===
    
    def get_rules_summary(self) -> Dict:
        """获取规则摘要（自省接口）"""
        return self._rule_manager.get_rules_summary()
    
    def get_rule(self, rule_name: str) -> Optional[Dict]:
        """获取指定规则（自省接口）"""
        return self._rule_manager.get_rule(rule_name)
    
    def set_rule(self, rule_name: str, content: Dict, reason: str = "") -> bool:
        """修改或创建规则（自省接口）"""
        return self._rule_manager.set_rule(rule_name, content, reason)
    
    def delete_rule(self, rule_name: str, reason: str = "") -> bool:
        """删除规则（自省接口）"""
        return self._rule_manager.delete_rule(rule_name, reason)
    
    def get_rules_history(self, rule_name: str = None) -> List[Dict]:
        """获取规则历史版本（自省接口）"""
        return self._rule_manager.get_history(rule_name)
    
    def get_operation_log(self, limit: int = 20) -> List[Dict]:
        """获取操作日志（自省接口）"""
        return self._rule_manager.get_operation_log(limit)
    
    def rollback_rules(self, steps: int = 1) -> List[Dict]:
        """回滚最近N步规则操作（自省接口）"""
        return self._rule_manager.rollback(steps)
    
    def rollback_to_version(self, rule_name: str, version_timestamp: str) -> bool:
        """回滚到指定版本（自省接口）"""
        return self._rule_manager.rollback_to_version(rule_name, version_timestamp)
    
    def validate_rules(self) -> Dict[str, bool]:
        """验证规则完整性（自省接口）"""
        return self._rule_manager.validate_rules()
    
    # 自动化管理方法
    def enable_auto_upload(self, interval_hours: int = 24):
        """启用自动上传"""
        if self._automation_manager:
            self._automation_manager.enable_auto_upload(interval_hours)
            return {"success": True, "message": f"自动上传已启用，间隔 {interval_hours} 小时"}
        return {"success": False, "message": "自动化管理器未初始化"}
    
    def disable_auto_upload(self):
        """禁用自动上传"""
        if self._automation_manager:
            self._automation_manager.disable_auto_upload()
            return {"success": True, "message": "自动上传已禁用"}
        return {"success": False, "message": "自动化管理器未初始化"}
    
    def enable_auto_summary(self, interval_hours: int = 6):
        """启用自动总结"""
        if self._automation_manager:
            self._automation_manager.enable_auto_summary(interval_hours)
            return {"success": True, "message": f"自动总结已启用，间隔 {interval_hours} 小时"}
        return {"success": False, "message": "自动化管理器未初始化"}
    
    def disable_auto_summary(self):
        """禁用自动总结"""
        if self._automation_manager:
            self._automation_manager.disable_auto_summary()
            return {"success": True, "message": "自动总结已禁用"}
        return {"success": False, "message": "自动化管理器未初始化"}
    
    def get_automation_status(self):
        """获取自动化状态"""
        if self._automation_manager:
            return self._automation_manager.get_status()
        return {"error": "自动化管理器未初始化"}
    
    def list_automation_tasks(self):
        """列出自动化任务"""
        if self._automation_manager:
            return self._automation_manager.list_tasks()
        return []
    
    def execute_automation_task(self, task_id: str):
        """执行自动化任务"""
        if self._automation_manager:
            self._automation_manager.execute_task(task_id)
            return {"success": True, "message": f"任务 {task_id} 已执行"}
        return {"success": False, "message": "自动化管理器未初始化"}
    
    def get_self_changes(self, since_timestamp: str = None) -> Dict:
        """获取自身变化（自省接口）
        
        :param since_timestamp: 起始时间戳（ISO格式），None表示从启动开始
        :return: 变化报告
        """
        try:
            # 获取操作日志
            operation_log = self._rule_manager.get_operation_log(limit=100)
            
            # 过滤时间范围
            if since_timestamp:
                operation_log = [
                    op for op in operation_log 
                    if op['timestamp'] >= since_timestamp
                ]
            
            # 获取规则历史
            rules_history = self._rule_manager.get_rules_history()
            
            # 获取日志摘要
            log_summary = self._log_keeper.get_today_summary()
            
            # 获取最近的错误
            error_logs = self._log_keeper.query_by_layer("ERROR", limit=10)
            
            # 生成变化报告
            changes = {
                "timestamp": datetime.now().isoformat(),
                "query_since": since_timestamp or "startup",
                "operations": {
                    "count": len(operation_log),
                    "details": operation_log
                },
                "rules": {
                    "history_count": len(rules_history),
                    "recent_changes": rules_history[:5] if rules_history else []
                },
                "logs": {
                    "total_requests": log_summary['total_requests'],
                    "errors": log_summary['errors'],
                    "recent_errors": error_logs
                },
                "summary": self._generate_changes_summary(operation_log, log_summary)
            }
            
            return changes
        except Exception as e:
            return {
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_changes_summary(self, operation_log: List[Dict], log_summary: Dict) -> str:
        """生成变化摘要"""
        if not operation_log:
            return "自启动以来无规则变更"
        
        summary_parts = []
        
        # 规则变更统计
        set_count = sum(1 for op in operation_log if op['operation_type'] == 'SET_RULE')
        delete_count = sum(1 for op in operation_log if op['operation_type'] == 'DELETE_RULE')
        rollback_count = sum(1 for op in operation_log if 'ROLLBACK' in op['operation_type'])
        
        if set_count > 0:
            summary_parts.append(f"修改规则 {set_count} 次")
        if delete_count > 0:
            summary_parts.append(f"删除规则 {delete_count} 次")
        if rollback_count > 0:
            summary_parts.append(f"回滚操作 {rollback_count} 次")
        
        # 运行统计
        if log_summary['total_requests'] > 0:
            summary_parts.append(f"处理请求 {log_summary['total_requests']} 次")
        
        if log_summary['errors'] > 0:
            summary_parts.append(f"发生错误 {log_summary['errors']} 次")
        
        return "；".join(summary_parts) if summary_parts else "无显著变化"


class FiveElementsAgent:
    """五元素 Agent - 对外暴露的统一接口

    提供简洁的 chat 接口，内部调度完整的五元素闭环
    """

    def __init__(self, config: Dict = None):
        self._coordinator = FiveElementsCoordinator(config)
        self._system_prompt = config.get("system_prompt", "你是一个智能助手。") if config else "你是一个智能助手。"

    def chat(self, user_input: str, on_content_ready: callable = None, on_prompt_built: callable = None) -> Dict:
        """单轮对话

        Args:
            user_input: 用户输入文本
            on_content_ready: 可选回调——内容就绪时立即调用（不等归档完成）
                             回调签名: on_content_ready(content_text: str)
            on_prompt_built: 可选回调——LLM调用前暴露实际消息体
                            回调签名: on_prompt_built(messages: list)
        """
        # 包裹回调：自动向监控推送事件
        original_prompt_built = on_prompt_built
        def _wrapped_prompt_built(messages):
            try:
                msg_str = json.dumps(messages, ensure_ascii=False)[:2000]
                self._coordinator._monitor.push_raw(
                    layer="center",
                    summary=f"Prompt → LLM ({len(messages)} 条消息)",
                    detail=msg_str,
                    trace_id=self._coordinator._current_trace_id or "",
                )
            except Exception:
                pass
            if original_prompt_built:
                original_prompt_built(messages)

        original_content_ready = on_content_ready
        def _wrapped_content_ready(text):
            try:
                self._coordinator._monitor.push_raw(
                    layer="output",
                    summary=f"LLM 响应: {text[:150]}",
                    detail=text[:2000],
                    trace_id=self._coordinator._current_trace_id or "",
                )
            except Exception:
                pass
            if original_content_ready:
                original_content_ready(text)

        self._coordinator.content_ready_callback = _wrapped_content_ready
        self._coordinator._on_prompt_built = _wrapped_prompt_built
        return self._coordinator.receive_user_input(user_input)

    def chat_stream(self, user_input: str):
        """流式对话"""
        context = self._coordinator.get_context_for_prompt()
        messages = [
            {"role": "system", "content": self._system_prompt},
            {"role": "user", "content": user_input}
        ]

        if context:
            messages.insert(1, {"role": "system", "content": f"近期上下文:\n{context}"})

        for chunk in self._coordinator.process_stream(messages):
            yield chunk

    def get_status(self) -> Dict:
        """获取状态"""
        return self._coordinator.get_status()

    def query_memory(self, query: str) -> List[Dict]:
        """查询记忆"""
        return self._coordinator.query_memory(query)

    def execute_tool(self, tool_name: str, params: Dict) -> Dict:
        """执行工具"""
        return self._coordinator.execute_tool(tool_name, params)

    def stop(self):
        """停止"""
        self._coordinator.stop()
    
    # 自动化管理接口
    def enable_auto_upload(self, interval_hours: int = 24):
        """启用自动上传"""
        return self._coordinator.enable_auto_upload(interval_hours)
    
    def disable_auto_upload(self):
        """禁用自动上传"""
        return self._coordinator.disable_auto_upload()
    
    def enable_auto_summary(self, interval_hours: int = 6):
        """启用自动总结"""
        return self._coordinator.enable_auto_summary(interval_hours)
    
    def disable_auto_summary(self):
        """禁用自动总结"""
        return self._coordinator.disable_auto_summary()
    
    def get_automation_status(self):
        """获取自动化状态"""
        return self._coordinator.get_automation_status()
    
    def list_automation_tasks(self):
        """列出自动化任务"""
        return self._coordinator.list_automation_tasks()
    
    def execute_automation_task(self, task_id: str):
        """执行自动化任务"""
        return self._coordinator.execute_automation_task(task_id)

    def query_trace(self, trace_id: str) -> List[Dict]:
        """查询完整因果链"""
        return self._coordinator.query_trace(trace_id)

    def get_log_summary(self) -> Dict:
        """获取日志摘要"""
        return self._coordinator.get_log_summary()
