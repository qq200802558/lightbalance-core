#!/usr/bin/env python3
"""Plaw CLI - 无界面模式，AI 原生交互入口

用法：
  python plaw.py "查天气"              ← 纯文本输出
  python plaw.py "帮我创建一个计算器"     ← 流式输出到控制台
  python plaw.py list-skills           ← 列出可用技能
  python plaw.py list-tools            ← 列出可用工具
  python plaw.py clear                 ← 清空对话历史
  python plaw.py --ready               ← 自检：验证依赖和环境
  python plaw.py --json "查天气"        ← JSON 格式输出（供 AI 解析）
"""
import sys
import os
import json

# 项目根目录
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from config import load_config, get_llm_config
from core.llm import LLMClient
from core.agent import Agent
from core.tools import tool_descriptions
from core.skill_engine import list_skills


def print_stream(output: str, end: str = ""):
    """流式输出到控制台（过滤 GUI 标记，处理 GBK 编码）"""
    if not output:
        return
    if output.startswith("__REASONING__:") or output.startswith("__HTML__:") or output.startswith("__IMG__:"):
        return
    # 移除可能造成 GBK 编码失败的字符
    safe = output.replace("❌", "[ERR]").replace("✅", "[OK]").replace("🔧", "[TOOL]")
    safe = safe.replace("📋", "[DATA]").replace("💡", "[HINT]").replace("⏹️", "[STOP]")
    safe = safe.replace("🧠", "[THINK]").replace("⚠️", "[WARN]")
    try:
        print(safe, end=end, flush=True)
    except UnicodeEncodeError:
        # 最坏情况回退：只保留 ASCII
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
        # 清理特殊标记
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

    # 处理 --json 参数
    if command == "--json" and len(sys.argv) >= 3:
        json_mode = True
        command = sys.argv[2]

    # 特殊命令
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
        """自检模式：不调 API，只检查环境和配置"""
        import subprocess
        results = []
        ok = True
        # 检查配置文件
        cfg = load_config()
        llm_cfg = get_llm_config(cfg)
        if llm_cfg["api_key"]:
            results.append(("[OK] API Key 已配置"))
        else:
            results.append("[WARN] API Key 未配置")
            ok = False
        # 检查核心模块导入
        try:
            from core.llm import LLMClient
            from core.agent import Agent
            from core.tools import tool_descriptions
            tools = tool_descriptions()
            results.append(f"[OK] 核心模块加载正常 ({len(tools)} 个工具)")
        except Exception as e:
            results.append(f"[ERR] 核心模块加载失败: {e}")
            ok = False
        # 检查技能引擎
        try:
            from core.skill_engine import list_skills
            skills = list_skills()
            results.append(f"[OK] 技能引擎正常 ({len(skills)} 个技能)")
        except Exception as e:
            results.append(f"[ERR] 技能引擎异常: {e}")
            ok = False
        # 检查计划系统
        try:
            from core.long_task import PlanSession
            s = PlanSession("test", ["step1"])
            results.append("[OK] 计划系统正常")
        except Exception as e:
            results.append(f"[ERR] 计划系统异常: {e}")
            ok = False
        # 输出
        title = "[OK] Plaw 就绪" if ok else "[WARN] Plaw 部分异常"
        out = f"{title}\n" + "\n".join(results)
        if json_mode:
            print(json.dumps({"status": "ok" if ok else "warn", "checks": results}, ensure_ascii=False))
        else:
            print(out)
        return

    if command == "clear":
        cfg = load_config()
        llm_cfg = get_llm_config(cfg)
        api_key, base_url, model = llm_cfg["api_key"], llm_cfg["base_url"], llm_cfg["model"]
        if api_key:
            client = LLMClient(api_key, base_url, model)
            agent = Agent(client)
            agent.clear_history()
        if json_mode:
            print(json.dumps({"status": "ok"}, ensure_ascii=False))
        else:
            print("[OK] 对话历史已清空")
        return

    # 执行对话
    cli(command, json_mode)


if __name__ == "__main__":
    main()
