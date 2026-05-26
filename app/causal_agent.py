"""
因果代理 —— 用外部大模型驱动因果链引擎自动运转
"""

import json
import os
import sys
from datetime import datetime, timezone

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from app.config import load_config, get_llm_config
from core.llm import LLMClient
import causal_engine as ce

CAUSAL_FILE = os.path.join(_project_root, "causal_chain.json")
DATA_DIR = os.path.join(_project_root, "data")
os.makedirs(DATA_DIR, exist_ok=True)
CAUSAL_FILE = os.path.join(DATA_DIR, "causal_chain.json")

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
            sys.exit(1)
        self.llm = LLMClient(
            api_key=llm_cfg["api_key"],
            base_url=llm_cfg["base_url"],
            model=llm_cfg["model"],
        )
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _build_context(self, chain, depth=10):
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
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            text = text.rsplit("```", 1)[0]
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"analysis": text, "decision": "", "type": "action", "modify_target": ""}

    def step(self):
        chain = ce.load_chain()
        context = self._build_context(chain)
        self.history.append({"role": "user", "content": context})
        response = self.llm.chat(self.history)
        reply = response.choices[0].message.content
        self.history.append({"role": "assistant", "content": reply})
        parsed = self._parse_llm_output(reply)
        node_type = parsed.get("type", "action")
        data = {
            "analysis": parsed.get("analysis", ""),
            "decision": parsed.get("decision", ""),
        }
        cause = parsed.get("modify_target") or (chain["nodes"][-1]["id"] if chain["nodes"] else None)
        new_id = ce.new_node(chain, node_type, data, cause_id=cause)
        print(f"\n[{new_id}] ({node_type}) {data['analysis'][:100]}")
        return new_id

    def run_loop(self, steps=10):
        print(f"因果链代理启动，将执行 {steps} 步自主循环\n")
        for i in range(steps):
            print(f"\n--- 步骤 {i+1}/{steps} ---")
            try:
                self.step()
            except KeyboardInterrupt:
                print("\n用户中断")
                break
            except Exception as e:
                print(f"错误: {e}")
                break


def main():
    import sys as _sys
    agent = CausalAgent()
    steps = int(_sys.argv[1]) if len(_sys.argv) > 1 else 10
    agent.run_loop(steps)


if __name__ == "__main__":
    main()
