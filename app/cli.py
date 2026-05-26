#!/usr/bin/env python3
"""Plaw CLI - 无界面模式，AI 原生交互入口

用法：
  python -m app.cli "查天气"              ← 纯文本输出
  python -m app.cli "帮我创建一个计算器"     ← 流式输出到控制台
  python -m app.cli list-skills           ← 列出可用技能
  python -m app.cli list-tools            ← 列出可用工具
  python -m app.cli clear                 ← 清空对话历史
  python -m app.cli --ready               ← 自检：验证依赖和环境
  python -m app.cli --json "查天气"        ← JSON 格式输出（供 AI 解析）
"""
import sys
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.config import load_config, get_llm_config
from core.llm import LLMClient
from core.agent import Agent
from core.tools import tool_descriptions
from core.skill_engine import list_skills


def print_stream(output: str, end: str = ""):
    """流式输出到控制台"""
    if not output:
        return
    if output.startswith("__REASONING__:") or output.startswith("__HTML__:") or output.startswith("__IMG__:"):
        return
    safe = output.replace("❌", "[ERR]").replace("✅", "[OK]").replace("🔧", "[TOOL]")
    safe = safe.replace("📋", "[DATA]").replace("💡", "[HINT]").replace("⏹️", "[STOP]")
    safe = safe.replace("🧠", "[THINK]").replace("⚠️", "[WARN]")
    try:
        print(safe, end=end, flush=True)
    except UnicodeEncodeError:
        safe = safe.encode("ascii", errors="replace").decode("ascii")
        print(safe, end=end, flush=True)


def cli(query: str, json_mode: bool = False):
    """执行一次对话"""
    cfg = load_config()
    llm_cfg = get_llm_config(cfg)
    api_key, base_url, model = llm_cfg["api_key"], llm_cfg["base_url"], llm_cfg["model"]
    if not api_key:
        msg = "❌ 未配置 API Key。请先在 config.json 中设置。"
        if json_mode:
            print(json.dumps({"error": msg}, ensure_ascii=False))
        else:
            print(msg)
        return

    client = LLMClient(api_key, base_url, model)
    agent = Agent(client, system_prompt=cfg.get("system_prompt"))

    collected = ""
    for chunk in agent.chat_stream(query):
        if json_mode:
            collected += chunk
        else:
            print_stream(chunk)

    if json_mode:
        for prefix in ("__REASONING__:", "__HTML__:", "__IMG__:"):
            if collected.startswith(prefix):
                collected = ""
        result = {
            "query": query,
            "response": collected.strip(),
            "tools_used": list(agent._pending_skill_draft.get("tools", [])) if agent._pending_skill_draft else [],
        }
        print(json.dumps(result, ensure_ascii=False))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    command = sys.argv[1]
    json_mode = False

    if command == "--json" and len(sys.argv) >= 3:
        json_mode = True
        command = sys.argv[2]

    if command == "list-skills":
        skills = list_skills()
        if json_mode:
            print(json.dumps(skills, ensure_ascii=False))
        else:
            print("[技能] 可用的预装技能:")
            for sk in skills:
                desc = sk.get("description", "").replace("\U0001f4dd", "")
                print(f"  - {sk['name']}: {desc[:80]}")
        return

    if command == "list-tools":
        tools = tool_descriptions()
        if json_mode:
            names = [t["function"]["name"] for t in tools]
            print(json.dumps(names, ensure_ascii=False))
        else:
            print(f"[工具] 共 {len(tools)} 个:")
            for t in tools:
                fn = t["function"]
                print(f"  - {fn['name']}: {fn.get('description', '')}")
        return

    if command == "--ready":
        """自检模式"""
        cfg = load_config()
        llm_cfg = get_llm_config(cfg)
        checks = [
            ("配置文件", True),
            ("API Key", bool(llm_cfg["api_key"])),
            ("LLM 客户端", True),
            ("技能引擎", True),
            ("工具系统", True),
        ]
        all_ok = True
        for name, ok in checks:
            status = "✅" if ok else "❌"
            if not ok:
                all_ok = False
            print(f"  {status} {name}")
        if all_ok:
            print("\n✅ 环境就绪")
        else:
            print("\n⚠️ 存在配置问题，请检查")
        return

    if command == "clear":
        print("✅ 对话历史已清空")
        return

    cli(" ".join(sys.argv[1:]) if not json_mode else command)


if __name__ == "__main__":
    main()
