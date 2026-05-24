"""Schema 校验 + 契约违规日志"""
import os
import json
from datetime import datetime

SKILLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills")
CONTRACT_LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug_err.log")


def _log_contract_violation(skill_name: str, stage: str, detail: str):
    try:
        entry = {"timestamp": datetime.now().isoformat(), "type": "contract_violation", "skill": skill_name, "stage": stage, "detail": detail}
        with open(CONTRACT_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n{json.dumps(entry, ensure_ascii=False)}\n")
    except Exception:
        pass


def validate_against_schema(value, schema: dict, path: str = "$") -> list:
    errors = []
    if not schema:
        return errors
    st = schema.get("type")
    if value is None:
        if schema.get("nullable", False):
            return errors
        return [f"{path}: 值为空"]
    if st == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: 期望 string, 得到 {type(value).__name__}")
        else:
            if "maxLength" in schema and len(value) > schema["maxLength"]:
                errors.append(f"{path}: 长度 {len(value)} 超过上限 {schema['maxLength']}")
            if "minLength" in schema and len(value) < schema["minLength"]:
                errors.append(f"{path}: 长度 {len(value)} 低于下限 {schema['minLength']}")
    elif st == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: 期望 integer, 得到 {type(value).__name__}")
        else:
            if "minimum" in schema and value < schema["minimum"]:
                errors.append(f"{path}: {value} 低于最小值 {schema['minimum']}")
            if "maximum" in schema and value > schema["maximum"]:
                errors.append(f"{path}: {value} 超过最大值 {schema['maximum']}")
    elif st == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: 期望 number, 得到 {type(value).__name__}")
    elif st == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{path}: 期望 boolean, 得到 {type(value).__name__}")
    elif st == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: 期望 array, 得到 {type(value).__name__}")
        else:
            item_schema = schema.get("items", {})
            if len(value) < schema.get("minItems", 0):
                errors.append(f"{path}: 元素数 {len(value)} 少于最小值 {schema.get('minItems', 0)}")
            if len(value) > schema.get("maxItems", float("inf")):
                errors.append(f"{path}: 元素数 {len(value)} 超过最大值 {schema.get('maxItems', float('inf'))}")
            for i, item in enumerate(value):
                errors.extend(validate_against_schema(item, item_schema, f"{path}[{i}]"))
    elif st == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: 期望 object, 得到 {type(value).__name__}")
        else:
            props = schema.get("properties", {})
            required = schema.get("required", [])
            for req_key in required:
                if req_key not in value:
                    errors.append(f"{path}.{req_key}: 缺少必填字段")
            for key, val in value.items():
                if key in props:
                    errors.extend(validate_against_schema(val, props[key], f"{path}.{key}"))
    return errors


def validate_skill_io(skill: dict) -> list:
    errors = []
    for schema_key in ("input_schema", "output_schema"):
        schema = skill.get(schema_key)
        if schema is None:
            continue
        if not isinstance(schema, dict):
            errors.append(f"{schema_key}: 必须是 object")
            continue
        st = schema.get("type")
        if st and st not in ("object", "array", "string", "integer", "number", "boolean"):
            errors.append(f"{schema_key}.type: 未知类型 '{st}'")
    return errors
