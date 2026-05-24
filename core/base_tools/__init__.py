"""base_tools 包 - 自动工具模块，按职责拆分为小文件"""
from .history import HISTORY_DIR, HISTORY_FILE, RECORDABLE_TOOLS, load_history, save_history, record_execution
from .memory import MEMORY_DIR, COMMAND_MEMORY_FILE, ENV_FILE, FREQUENCY_THRESHOLD
from .memory import load_command_memory, save_command_memory, update_command_memory
from .memory import get_environment_info, ensure_environment, load_environment, _build_command_key
from .definitions import TOOL_DEFINITIONS
from .system import _TOOL_MAP, register, execute_tool, _validate_tool_args, tool_descriptions
from .functions import (
    run_command, open_file, read_file, write_file,
    screenshot, mouse_click, type_text, press_key,
    get_cursor_position, list_directory, run_python_code,
    query_memory, list_processes, list_ports, get_system_load,
    read_plan, advance_plan, add_plan_note,
    _is_windows,
)
from .security_config import PROTECTED_PATHS, DANGEROUS_COMMAND_PATTERNS
from .save_template import TEMPLATES_DIR, save_template
