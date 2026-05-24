"""同步（非流式）LLM 调用 + 工具执行循环"""

import json
import time
from core.tools import execute_tool
from core.skill_engine import record_pattern


def _chat_sync_loop(self):
    for _ in range(self.max_tool_rounds):
        if self._on_llm_request:
            self._on_llm_request(list(self.messages), [t['function']['name'] for t in (self.tool_defs or [])])
        _req_start = time.time()
        try:
            resp = self.llm.chat(self.messages, tools=self.tool_defs)
        except Exception as e:
            if self._on_llm_error:
                self._on_llm_error(str(e))
            return f"❌ LLM 调用出错: {e}"
        _req_dur = (time.time() - _req_start) * 1000

        choice = resp.choices[0]
        msg = choice.message
        content = msg.content or ""
        reasoning = getattr(msg, "reasoning_content", None) or ""

        if self._on_llm_response:
            self._on_llm_response(content[:100] or reasoning[:100] or "(空)", _req_dur)

        if not msg.tool_calls:
            saved = {"role": "assistant", "content": content or reasoning[:200]}
            if reasoning:
                saved["reasoning_content"] = reasoning
            self.messages.append(saved)
            return content or reasoning[:200] or ""

        msg_dict = {"role": "assistant", "content": getattr(msg, "content", None) or ""}
        if hasattr(msg, "reasoning_content") and msg.reasoning_content:
            msg_dict["reasoning_content"] = msg.reasoning_content
        if msg.tool_calls:
            msg_dict["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
        self.messages.append(msg_dict)
        for tc in msg.tool_calls:
            func_name = tc.function.name
            try:
                args = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                args = {}
            result = execute_tool(func_name, args)
            if self._on_tool_debug:
                self._on_tool_debug(func_name, args, result)
            self.messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            try:
                record_pattern(str(self.messages[-3].get("content", ""))[:100], [func_name])
            except Exception:
                pass

    return "操作步骤太多，请尝试分步执行。"
