"""工具系统核心：注册、执行、校验、日志"""
import os
import json
from datetime import datetime

_TOOL_MAP = {}
CONTRACT_LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug_err.log")

from .definitions import TOOL_DEFINITIONS
from .history import record_execution
from .memory import update_command_memory

# 从 TOOL_DEFINITIONS 构建参数 schema 索引
_TOOL_PARAM_SCHEMAS = {}
for _td in TOOL_DEFINITIONS:
    _fn = _td.get("function", {})
    _name = _fn.get("name")
    _params = _fn.get("parameters")
    if _name and _params:
        _TOOL_PARAM_SCHEMAS[_name] = _params


import os


def _log_tool_error(name, arguments, error_type, detail):
    try:
        entry = {
            "timestamp": datetime.now().isoformat(),
            "type": "tool_error",
            "tool": name,
            "arguments": dict(arguments),
            "error_type": error_type,
            "detail": detail,
        }
        with open(CONTRACT_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n{json.dumps(entry, ensure_ascii=False)}\n")
    except Exception:
        pass


def _validate_tool_args(name: str, arguments: dict) -> list:
    schema = _TOOL_PARAM_SCHEMAS.get(name)
    if not schema:
        return []
    errors = []
    props = schema.get("properties", {})
    required = schema.get("required", [])
    for req in required:
        if req not in arguments:
            errors.append(f"缺少必填参数: {req}")
    for key, val in arguments.items():
        prop = props.get(key)
        if not prop:
            continue
        et = prop.get("type")
        if et == "string" and not isinstance(val, str):
            errors.append(f"参数 {key}: 期望 string, 得到 {type(val).__name__}")
        elif et in ("integer", "number") and not isinstance(val, (int, float)):
            errors.append(f"参数 {key}: 期望 {et}, 得到 {type(val).__name__}")
        elif et == "boolean" and not isinstance(val, bool):
            errors.append(f"参数 {key}: 期望 boolean, 得到 {type(val).__name__}")
        elif et == "array" and not isinstance(val, list):
            errors.append(f"参数 {key}: 期望 array, 得到 {type(val).__name__}")
        elif et == "object" and not isinstance(val, dict):
            errors.append(f"参数 {key}: 期望 object, 得到 {type(val).__name__}")
    return errors


def register(name):
    """装饰器：注册工具函数"""
    def decorator(func):
        _TOOL_MAP[name] = func
        return func
    return decorator


def tool_descriptions():
    """返回工具定义的 JSON，供 LLM 使用"""
    return TOOL_DEFINITIONS


def execute_tool(name: str, arguments: dict) -> str:
    """执行工具：校验参数 → 执行 → 记录 → 安全巡逻"""
    errors = _validate_tool_args(name, arguments)
    if errors:
        detail = "; ".join(errors)
        _log_tool_error(name, arguments, "validation_error", detail)
        return f"❌ 参数校验失败: {detail}"

    from .memory import ensure_environment
    ensure_environment()

    func = _TOOL_MAP.get(name)
    if not func:
        _log_tool_error(name, arguments, "unknown_tool", "")
        return f"错误：未知工具 {name}"
    try:
        result = func(**arguments)
        record_execution(name, arguments, result, success=True)
        update_command_memory(name, arguments, result, True)
        return str(result)
    except Exception as e:
        err_msg = f"执行 {name} 出错: {e}"
        record_execution(name, arguments, err_msg, success=False)
        update_command_memory(name, arguments, err_msg, False)
        return err_msg
