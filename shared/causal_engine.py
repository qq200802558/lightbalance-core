"""因果链引擎 — 核心数据模型，由 causal_agent 使用"""

import json
import os
from datetime import datetime, timezone

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
CAUSAL_FILE = os.path.join(DATA_DIR, "causal_chain.json")


def load_chain():
    with open(CAUSAL_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_chain(chain):
    os.makedirs(DATA_DIR, exist_ok=True)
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
