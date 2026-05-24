import json
import sys
import os
from datetime import datetime, timezone

CAUSAL_FILE = os.path.join(os.path.dirname(__file__), "causal_chain.json")


def load_chain():
    with open(CAUSAL_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_chain(chain):
    with open(CAUSAL_FILE, "w", encoding="utf-8") as f:
        json.dump(chain, f, indent=2, ensure_ascii=False)


def new_node(chain, node_type, content, cause_id=None, context=None):
    new_id = f"node_{chain['meta']['last_id'] + 1:03d}"
    chain["meta"]["last_id"] += 1
    node = {
        "id": new_id,
        "type": node_type,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "data": content,
        "cause": cause_id,
        "effect": None,
        "context": context or {}
    }
    chain["nodes"].append(node)
    if cause_id:
        for n in chain["nodes"]:
            if n["id"] == cause_id:
                n["effect"] = new_id
                break
    save_chain(chain)
    return new_id


def backtrack(chain, node_id):
    path = []
    current = node_id
    nodes_map = {n["id"]: n for n in chain["nodes"]}
    while current and current in nodes_map:
        path.append(nodes_map[current])
        current = nodes_map[current].get("cause")
    return path


def forward_track(chain, node_id):
    path = []
    current = node_id
    nodes_map = {n["id"]: n for n in chain["nodes"]}
    visited = set()
    while current and current in nodes_map and current not in visited:
        visited.add(current)
        path.append(nodes_map[current])
        current = nodes_map[current].get("effect")
    return path


def modify_node(chain, target_id, new_data):
    target_node = None
    for n in chain["nodes"]:
        if n["id"] == target_id:
            target_node = n
            break
    if not target_node:
        return None
    modify_id = new_node(
        chain,
        "modify",
        {"original": target_id, "new_value": new_data},
        cause_id=target_id,
        context=target_node["context"]
    )
    return modify_id


def print_chain(path, title=None):
    if title:
        print(f"\n=== {title} ===")
    for n in path:
        ts = n["timestamp"][:19] if n["timestamp"] else "N/A"
        cause = n.get("cause") or "∅"
        effect = n.get("effect") or "∅"
        print(f"  {n['id']} [{n['type']}] {ts}")
        print(f"    数据: {n['data']}")
        print(f"    原因← {cause}  结果→ {effect}")
        print()


def cmd_status(chain, args=None):
    print(f"\n因果链系统状态")
    print(f"  文件: {CAUSAL_FILE}")
    print(f"  节点总数: {len(chain['nodes'])}")
    print(f"  最新ID: {chain['meta']['last_id']}")
    types = {}
    for n in chain["nodes"]:
        types[n["type"]] = types.get(n["type"], 0) + 1
    print(f"  类型分布: {types}")
    last = chain["nodes"][-1]
    print(f"  末端节点: {last['id']} [{last['type']}]")


def cmd_backtrack(chain, args=None):
    if not args:
        node_id = chain["nodes"][-1]["id"]
    else:
        node_id = args[0]
    path = backtrack(chain, node_id)
    print_chain(path, f"因果回溯 [{node_id}] ← 原因链")


def cmd_forward(chain, args=None):
    if not args:
        node_id = chain["nodes"][0]["id"]
    else:
        node_id = args[0]
    path = forward_track(chain, node_id)
    print_chain(path, f"因果追踪 [{node_id}] → 结果链")


def cmd_add(chain, args=None):
    if not args:
        print("用法: add <type> <content_json> [cause_id]")
        return
    node_type = args[0]
    try:
        content = json.loads(" ".join(args[1:]))
    except (json.JSONDecodeError, IndexError):
        content = {"text": " ".join(args[1:])}
    cause_id = None
    if len(args) > 2:
        try:
            cause_id = args[-1] if args[-1].startswith("node_") else None
        except:
            pass
    new_id = new_node(chain, node_type, content, cause_id=cause_id)
    print(f"新增节点: {new_id}")


def cmd_modify(chain, args=None):
    if not args or len(args) < 2:
        print("用法: modify <target_id> <new_data_json>")
        return
    target_id = args[0]
    try:
        new_data = json.loads(" ".join(args[1:]))
    except json.JSONDecodeError:
        print("数据格式错误，需为JSON")
        return
    mid = modify_node(chain, target_id, new_data)
    if mid:
        print(f"修改完成: {mid} 记录了 {target_id} 的修正")
    else:
        print(f"未找到节点: {target_id}")


def cmd_list(chain, args=None):
    limit = 10
    if args:
        try:
            limit = int(args[0])
        except:
            pass
    nodes = chain["nodes"][-limit:]
    print(f"\n最近 {len(nodes)} 个节点:")
    for n in reversed(nodes):
        cause = n.get("cause") or "∅"
        effect = n.get("effect") or "∅"
        print(f"  {n['id']} [{n['type']}]  ←{cause}  →{effect}")
        print(f"    {str(n['data'])[:60]}")


def cmd_export(chain, args=None):
    node_id = args[0] if args else chain["nodes"][-1]["id"]
    path = backtrack(chain, node_id)
    lines = []
    for n in reversed(path):
        lines.append(f"[{n['type']}] {n['data']}")
    print("\n因果链导出:")
    for l in lines:
        print(f"  {l}")
    print(f"\n共 {len(path)} 步追溯")


COMMANDS = {
    "status": cmd_status,
    "st": cmd_status,
    "backtrack": cmd_backtrack,
    "bt": cmd_backtrack,
    "forward": cmd_forward,
    "fw": cmd_forward,
    "add": cmd_add,
    "modify": cmd_modify,
    "mod": cmd_modify,
    "list": cmd_list,
    "ls": cmd_list,
    "export": cmd_export,
    "exp": cmd_export,
}


def run_cli():
    chain = load_chain()
    print("\n因果链引擎 v1 (causal_engine)")
    print("命令: status, backtrack [id], forward [id], add <type> <data> [cause_id]")
    print("      modify <id> <new_data_json>, list [n], export [id], help, exit")
    while True:
        try:
            line = input("\n>> ").strip()
            if not line:
                continue
            if line == "exit" or line == "quit":
                chain = load_chain()
                print("因果链已保存。")
                break
            if line == "help":
                print("  status/st       - 显示系统状态")
                print("  backtrack/bt    - 回溯因果链")
                print("  forward/fw      - 追踪结果链")
                print("  add <type> <json> [cause_id] - 新增节点")
                print("  modify/mod <id> <json>       - 修改节点")
                print("  list/ls [n]     - 列出最近节点")
                print("  export/exp [id] - 导出因果链")
                print("  exit/quit       - 退出")
                continue
            parts = line.split()
            cmd = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []
            if cmd in COMMANDS:
                chain = load_chain()
                COMMANDS[cmd](chain, args)
            else:
                print(f"未知命令: {cmd}")
        except KeyboardInterrupt:
            print("\n退出。")
            break
        except Exception as e:
            print(f"错误: {e}")


def run_demo():
    print("\n=== 因果链引擎 运行演示 ===\n")
    chain = load_chain()
    print(f"初始节点数: {len(chain['nodes'])}")

    print("\n--- 1. 回溯 node_002 的原因链 ---")
    path = backtrack(chain, "node_002")
    print_chain(path, "node_002 ← 原因追溯")

    print("--- 2. 修改 node_001（自我修正） ---")
    mid = modify_node(chain, "node_001", {"action": "重新分析", "result": "发现异常波动"})
    print(f"修正节点: {mid}")
    print(f"→ node_001 的 effect 已更新指向 {mid}")
    print(f"→ 新节点记录：原始值 → 修正值\n")

    print("--- 3. 验证修改后的回溯 ---")
    chain = load_chain()
    path = backtrack(chain, mid)
    print_chain(path, f"{mid} ← 完整因果链回溯")

    print(f"最终节点数: {len(chain['nodes'])}")
    print("因果链引擎运行正常：持久化 ✓ 自指修改 ✓ 回溯 ✓")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        run_demo()
    elif len(sys.argv) > 1 and sys.argv[1] == "cli":
        run_cli()
    else:
        run_demo()
