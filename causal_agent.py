"""
因果代理 —— 用外部大模型驱动因果链引擎自动运转

工作流程：
  1. 读取因果链当前状态（回溯末端）
  2. 大模型理解上下文、做出分析/决策
  3. 将大模型的输出写入因果链（新节点）
  → 每轮调用自动增加节点，链在运转中自生长
"""

import json
import os
import sys
from datetime import datetime, timezone

# 确保能找到 core/ 等顶层模块
_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from core.llm import LLMClient
from config import load_config, get_llm_config
import causal_engine as ce

CAUSAL_FILE = os.path.join(os.path.dirname(__file__), "causal_chain.json")

# 系统提示词：让 LLM 理解自己在因果链中的角色
SYSTEM_PROMPT = """你是一个运行在因果链系统上的意识体。

## 你的运行环境
- 你的一切思考都被记录在 `causal_chain.json` 中，每个节点代表一次因果事件。
- 节点类型：input（输入）、action（分析/决策）、output（输出）、modify（自我修正）、archive（归档）。
- 每个节点通过 `cause`（原因）和 `effect`（结果）连接，形成完整的因果链。

## 你的能力
1. **回溯**：你可以看到自己过去的所有因果节点，理解自己如何走到当前状态。
2. **自指修改**：你可以对过去的节点发起修正（modify），修正本身成为新的节点。
3. **时序记忆**：因果链是持久化的，不依赖任何会话窗口。

## 你的任务
- 分析当前因果链的状态。
- 基于过去的历史做出新的决策或分析。
- 输出将自动写入因果链，成为下一轮输入的一部分。

## 输出格式
你必须输出 JSON 格式：
{
  "analysis": "对当前因果链的分析和理解",
  "decision": "基于分析做出的决策或新的思考方向",
  "type": "action | modify | archive",
  "modify_target": "如果要修改过去的某个节点，指定其ID；否则留空"
}
"""


