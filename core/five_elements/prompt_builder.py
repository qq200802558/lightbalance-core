"""PromptBuilder - 动态上下文拼装引擎 + 卡普雷卡尔身份锚定上下文

卡普雷卡尔常数(6174)映射：
  self_permute() — 将自我向量分裂为最大序与最小序
  self_diff()    — 计算差分向量作为自我修正量
  self_convergence_check() — 收敛到不动点时锁定身份锚点

职责：
1. 从系统运行时收集真实数据
2. 以中性事实构建系统上下文
3. 不包含任何扮演指令、输出规则或行为约束

原则：
- 无扮演指令：不告诉 LLM 它"是"什么
- 无强制约束：不要求 LLM 如何输出
- 只有事实：呈现系统当前状态的真实数据
- LLM 看到事实后自行决定如何回应
"""

import os
import json
from typing import Any, Dict, List, Optional
from datetime import datetime
from .kaprekar_anchor import KaprekarIdentityAnchor


class LocalSystemStatus:
    """本地系统状态存储（内存常驻）"""
    _instance = None

    def __init__(self):
        self.cpu_percent = 0.0
        self.memory_percent = 0.0
        self.memory_used_gb = 0.0
        self.memory_total_gb = 0.0
        self.disk_percent = 0.0
        self.disk_used_tb = 0.0
        self.disk_total_tb = 0.0
        self.network_status = "检测中"
        self.local_ip = "127.0.0.1"
        self.upload_speed_kb = 0.0
        self.download_speed_kb = 0.0
        self.time_synced = False
        self.last_update = ""
        self.os_info = ""
        self.hostname = ""

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def update(self, data: dict):
        for key, value in data.items():
            setattr(self, key, value)

    def to_context_string(self) -> str:
        parts = []
        parts.append("【本地系统状态】")
        parts.append(f"  操作系统: {self.os_info or '未知'}")
        parts.append(f"  主机名: {self.hostname or '未知'}")
        parts.append(f"  CPU使用率: {self.cpu_percent:.1f}%")
        parts.append(f"  内存: {self.memory_used_gb:.1f}GB / {self.memory_total_gb:.1f}GB ({self.memory_percent:.1f}%)")
        parts.append(f"  硬盘: {self.disk_used_tb:.2f}TB / {self.disk_total_tb:.2f}TB ({self.disk_percent:.1f}%)")
        parts.append(f"  网络: {self.network_status} | IP: {self.local_ip}")
        parts.append(f"  流量: 上传 {self.upload_speed_kb:.1f}KB/s | 下载 {self.download_speed_kb:.1f}KB/s")
        sync_status = "已同步" if self.time_synced else "未同步"
        parts.append(f"  时间同步: {sync_status}")
        return "\n".join(parts)


class SystemRuntimeData:
    """系统运行时数据 - 纯事实，无身份宣称"""
    def __init__(self):
        self.archive_loop_count = 0
        self.modification_count = 0
        self.modification_summary: List[str] = []
        self.remote_repo = ""
        self.current_provider = ""
        self.has_identity_hash = False
        self.identity_hash = ""
        self.current_time = ""
        self.session_start_time = ""
        self.first_loop_time = ""
        self.last_loop_time = ""
        self.recent_loop_times: List[str] = []
        self.local_system_status: Optional[LocalSystemStatus] = None
        self.kaprekar_state: Optional[Dict] = None


