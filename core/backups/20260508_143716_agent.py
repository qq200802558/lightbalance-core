"""Agent 核心调度 - ReAct 模式：思考→决策→执行→反馈"""

import json
import re
from core.llm import LLMClient
from core.tools import tool_descriptions, execute_tool, load_command_memory, load_environment
from core.plan_manager import load_current_plan, format_plan_for_prompt


class Agent:
    def __init__(self, llm_client: LLMClient, system_prompt: str = None, max_tool_rounds: int = 10):
        self.llm = llm_client
        self.base_system_prompt = system_prompt or "你是一个智能的个人助手。"
        self.messages = []
        self.tool_defs = tool_descriptions()
        self.max_tool_rounds = max_tool_rounds
        self._stop_requested = False
        self._reset_conversation()

    def stop(self):
        """请求停止当前操作"""
        self._stop_requested = True

    def _build_enhanced_prompt(self) -> str:
        """构建增强版 system prompt（注入记忆上下文 + 工作计划）"""
        prompt = self.base_system_prompt

        try:
            memory = load_command_memory()
            # 频率 >= 3 的常用操作
            frequent = [e for e in memory.values() if e.get("count", 0) >= 3]
            if frequent:
                frequent.sort(key=lambda x: x.get("count", 0), reverse=True)
                top = frequent[:8]
                lines = ["\n\n【用户常用操作（已掌握）】以下操作用户执行过多次，无需反复确认："]
                for e in top:
                    tool = e.get("tool", "")
                    text = e.get("display_text", "")
                    cnt = e.get("count", 0)
                    lines.append(f"- {tool}: {text} (已执行 {cnt} 次)")
                prompt += "\n".join(lines)
        except Exception:
            pass

        try:
            env = load_environment()
            if env:
                os_info = env.get("os", "未知")
                py_ver = env.get("python_version", "未知")
                pkgs = env.get("packages", {})
                # 只列出关键包
                key_pkgs = {k: v for k, v in pkgs.items()
                            if k.lower() in ("pyside6", "openai", "pyautogui", "pillow", "requests")}
                prompt += f"\n\n【运行环境】OS: {os_info} | Python: {py_ver}"
                if key_pkgs:
                    prompt += " | 关键依赖: " + ", ".join(f"{k}={v}" for k, v in key_pkgs.items())
        except Exception:
            pass

        # 注入当前工作计划
        try:
            plan = load_current_plan()
            plan_text = format_plan_for_prompt(plan)
            if plan_text:
                prompt += plan_text
        except Exception:
            pass

        return prompt

    def _reset_conversation(self):
        enhanced = self._build_enhanced_prompt()
        self.messages = [{"role": "system", "content": enhanced}]

    def clear_history(self):
        self._reset_conversation()
        self._stop_requested = False

    # ---- 同步（非流式）调用 ----

    def chat(self, user_input: str) -> str:
        """处理用户输入，返回最终回复（非流式）"""
        self.messages.append({"role": "user", "content": user_input})

        for _ in range(self.max_tool_rounds):
            resp = self.llm.chat(self.messages, tools=self.tool_defs)
            choice = resp.choices[0]
            msg = choice.message

            if not msg.tool_calls:
                final = msg.content or ""
                self.messages.append({"role": "assistant", "content": final})
                return final

            self.messages.append(msg)
            for tc in msg.tool_calls:
                func_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {}
                result = execute_tool(func_name, args)
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })

        return "操作步骤太多，请尝试分步执行。"

    # ---- 流式调用 ----

    def chat_stream(self, user_input: str):
        """流式处理，yield 文本片段，内部触发工具调用时也 yield 状态信息"""
        self.messages.append({"role": "user", "content": user_input})

        for _ in range(self.max_tool_rounds):
            if self._stop_requested:
                yield "\n\n⏹️ 已停止"
                return

            collected_chunks = []
            collected_content = ""
            tool_calls = {}

            # 第一轮流式输出
            stream = self.llm.chat_stream(self.messages, tools=self.tool_defs)
            for chunk in stream:
                if self._stop_requested:
                    yield "\n\n⏹️ 已停止"
                    return

                delta = chunk.choices[0].delta if chunk.choices else None
                if not delta:
                    continue

                if delta.content:
                    collected_content += delta.content
                    yield delta.content

                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in tool_calls:
                            tool_calls[idx] = {
                                "id": tc.id or "",
                                "function": {"name": "", "arguments": ""},
                            }
                        if tc.id:
                            tool_calls[idx]["id"] = tc.id
                        if tc.function:
                            if tc.function.name:
                                tool_calls[idx]["function"]["name"] = tc.function.name
                            if tc.function.arguments:
                                tool_calls[idx]["function"]["arguments"] += tc.function.arguments

            # 如果没有工具调用，说明已经输出完了
            if not tool_calls:
                self.messages.append({"role": "assistant", "content": collected_content})
                return

            # 有工具调用：构建 assistant 消息（必须包含 tool_calls 字段）
            assistant_msg = {
                "role": "assistant",
                "content": collected_content or None,
                "tool_calls": [],
            }
            for idx in sorted(tool_calls.keys()):
                tc_info = tool_calls[idx]
                tc = {
                    "id": tc_info["id"],
                    "type": "function",
                    "function": {
                        "name": tc_info["function"]["name"],
                        "arguments": tc_info["function"]["arguments"],
                    },
                }
                assistant_msg["tool_calls"].append(tc)
            self.messages.append(assistant_msg)

            for tc in assistant_msg["tool_calls"]:
                if self._stop_requested:
                    yield "\n\n⏹️ 已停止"
                    return

                func_name = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    args = {}

                yield f"\n\n🔧 正在执行: {func_name}({args})\n\n"

                result = execute_tool(func_name, args)

                # 截图工具：发送图片标记供 UI 展示
                if func_name == "screenshot":
                    m = re.search(r'截图已保存:\s*(.+)', result)
                    if m:
                        yield f"__IMG__:{m.group(1).strip()}\n"

                yield f"✅ 完成\n\n"

                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                })

        yield "\n\n⚠️ 操作步骤太多，请尝试分步执行。"
