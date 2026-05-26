"""Plaw - 通用工具函数（从主窗口提取的共享逻辑）"""

import os
import re
from datetime import datetime


TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css", ".scss",
    ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".md", ".txt", ".log", ".csv", ".tsv", ".env",
    ".gitignore", ".dockerfile", ".editorconfig", ".prettierrc",
    ".sh", ".bat", ".ps1", ".cmd", ".bash",
    ".sql", ".java", ".cpp", ".h", ".c", ".hpp", ".cc", ".cxx",
    ".go", ".rs", ".rb", ".php", ".vue", ".svelte", ".astro",
    ".lua", ".pl", ".pm", ".r", ".m", ".swift", ".kt", ".kts",
    ".gradle", ".properties", ".cfg", ".jsonc",
    ".svg",
}


def is_text_file(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    _, ext = os.path.splitext(path)
    if ext.lower() in TEXT_EXTENSIONS:
        return True
    try:
        with open(path, "rb") as f:
            head = f.read(8192)
        return b"\x00" not in head
    except Exception:
        return False


def clean_streaming_text(raw: str, max_len: int = 5000) -> str:
    cleaned = re.sub(r'\n*🔧 正在执行: \w+\(.*?\)\n*', '\n', raw)
    cleaned = re.sub(r'\n*✅ .+?执行完成\n*', '\n', cleaned)
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "\n\n… (内容过长已截断)"
    return cleaned.strip()


def safe_last_assistant_content(agent) -> str:
    if not agent:
        return ""
    for msg in reversed(agent.messages):
        if msg.get("role") == "assistant":
            content = msg.get("content", "")
            if content and content.strip():
                return content.strip()[:3000]
    return ""


def conversation_to_markdown(conversation_log: list) -> str:
    lines = []
    lines.append("# 对话记录")
    lines.append("")
    lines.append(f"**创建时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"**消息数量**: {len(conversation_log)}")
    lines.append("")
    lines.append("---")
    lines.append("")

    for idx, entry in enumerate(conversation_log, 1):
        role = entry.get("role", "user")
        sender = entry.get("sender", role)
        content = entry.get("content", "")
        timestamp = entry.get("timestamp", "")

        if role == "assistant":
            lines.append(f"## {idx}. 🤖 {sender}")
        elif role == "user":
            lines.append(f"## {idx}. 👤 {sender}")
        elif role == "system":
            lines.append(f"## {idx}. 📢 系统")
        else:
            lines.append(f"## {idx}. {sender}")

        if timestamp:
            lines.append(f"**时间**: {timestamp}")

        lines.append("")
        lines.append(content)
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)