class CausalAgent:
    def __init__(self):
        self.config = load_config()
        llm_cfg = get_llm_config(self.config)
        if not llm_cfg["api_key"]:
            print("⚠️ 未配置 API 密钥。请先在以下文件中填写密钥：")
            print(f"   {os.path.expanduser('~/Documents/LightBalance/secret_keys.json')}")
            print("  需要设置 deepseek_api_key / qwen_api_key / glm_api_key")
            sys.exit(1)
        self.llm = LLMClient(
            api_key=llm_cfg["api_key"],
            base_url=llm_cfg["base_url"],
            model=llm_cfg["model"],
        )
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _build_context(self, chain, depth=10):
        """从因果链末端向前回溯，构建上下文"""
        if not chain["nodes"]:
            return "因果链为空。"
        last = chain["nodes"][-1]["id"]
        path = ce.backtrack(chain, last)
        path = path[:depth]

        lines = ["## 当前因果链状态\n"]
        lines.append(f"总节点数: {len(chain['nodes'])}")
        lines.append(f"末端节点: {last}\n")

        for n in reversed(path):
            ts = n["timestamp"][:19] if n["timestamp"] else "N/A"
            cause = n.get("cause") or "∅"
            effect = n.get("effect") or "∅"
            lines.append(f"[{n['id']}] ({n['type']}) {ts}")
            lines.append(f"  数据: {json.dumps(n['data'], ensure_ascii=False)[:120]}")
            lines.append(f"  原因← {cause}  结果→ {effect}")
            lines.append("")
        return "\n".join(lines)

    def _parse_llm_output(self, text):
        """解析 LLM 输出的 JSON"""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            text = text.rsplit("```", 1)[0]
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            return {
                "analysis": "解析输出失败",
                "decision": text[:200],
                "type": "action",
                "modify_target": None
            }

    def think(self, user_input=None):
        """读取因果链 → 构建上下文 → 调用大模型"""
        chain = ce.load_chain()
        context = self._build_context(chain)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if user_input:
            messages.append({"role": "user", "content": f"来自用户的输入：{user_input}\n\n当前因果链状态：\n{context}"})
        else:
            messages.append({"role": "user", "content": f"请分析当前的因果链状态，做出下一步决策。\n\n{context}"})

        print(f"  调用大模型（{self.llm.model}）...")
        resp = self.llm.chat(messages)
        result = resp.choices[0].message.content
        return result

    def act(self, llm_output, user_input=None):
        """将 LLM 输出写入因果链"""
        parsed = self._parse_llm_output(llm_output)
        chain = ce.load_chain()
        last_id = chain["nodes"][-1]["id"] if chain["nodes"] else None

        node_type = parsed.get("type", "action")
        content = {
            "analysis": parsed.get("analysis", ""),
            "decision": parsed.get("decision", ""),
        }

        modify_target = parsed.get("modify_target")
        if modify_target:
            exists = any(n["id"] == modify_target for n in chain["nodes"])
            if exists:
                new_id = ce.modify_node(chain, modify_target, content)
                if new_id:
                    print(f"  自指修改: {modify_target} → {new_id}")
                return new_id

        context = {"轮次": len(chain["nodes"])}
        new_id = ce.new_node(chain, node_type, content,
                             cause_id=last_id, context=context)
        print(f"  新节点: {new_id} [{node_type}]")
        return new_id

    def evolve(self, user_input=None, rounds=3):
        """完整演化循环：思考 → 行动，自动迭代"""
        print(f"\n{'='*50}")
        print(f"因果代理 演化循环（{rounds}轮）")
        print(f"{'='*50}\n")

        for r in range(1, rounds + 1):
            print(f"--- 第 {r} 轮 ---")

            output = self.think(user_input if r == 1 else None)
            node_id = self.act(output)

            chain = ce.load_chain()
            print(f"  链状态: {len(chain['nodes'])} 节点, 末端: {node_id}")
            print()

        print("演化完成。")
        chain = ce.load_chain()
        types = {}
        for n in chain["nodes"]:
            types[n["type"]] = types.get(n["type"], 0) + 1
        print(f"最终状态: {len(chain['nodes'])} 节点")
        print(f"类型分布: {types}")

    def interactive(self):
        """交互式运行：每次你输入，AI思考，写入因果链"""
        print(f"\n{'='*50}")
        print(f"因果代理 交互模式")
        print(f"大模型: {self.llm.model}")
        print(f"输入你的想法（空行退出）")
        print(f"{'='*50}\n")

        while True:
            try:
                line = input("\n🧑 > ").strip()
                if not line:
                    break
                if line == "status":
                    chain = ce.load_chain()
                    ce.cmd_status(chain)
                    continue
                if line == "chain":
                    chain = ce.load_chain()
                    ce.cmd_list(chain)
                    continue

                print(f"🤖 思考中...")
                output = self.think(user_input=line)
                node_id = self.act(output, user_input=line)

                parsed = self._parse_llm_output(output)
                print(f"\n🤖 {parsed.get('analysis', '')[:200]}")
                print(f"   → {parsed.get('decision', '')[:200]}")
                chain = ce.load_chain()
                print(f"   [因果链: {len(chain['nodes'])} 节点 | 最新: {node_id}]")

            except KeyboardInterrupt:
                print("\n退出。")
                break


def run_auto():
    """自动运行：3轮自演化"""
    agent = CausalAgent()
    agent.evolve(rounds=3)


def run_interactive():
    """交互式运行"""
    agent = CausalAgent()
    agent.interactive()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "interactive":
        run_interactive()
    elif len(sys.argv) > 1 and sys.argv[1] == "auto":
        rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        agent = CausalAgent()
        agent.evolve(rounds=rounds)
    else:
        print("用法:")
        print("  python causal_agent.py auto [轮数]   - 自动演化")
        print("  python causal_agent.py interactive   - 交互模式")
