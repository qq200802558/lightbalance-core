"""安全配置：受保护的核心文件和危险命令清单"""
PROTECTED_PATHS = [
    "core/agent/__init__.py", "core/agent/prompt_builder.py", "core/agent/compress.py",
    "core/agent/chat_sync.py", "core/agent/stream.py",
    "core/base_tools/__init__.py", "core/base_tools/definitions.py", "core/base_tools/system.py",
    "core/base_tools/functions.py", "core/base_tools/history.py", "core/base_tools/memory.py",
    "core/base_tools/security_config.py", "core/base_tools/save_template.py",
    "core/llm.py", "core/skill_engine.py",
    "core/tools/__init__.py", "core/tools/run_skill.py",
    "core/plan_manager.py", "core/security.py",
    "main.py", "config.py", "config.json",
    "skills/index.json",
]

DANGEROUS_COMMAND_PATTERNS = [
    "rm -rf /", "format c:", "diskpart",
    "del /f /s /q c:", "rmdir /s /q c:",
]
