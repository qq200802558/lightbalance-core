"""Agent 核心调度 - 纯壳层：LLM 是唯一大脑，Plaw 只执行"""
import json
import os
import time
from datetime import datetime
from core.llm import LLMClient
from core.tools import tool_descriptions, load_command_memory, load_environment
from core.plan_manager import load_current_plan, format_plan_for_prompt
from core.skill_engine import format_skills_for_prompt
from core.long_task import PlanSession, set_active_session, get_active_session

# ==== 子模块导入（每个模块 ≤ 100 行，职责单一） ====
from .prompt_builder import _build_enhanced_prompt
from .compress import _compress_history
from .chat_sync import _chat_sync_loop
from .stream import chat_stream as _chat_stream_impl


# ==== 模板应答（每模板独立文件） ====
TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "skills", "templates",
)


def _load_templates():
    """加载 skills/templates/ 下所有独立模板文件"""
    templates = []
    try:
        if not os.path.isdir(TEMPLATES_DIR):
            return templates
        for fname in sorted(os.listdir(TEMPLATES_DIR)):
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(TEMPLATES_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    triggers = data.get("triggers", [])
                    response = data.get("response", "")
                    brief = data.get("brief", False)
                    if triggers and response:
                        templates.append({
                            "triggers": triggers,
                            "response": response,
                            "brief": brief,
                        })
            except Exception:
                continue  # 单个文件损坏不影响其他
    except Exception:
        pass
    return templates


class Agent:
    def __init__(self, llm_client: LLMClient, system_prompt: str = None, max_tool_rounds: int = 10):
        self.llm = llm_client
        self.base_system_prompt = system_prompt or "你是一个智能的个人助手。"
        self.messages = []
        self.tool_defs = tool_descriptions()
        self.max_tool_rounds = max_tool_rounds
        self._stop_requested = False
        self._reset_conversation()
        self._on_llm_request = None
        self._on_tool_debug = None
        self._on_llm_response = None
        self._on_llm_error = None
        self._pending_skill_draft = None
        # 长任务计划模式
        self._plan_mode = False
        self._plan_session = None

    def stop(self):
        self._stop_requested = True

    def _reset_conversation(self):
        self.messages = [{"role": "system", "content": self._build_enhanced_prompt()}]

    def clear_history(self):
        self._reset_conversation()
        self._stop_requested = False
        self._pending_skill_draft = None
        self._plan_mode = False
        self._plan_session = None
        set_active_session(None)

    def _user_forbids_tools(self, text: str) -> bool:
        forbid = ["不要调用工具", "不用工具", "直接回答", "不要用工具", "别调用工具", "不要使用工具", "不用调用工具"]
        return any(p in text.lower() for p in forbid)

    @staticmethod
    def _detect_save_intent(text: str) -> bool:
        keywords = ["保存", "好", "好的", "是", "存", "固化", "要", "可以", "行", "嗯", "ok", "yes", "y"]
        lower = text.lower().strip()
        return lower in keywords or any(kw in lower for kw in keywords)

    def _save_current_as_skill(self) -> dict:
        if not self._pending_skill_draft:
            return {}
        try:
            from core.skill_engine import record_pattern
            user_input = self._pending_skill_draft.get("user_input", "")
            tools = self._pending_skill_draft.get("tools", [])
            if user_input and tools:
                return record_pattern(user_input, tools, force=True)
        except Exception as e:
            return {"error": str(e)}
        return {}

    @staticmethod
    def _check_template(user_input: str):
        templates = _load_templates()
        for t in templates:
            for trigger in t.get("triggers", []):
                # 短触发词（≤3字符）精确匹配：防止"测试"误匹配"测试计划"
                if len(trigger) <= 3:
                    clean = user_input.strip().rstrip('？?!！。.，,、；:： ')
                    if clean == trigger:
                        return t["response"], t.get("brief", False)
                # 长触发词（≥4字符）子串匹配：如"你有意识吗"
                else:
                    if trigger in user_input:
                        return t["response"], t.get("brief", False)
        return None

    def _build_enhanced_prompt(self):
        return _build_enhanced_prompt(self)

    def _inject_plan_context(self):
        """在 system prompt 中注入计划进度"""
        if not self._plan_session:
            return
        progress = self._plan_session.progress_text()
        # 找到 system 消息，附加计划进度
        for msg in self.messages:
            if msg.get("role") == "system":
                content = msg.get("content", "")
                # 移除旧的计划上下文再追加新的
                parts = content.split("\n\n【当前工作计划进度】")
                msg["content"] = parts[0] + f"\n\n【当前工作计划进度】\n{progress}"
                break

    def _compress_history(self):
        _compress_history(self)

    def _chat_sync_loop(self):
        return _chat_sync_loop(self)

    def _run_plan_loop(self) -> str:
        """计划模式异步循环：LLM 自主调用工具，直到 complete_plan"""
        self._plan_mode = True
        self._plan_session = get_active_session()
        max_rounds = 50

        try:
            return self._run_plan_loop_body(max_rounds)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            set_active_session(None)
            self._plan_mode = False
            self._plan_session = None
            return f"\n\n❌ 计划循环异常: {e}\n{err[:500]}"

    def _run_plan_loop_body(self, max_rounds: int) -> str:
        """计划循环体（抽离以便捕获全局异常）"""
        for _round in range(max_rounds):
            if self._stop_requested:
                set_active_session(None)
                self._plan_mode = False
                return "\n\n⏹️ 计划执行已停止"

            # 注入当前进度到 system prompt
            self._inject_plan_context()

            if self._on_llm_request:
                self._on_llm_request(list(self.messages),
                                      [t['function']['name'] for t in (self.tool_defs or [])])

            _req_start = time.time()
            try:
                resp = self.llm.chat(self.messages, tools=self.tool_defs)
            except Exception as e:
                if self._on_llm_error:
                    self._on_llm_error(str(e))
                set_active_session(None)
                self._plan_mode = False
                return f"\n\n❌ 计划执行出错: {e}"

            _req_dur = (time.time() - _req_start) * 1000
            choice = resp.choices[0]
            msg = choice.message
            content = msg.content or ""
            reasoning = getattr(msg, "reasoning_content", None) or ""

            if self._on_llm_response:
                self._on_llm_response(content[:100] or reasoning[:100] or "(计划中)", _req_dur)

            # 没有工具调用 → 保存消息继续
            if not msg.tool_calls:
                saved = {"role": "assistant", "content": content or reasoning[:200] or "(继续执行)"}
                if reasoning:
                    saved["reasoning_content"] = reasoning
                self.messages.append(saved)
                # 计划完成但没调 complete_plan → 检查进度
                plan_session = get_active_session()
                if not plan_session or plan_session.is_complete():
                    self._plan_mode = False
                    return "\n\n🏁 工作计划已自动完成。"
                continue

            # 有工具调用
            msg_dict = {"role": "assistant", "content": msg.content or ""}
            if reasoning:
                msg_dict["reasoning_content"] = reasoning
            msg_dict["tool_calls"] = [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
            self.messages.append(msg_dict)

            for tc in msg.tool_calls:
                if self._stop_requested:
                    set_active_session(None)
                    self._plan_mode = False
                    return "\n\n⏹️ 计划执行已停止"

                func_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {}

                # 特殊处理计划控制工具
                if func_name == "complete_plan":
                    result = self._handle_plan_tool("complete_plan", args)
                    # 必须在返回前追加 tool 响应，保证对话历史完整
                    self.messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                    if self._on_tool_debug:
                        self._on_tool_debug(func_name, args, result)
                    self._plan_mode = False
                    self._plan_session = None
                    set_active_session(None)
                    return f"\n\n{result}"

                if func_name in ("complete_step",):
                    result = self._handle_plan_tool(func_name, args)
                else:
                    from core.tools import execute_tool
                    result = execute_tool(func_name, args)

                if self._on_tool_debug:
                    self._on_tool_debug(func_name, args, result)

                self.messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

                # 跟踪模式识别
                try:
                    from core.skill_engine import record_pattern
                    last_user = ""
                    for m in reversed(self.messages):
                        if m.get("role") == "user":
                            last_user = str(m.get("content", ""))[:100]
                            break
                    if last_user:
                        record_pattern(last_user, [func_name])
                except Exception:
                    pass

            # 如果计划已完成但 LLM 没调 complete_plan
            plan_session = get_active_session()
            if not plan_session or plan_session.is_complete():
                self._plan_mode = False
                self._plan_session = None
                return "\n\n🏁 工作计划已自动完成。"

        # 超轮数
        set_active_session(None)
        self._plan_mode = False
        return "\n\n⚠️ 计划执行达到最大轮数（50），请确认是否需要继续执行。"

    def _handle_plan_tool(self, func_name: str, args: dict) -> str:
        """执行计划控制工具（complete_step / complete_plan）"""
        session = get_active_session()
        if not session:
            return "❌ 没有活跃的工作计划，请先调用 start_plan。"

        if func_name == "complete_step":
            session.complete_current(args.get("summary", ""))
            if session.is_complete():
                return session.progress_text() + "\n\n✅ 全部步骤已完成，请调用 complete_plan 结束。"
            return session.progress_text()

        if func_name == "complete_plan":
            done = sum(1 for s in session.steps if s.status == "completed")
            total = len(session.steps)
            text = session.progress_text()
            summary = args.get("summary", "")
            return f"🏁 工作计划执行完毕（{done}/{total}）\n\n{text}\n\n**执行摘要**:\n{summary}"

        return "❌ 未知计划工具"

    def chat(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})
        return self._chat_sync_loop()

    def chat_stream(self, user_input: str):
        return _chat_stream_impl(self, user_input)
