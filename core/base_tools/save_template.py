"""模板管理：save_template 工具 — 每模板一个独立文件"""
import os
import json
import re
from .system import register

TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "skills", "templates",
)


def _safe_name(text: str) -> str:
    """触发词 → 安全的文件名"""
    name = re.sub(r'[^\w\u4e00-\u9fff]', '_', text)[:40]
    return f"__{name}.json"


@register("save_template")
def save_template(trigger: str, response: str) -> str:
    """保存问答对到模板库（每个模板独立文件），下次同问直接命中"""
    try:
        if not trigger or not response:
            return "❌ 触发词和回复不能为空"
        os.makedirs(TEMPLATES_DIR, exist_ok=True)
        filename = _safe_name(trigger)
        filepath = os.path.join(TEMPLATES_DIR, filename)

        # 检查是否已存在相同触发词
        for fname in os.listdir(TEMPLATES_DIR):
            if fname.endswith(".json"):
                with open(os.path.join(TEMPLATES_DIR, fname), "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                        if trigger in data.get("triggers", []):
                            return f"⚠️ 模板已存在: {trigger} → {fname}"
                    except Exception:
                        continue

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(
                {"triggers": [trigger], "response": response, "brief": True},
                f, ensure_ascii=False, indent=2,
            )
        return f"✅ 已保存模板: 「{trigger}」→ 「{response[:50]}」({filename})"
    except Exception as e:
        return f"❌ 保存模板失败: {e}"
