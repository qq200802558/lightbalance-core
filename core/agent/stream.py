"""流式 LLM 调用 + 工具执行 + 技能固化提示"""

import json
import time
from core.tools import execute_tool
from core.skill_engine import record_pattern
from core.long_task import set_active_session, get_active_session


def chat_stream(agent, user_input: str):
    """流式处理：纯壳层，LLM 决定一切"""
    # 技能固化确认
    if agent._pending_skill_draft:
        if agent._detect_save_intent(user_input):
            draft = agent._save_current_as_skill()
            if draft and "error" not in draft:
                name = draft.get("name", "未知")
                desc = draft.get("description", "")
                agent.messages.append({"role": "user", "content": user_input})
                reply = f"✅ 已保存为技能「{name}」：{desc}\n下次遇到相同需求，我会直接使用该技能。"
                agent.messages.append({"role": "assistant", "content": reply})
                agent._pending_skill_draft = None
                yield reply
                return
        agent._pending_skill_draft = None

    # 模板预检（不短路返回，交给 LLM 决定是否使用）
    hit = agent._check_template(user_input)
    if hit:
        response, is_brief = hit
        # 将模板提示注入到用户消息后面，LLM 看到后自行决定
        hint = f"\n\n[模板匹配] 有模板匹配了你的输入，建议回复：「{response}」。请根据实际情况决定是否采用。"
        agent.messages.append({"role": "user", "content": user_input + hint})
        # 如果 is_brief，注入更简洁的提示
    else:
        agent.messages.append({"role": "user", "content": user_input})
    user_forbids = agent._user_forbids_tools(user_input)
    agent._compress_history()
    session_tools = []

    # ── 先试本地模型（Ollama），能处理就直接返回 ──
    if not user_forbids:
        yield "__MODEL__:local\n"
        try:
            from core.local_llm import try_local
            local_reply = try_local(agent.messages, agent.tool_defs)
            if local_reply:
                agent.messages.append({"role": "assistant", "content": local_reply})
                yield local_reply
                return
        except Exception:
            pass  # 本地模型出错 → 正常走远程
    yield "__MODEL__:remote\n"

    for _ in range(agent.max_tool_rounds):
        if agent._stop_requested:
            yield "\n\n⏹️ 已停止"
            return

        collected_content = ""
        collected_reasoning = ""
        tool_calls = {}
        tools_param = None if user_forbids else agent.tool_defs

        # 每轮注入最新状态快照（轻量，约100字符）
        try:
            from core.state_bus.server import get_state_summary
            summary = get_state_summary()
            if summary and not user_forbids:
                # 找或建一个 system 角色状态消息
                state_msg = None
                for m in agent.messages:
                    if m.get("role") == "system" and m.get("content", "").startswith("[当前状态]"):
                        state_msg = m
                        break
                snapshot = f"[当前状态]\n{summary}"
                if state_msg:
                    state_msg["content"] = snapshot
                else:
                    # 插入到 system prompt 后面
                    agent.messages.insert(1, {"role": "system", "content": snapshot})
        except Exception:
            pass

        if agent._on_llm_request:
            agent._on_llm_request(list(agent.messages), [t['function']['name'] for t in (tools_param or [])])
        _req_start = time.time()

        try:
            stream = agent.llm.chat_stream(agent.messages, tools=tools_param)
            for chunk in stream:
                if agent._stop_requested:
                    yield "\n\n⏹️ 已停止"
                    return
                delta = chunk.choices[0].delta if chunk.choices else None
                if not delta:
                    continue
                reasoning = getattr(delta, "reasoning_content", None)
                if reasoning:
                    collected_reasoning += reasoning
                if delta.content:
                    collected_content += delta.content
                    yield delta.content
                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in tool_calls:
                            tool_calls[idx] = {"id": tc.id or "", "function": {"name": "", "arguments": ""}}
                        if tc.id:
                            tool_calls[idx]["id"] = tc.id
                        if tc.function:
                            if tc.function.name:
                                tool_calls[idx]["function"]["name"] = tc.function.name
                            if tc.function.arguments:
                                tool_calls[idx]["function"]["arguments"] += tc.function.arguments
        except Exception as e:
            if agent._on_llm_error:
                agent._on_llm_error(str(e))
            yield f"\n\n❌ LLM 流式调用出错: {e}"
            return

        _req_dur = (time.time() - _req_start) * 1000
        if agent._on_llm_response:
            summary = (collected_content or collected_reasoning)[:100] if (collected_content or collected_reasoning) else "(空)"
            agent._on_llm_response(summary, _req_dur)

        if not tool_calls:
            if collected_reasoning:
                yield f"__REASONING__:{collected_reasoning}"
            saved = collected_content or collected_reasoning[:200] + "..." or ""
            saved_msg = {"role": "assistant", "content": saved}
            if collected_reasoning:
                saved_msg["reasoning_content"] = collected_reasoning
            agent.messages.append(saved_msg)
            return

        # 有工具调用
        if collected_reasoning:
            yield f"__REASONING__:{collected_reasoning}"

        assistant_msg = {
            "role": "assistant", "content": collected_content or None,
            "reasoning_content": collected_reasoning or None, "tool_calls": [],
        }
        for idx in sorted(tool_calls.keys()):
            tc_info = tool_calls[idx]
            assistant_msg["tool_calls"].append({
                "id": tc_info["id"], "type": "function",
                "function": {"name": tc_info["function"]["name"], "arguments": tc_info["function"]["arguments"]},
            })
        agent.messages.append(assistant_msg)

        for tc in assistant_msg["tool_calls"]:
            if agent._stop_requested:
                yield "\n\n⏹️ 已停止"
                return
            func_name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                args = {}

            # ── start_plan → 进入计划循环 ──
            if func_name == "start_plan":
                result = execute_tool(func_name, args)
                agent.messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result})
                yield f"\n\n📋 {result}\n\n"
                yield "⏳ 开始执行工作计划..."
                plan_result = agent._run_plan_loop()
                yield f"\n\n{plan_result}"
                return

            # ── 普通工具执行 ──
            yield f"\n\n🔧 正在执行: {func_name}({args})\n\n"
            result = execute_tool(func_name, args)
            if agent._on_tool_debug:
                agent._on_tool_debug(func_name, args, result)
            if result.strip():
                yield f"\n📋 **{func_name} 执行结果**:\n```\n{result.strip()[:5000]}\n```\n"
            yield f"\n✅ {func_name} 执行完成\n"
            agent.messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result})
            session_tools.append(func_name)
            try:
                record_pattern(str(agent.messages[-4].get("content", ""))[:100] if len(agent.messages) >= 4 else "", [func_name])
            except Exception:
                pass

        # LLM 仅调工具未输出文字 → 继续让 LLM 根据工具结果生成回答
        if not collected_content.strip():
            continue
