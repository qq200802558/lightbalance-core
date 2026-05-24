"""模式记录：归一化 → 匹配 → 计数 → 生成草稿"""
import os
import json
import re
import hashlib
from datetime import datetime
from .store import SKILLS_DIR, DRAFTS_DIR, _load_index

PATTERNS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "memory", "patterns.json",
)
_DRAFT_THRESHOLD = 3

_NORMALIZE_NOISE = frozenset({
    '帮我', '我打', '打来', '来这', '这个', '那个', '个文', '个配',
    '给我', '你看', '看看', '出来', '一下', '一些', '知道',
    '可以', '能用', '使用', '怎么', '什么',
})


def _normalize_input(text: str) -> str:
    cleaned = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fff]', '', text)
    grams = set()
    for seg in re.findall(r'[\u4e00-\u9fff]{2,}', cleaned):
        for i in range(len(seg) - 1):
            g = seg[i:i+2]
            if g not in _NORMALIZE_NOISE:
                grams.add(g)
    for w in re.findall(r'[a-zA-Z]{2,}', cleaned):
        grams.add(w.lower())
    return json.dumps(sorted(grams), ensure_ascii=False, separators=(',', ':'))


def _load_patterns() -> list:
    try:
        if os.path.isfile(PATTERNS_FILE):
            with open(PATTERNS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []


def _save_patterns(patterns: list):
    try:
        os.makedirs(os.path.dirname(PATTERNS_FILE), exist_ok=True)
        with open(PATTERNS_FILE, "w", encoding="utf-8") as f:
            json.dump(patterns[-200:], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def record_pattern(user_input: str, tools_used: list, force: bool = False) -> dict:
    if not user_input or not tools_used:
        return {}
    norm = _normalize_input(user_input)
    try:
        cur = set(json.loads(norm))
    except Exception:
        return {}
    if not cur:
        return {}

    patterns = _load_patterns()
    tool_set = set(tools_used)
    matched = None
    for p in patterns:
        try:
            p_set = set(json.loads(p.get("normalized", "[]")))
        except Exception:
            continue
        inter = cur & p_set
        union = cur | p_set
        if union and len(inter) / len(union) >= 0.5:
            if set(p.get("tools_used", [])) & tool_set:
                matched = p
                break

    if matched:
        matched["count"] = matched.get("count", 0) + 1
        matched["last_seen"] = datetime.now().isoformat()
        matched["tools_used"] = list(tool_set)
        examples = matched.get("examples", [])
        if user_input not in examples:
            examples.append(user_input)
        matched["examples"] = examples
        _save_patterns(patterns)

        if matched["count"] >= _DRAFT_THRESHOLD and not matched.get("drafted"):
            draft = _generate_draft_from_pattern(matched)
            matched["drafted"] = True
            _save_patterns(patterns)
            return draft

        if force and not matched.get("drafted"):
            old_count = matched["count"]
            matched["count"] = _DRAFT_THRESHOLD
            draft = _generate_draft_from_pattern(matched)
            matched["drafted"] = True
            matched["count"] = old_count
            _save_patterns(patterns)
            return draft
        return {}

    patterns.append({
        "normalized": norm, "count": 1, "tools_used": list(tool_set),
        "examples": [user_input], "first_seen": datetime.now().isoformat(),
        "last_seen": datetime.now().isoformat(), "drafted": False,
    })

    if force:
        last = patterns[-1]
        last["count"] = _DRAFT_THRESHOLD
        draft = _generate_draft_from_pattern(last)
        last["drafted"] = True
        last["count"] = 1
        _save_patterns(patterns)
        return draft

    _save_patterns(patterns)
    return {}


def _generate_draft_from_pattern(pattern: dict) -> dict:
    try:
        os.makedirs(DRAFTS_DIR, exist_ok=True)
        examples = pattern.get("examples", [])
        desc = examples[0][:60] if examples else "自动生成技能草稿"
        grams = json.loads(pattern.get("normalized", "[]"))
        cn_grams = [g for g in grams if re.match(r'^[\u4e00-\u9fff]{2}$', g)]
        name_part = ''.join(cn_grams[:4]) or "auto"
        skill_name = f"draft_{name_part}"

        draft = {
            "name": skill_name, "description": desc, "category": "草稿",
            "author": "Plaw 自动生成", "version": "0.1", "status": "draft",
            "source_pattern": {
                "count": pattern.get("count", 0),
                "tools": pattern.get("tools_used", []),
                "examples": examples,
            },
            "input_schema": {"type": "object", "properties": {}, "required": []},
            "output_schema": {
                "type": "object",
                "properties": {"result": {"type": "string", "description": "执行结果"}},
                "required": ["result"],
            },
            "steps": [{"tool": t, "args": {}} for t in pattern.get("tools_used", [])],
        }

        draft_file = f"{skill_name}.skill.json"
        draft_path = os.path.join(DRAFTS_DIR, draft_file)
        with open(draft_path, "w", encoding="utf-8") as f:
            json.dump(draft, f, ensure_ascii=False, indent=2)

        index = _load_index()
        if not any(sk["name"] == skill_name for sk in index.get("skills", [])):
            index.setdefault("skills", []).append({
                "name": skill_name, "description": f"📝 {desc} (草稿)",
                "file": f"drafts/{draft_file}", "category": "草稿",
                "frequency": 0, "status": "draft",
            })
            with open(os.path.join(SKILLS_DIR, "index.json"), "w", encoding="utf-8") as f:
                json.dump(index, f, ensure_ascii=False, indent=2)
        return {"name": skill_name, "description": desc, "count": pattern.get("count", 0)}
    except Exception as e:
        return {"error": str(e)}


def list_drafts() -> list:
    index = _load_index()
    return [
        {"name": s["name"], "description": s.get("description", ""), "count": s.get("frequency", 0)}
        for s in index.get("skills", []) if s.get("status") == "draft"
    ]