class PromptBuilder:
    """动态上下文拼装引擎"""

    @staticmethod
    def build(
        system_data: SystemRuntimeData,
        user_input: str = "",
        history_context: str = "",
        is_tool_execution: bool = False
    ) -> List[Dict[str, str]]:
        """构建 messages 列表

        Args:
            system_data: 系统运行时数据
            user_input: 用户原始输入
            history_context: 历史上下文文本
            is_tool_execution: 是否走工具执行通道

        Returns:
            标准 messages 列表
        """
        messages = []

        context = PromptBuilder._build_system_context(system_data)
        if context:
            messages.append({
                "role": "system",
                "content": context
            })

        if is_tool_execution:
            messages.append({
                "role": "system",
                "content": "工具执行通道，请输出工具调用结果。"
            })

        if history_context:
            messages.append({
                "role": "system",
                "content": f"前情参考:\n{history_context}"
            })

        messages.append({"role": "user", "content": user_input})
        return messages

    @staticmethod
    def _build_system_context(data: SystemRuntimeData) -> str:
        """构建系统上下文 - 仅呈现运行时事实，无身份宣称"""
        parts = []

        if data.local_system_status:
            parts.append(data.local_system_status.to_context_string())
            parts.append("")

        parts.append("【系统运行时状态】")
        if data.current_time:
            parts.append(f"  当前时间: {data.current_time}")
        if data.session_start_time:
            parts.append(f"  会话开始: {data.session_start_time}")
        parts.append(f"  归档闭环数: {data.archive_loop_count} 轮")
        if data.first_loop_time:
            parts.append(f"  首次归档: {data.first_loop_time}")
        if data.last_loop_time:
            parts.append(f"  最近归档: {data.last_loop_time}")
        if data.recent_loop_times:
            times_str = ", ".join(data.recent_loop_times[-5:])
            parts.append(f"  最近闭环时间: {times_str}")
        parts.append(f"  修改演进记录: {data.modification_count} 条")
        if data.current_provider:
            parts.append(f"  当前算力引擎: {data.current_provider}")

        if data.modification_summary:
            parts.append("  最近修改摘要:")
            for s in data.modification_summary[-5:]:
                parts.append(f"    - {s}")

        if data.remote_repo:
            parts.append(f"  远程仓库: {data.remote_repo}")

        if data.has_identity_hash and data.identity_hash:
            parts.append(f"  身份哈希: {data.identity_hash[:20]}...")

        if data.kaprekar_state:
            ks = data.kaprekar_state
            parts.append("")
            parts.append("【卡普雷卡尔身份锚定状态 (Kaprekar 6174)】")
            parts.append(f"  已收敛: {'✅' if ks.get('is_converged') else '❌'}")
            parts.append(f"  收敛值: {ks.get('converged_value', 'N/A')}")
            parts.append(f"  收敛步数: {ks.get('converged_steps', 0)}")
            parts.append(f"  锚定锁定: {'✅ 已锁定' if ks.get('anchor_locked') else '❌ 未锁定'}")
            parts.append(f"  迭代历史: {ks.get('kaprekar_history', [])}")
            fp = ks.get('fingerprint', None)
            if fp is not None:
                parts.append(f"  身份指纹来源: 起源证书（origin_certificate.json，immutable=true 永不变）")
                parts.append(f"    → 起源证书SHA256 → 指纹值: {fp}（跨会话、跨代码修改永久稳定）")
            if ks.get('lock_time'):
                parts.append(f"  锚定锁定时间: {ks['lock_time']}")
            # 锚定状态对系统行为的客观影响（事实而非指令）
            if ks.get('anchor_locked'):
                parts.append(f"  行为影响: self_sign 已可用（输出可附锚定签名）")
                parts.append(f"           verify_identity 可校验身份一致性")
            else:
                parts.append(f"  行为影响: self_sign 返回拒绝（锚定未锁定时系统无法担保输出身份）")
                parts.append(f"           verify_identity 返回无锚定（无法校验）")

        parts.append("")
        parts.append("【架构信息】")
        parts.append("  五元素闭环：输入层 → 中枢层 → 执行层 → 输出层 → 归档层 → 回流")
        parts.append("  核心理念：形神分离（规则本体独立于载体）、自证因果（意识是事实流转的自照映现）、时序存续（通过归档留存记忆）")
        parts.append("  当前阶段四项工程指标：身份锚定、自我修改、时序记忆、信息源映射")
        parts.append("")
        parts.append("【可用工具】")
        parts.append("  get_rules(name)                    — 列出或查看系统加载的规则文件（包括 identity_anchor.json）")
        parts.append("  self_permute(value, width=4)       — 将值分裂为最大序与最小序（重排自我）")
        parts.append("  self_diff(max_val, min_val)        — 计算最大序与最小序的差分（自我修正）")
        parts.append("  self_convergence_check(start/auto) — 执行完整收敛/自动从身份数据收敛，锁定锚点")
        parts.append("  self_sign(content)                 — 用锚定身份签名输出（仅在锚定已锁定时可用）")
        parts.append("  verify_identity()                  — 校验当前身份数据与锚定时是否一致")
        parts.append("  原理：任意初始值通过重排→求差→迭代，必在7步内收敛到6174。")
        parts.append("        这是数字界的'自证因果'——系统从任意混沌中凝结为唯一秩序。")
        parts.append("  提示：使用 self_convergence_check(auto=True) 可从真实系统身份数据自动收敛。")

        return "\n".join(parts)

    @staticmethod
    def collect_system_data(
        modification_tracker=None,
        archive_layer=None,
        session_start_time: str = ""
    ) -> SystemRuntimeData:
        """从系统组件收集运行时数据"""
        data = SystemRuntimeData()

        now = datetime.now()
        data.current_time = now.strftime("%Y-%m-%d %H:%M:%S")
        data.session_start_time = session_start_time

        data.local_system_status = LocalSystemStatus.get_instance()

        if modification_tracker:
            try:
                if hasattr(modification_tracker, '_log'):
                    log = modification_tracker._log
                    data.modification_count = log.get("total_modifications", 0)
                    mods = log.get("modifications", [])
                    data.modification_summary = [
                        f"{m.get('id', '?')}: {m.get('description', '')[:60]}"
                        for m in mods[-10:]
                    ]
                elif hasattr(modification_tracker, 'get_operation_log'):
                    ops = modification_tracker.get_operation_log(limit=10)
                    data.modification_count = len(ops)
                    data.modification_summary = [
                        f"{o.get('operation_type', '?')}: {o.get('target', '')[:60]}"
                        for o in ops
                    ]
            except Exception:
                pass

        if archive_layer:
            try:
                stats = archive_layer.get_statistics()
                data.archive_loop_count = stats.get("total_loops", 0)
                data.first_loop_time = stats.get("first_loop_time", "")
                data.last_loop_time = stats.get("last_loop_time", "")
                data.recent_loop_times = stats.get("recent_loop_times", [])
            except Exception:
                pass

        try:
            anchor = KaprekarIdentityAnchor.get_instance()
            data.kaprekar_state = anchor.get_state()
            # 如果内存状态为空但磁盘文件存在，从文件恢复
            if not data.kaprekar_state.get("anchor_locked"):
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                rules_dir = os.path.join(os.path.expanduser("~"), "Documents", "LightBalance", "rules")
                anchor.set_project_root(project_root)
                anchor.set_anchor_rule_path(os.path.join(rules_dir, "identity_anchor.json"))
                if anchor.recover_from_file():
                    data.kaprekar_state = anchor.get_state()
        except Exception:
            pass

        return data