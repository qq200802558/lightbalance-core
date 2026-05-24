"""本地小模型 — 尝试先由本地处理，处理不了则转远程"""

import json
import requests

OLLAMA_URL = "http://127.0.0.1:11434/v1/chat/completions"
LOCAL_MODEL = "gemma3:4b"

# 本地模型的系统提示：明确告诉它能做什么、什么时候该升级
LOCAL_SYSTEM_PROMPT = (
    "你是一个轻量级本地 AI 助手，负责处理简单、明确的用户请求。"
    "你可以直接回答问候、简单操作指令、日常问答。"
    "但如果请求涉及以下任何一项，必须在回复末尾单独一行写上 「ESCALATE」：\n"
    "1. 需要编程、写代码、修改代码\n"
    "2. 需要多步骤操作或计划\n"
    "3. 需要文件读写或数据分析\n"
    "4. 用户问题很复杂，需要深度思考\n"
    "5. 你不确定该怎么做\n"
    "对于你能处理的事情，直接给出简短、准确的回答即可。"
)


def try_local(messages: list, tools: list = None) -> str | None:
    """尝试用本地模型处理，返回 (response_text, should_escalate)"""
    # 构造给本地模型的请求
    local_msgs = [{"role": "system", "content": LOCAL_SYSTEM_PROMPT}]

    # 取最近的上下文（避免传太多给本地模型）
    recent = [m for m in messages if m.get("role") != "system"]
    local_msgs.extend(recent[-6:])  # 最多传最近 3 轮

    payload = {
        "model": LOCAL_MODEL,
        "messages": local_msgs,
        "stream": False,
        "max_tokens": 512,
    }

    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()

        # 检查是否需要升级
        if "ESCALATE" in content:
            return None  # 需要远程 LLM 处理

        # 去掉 ESCALATE 标记（如果模型误输出）
        content = content.replace("ESCALATE", "").strip()
        return content if content else None

    except requests.exceptions.ConnectionError:
        return None  # Ollama 没启动 → 走远程
    except Exception as e:
        return None  # 其他错误 → 走远程
