"""技能引擎包 - schema 校验、技能加载、执行、模式记录"""
from .schema import validate_against_schema, validate_skill_io, _log_contract_violation
from .store import SKILLS_DIR, DRAFTS_DIR, list_skills, format_skills_for_prompt
from .runner import execute_skill, _substitute_vars
from .patterns import record_pattern, list_drafts, _normalize_input
