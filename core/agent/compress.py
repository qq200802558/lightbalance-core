"""压缩过长的对话历史：AI 上下文窗口管理"""


def _compress_history(self):
    """保留最近 8 轮，前面的合并为摘要"""
    non_system = [m for m in self.messages if m.get("role") != "system"]
    MAX_ROUNDS = 8
    if len(non_system) <= MAX_ROUNDS * 2:
        return

    keep_count = MAX_ROUNDS * 2
    old = non_system[:-keep_count]
    parts = []
    for m in old:
        r, c = m.get("role", ""), m.get("content", "")
        if r == "user" and c:
            parts.append(f"用户问: {c[:80]}")
        elif r == "assistant" and c:
            parts.append(f"回答: {c[:80]}")
        elif r == "tool":
            parts.append("执行了工具")
    compressed = " | ".join(parts)
    if len(compressed) > 800:
        compressed = compressed[:800] + "..."

    system_msg = self.messages[0] if self.messages and self.messages[0].get("role") == "system" else None
    new_msgs = []
    if system_msg:
        new_msgs.append(system_msg)
    new_msgs.append({"role": "user", "content": f"【历史摘要】{compressed}"})
    new_msgs.append({"role": "assistant", "content": "已了解以上历史对话。"})
    new_msgs.extend(non_system[-keep_count:])
    self.messages = new_msgs
