"""技能存储：加载、索引、列表"""
import os
import json

SKILLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills")
DRAFTS_DIR = os.path.join(SKILLS_DIR, "drafts")


def _load_index() -> dict:
    path = os.path.join(SKILLS_DIR, "index.json")
    if not os.path.isfile(path):
        return {"skills": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"skills": []}


def _skill_path(name: str) -> str:
    index = _load_index()
    for sk in index.get("skills", []):
        if sk["name"] == name:
            return os.path.join(SKILLS_DIR, sk["file"])
    return None


def _load_skill(name: str) -> dict:
    skill_file = _skill_path(name)
    if not skill_file or not os.path.isfile(skill_file):
        return None
    try:
        with open(skill_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"error": f"读取技能文件失败: {e}"}


def list_skills() -> list:
    index = _load_index()
    return [
        {
            "name": s["name"], "description": s["description"],
            "category": s.get("category", "未分类"), "frequency": s.get("frequency", 0),
            "input_schema": s.get("input_schema"), "output_schema": s.get("output_schema"),
        }
        for s in index.get("skills", [])
    ]


def format_skills_for_prompt() -> str:
    skills = list_skills()
    if not skills:
        return ""
    lines = ["\n【本地技能系统】你可以通过 run_skill 工具调用以下预装技能："]
    for sk in skills:
        desc = sk.get("description", "")
        ins = sk.get("input_schema")
        outs = sk.get("output_schema")
        parts = [f"  · {sk['name']}: {desc}"]
        if ins and ins.get("properties"):
            parts.append(f"    输入参数: {', '.join(ins['properties'].keys())}")
        if outs and outs.get("properties"):
            parts.append(f"    输出字段: {', '.join(outs['properties'].keys())}")
        lines.extend(parts)
    lines.append("\n当用户请求匹配某个技能的描述时，优先使用 run_skill 而非手动组合工具。")
    return "\n".join(lines)
