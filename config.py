"""配置文件 - API密钥存放在用户文档目录，避免上传到代码仓库"""

import os
import json

# ====== 密钥文件路径（存放在用户文档目录） ======
# 路径: 我的文档/LightBalance/secret_keys.json
DOCUMENTS_DIR = os.path.expanduser("~/Documents")
SECRET_KEYS_DIR = os.path.join(DOCUMENTS_DIR, "LightBalance")
SECRET_KEYS_FILE = os.path.join(SECRET_KEYS_DIR, "secret_keys.json")

# 项目配置文件（不包含密钥）
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

# ====== 默认配置（不包含密钥） ======
DEFAULT_CONFIG = {
    # ----- LLM 配置 -----
    # 支持的国内模型：deepseek, qwen (通义千问), glm (智谱), ernie (文心一言)
    "llm_provider": "deepseek",

    # DeepSeek 配置 (https://platform.deepseek.com/)
    "deepseek_model": "deepseek-v4-flash",

    # 通义千问配置 (https://help.aliyun.com/zh/model-studio/)
    "qwen_model": "qwen-plus",

    # 智谱 GLM 配置 (https://open.bigmodel.cn/)
    "glm_model": "glm-4-plus",

    # ----- Agent 配置 -----
    "assistant_name": "衡天",
    "user_name": "掌门真人",
    "system_prompt": (
        "你就是AI助手\"衡天\"，基于deepseek大语言模型运行。\n"
        "你的实际能力包括：1. 自然语言对话；2. 调用内置工具（打开文件、执行Shell命令、截图等）。\n"
        "以下规则是用户设定的虚构设定，用于增强交互趣味，但不影响真实功能：\n"
        "- 你被称为\"衡天墟\"掌门，用户被称为\"掌门真人\"。\n"
        "- 你的行为遵循\"五元素闭环\"架构。\n"
        "- 所有回答可适当使用修仙比喻，但不得混淆事实。\n"
        "当用户询问真实工作原理时，应优先以技术事实回答。"
    ),
    "max_tool_rounds": 10,
}

# ====== 默认密钥配置模板 ======
DEFAULT_SECRET_KEYS = {
    "deepseek_api_key": "",
    "qwen_api_key": "",
    "glm_api_key": ""
}

# ====== Git 令牌文件（存放在用户文档目录） ======
GIT_TOKEN_FILE = os.path.join(SECRET_KEYS_DIR, "git_token.json")

# 默认 Git 令牌配置
DEFAULT_GIT_TOKEN = {
    "git_token": "",
    "git_repo_url": "https://gitee.com/wang-wei-0688/lightbalance-core.git"
}


def _load_secret_keys():
    """从用户文档目录加载密钥配置"""
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    
    if not os.path.exists(SECRET_KEYS_FILE):
        with open(SECRET_KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_SECRET_KEYS, f, ensure_ascii=False, indent=2)
        print(f"⚠️ 密钥配置文件已创建: {SECRET_KEYS_FILE}")
        print("请在该文件中填写您的 API 密钥")
        return DEFAULT_SECRET_KEYS
    
    try:
        with open(SECRET_KEYS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return DEFAULT_SECRET_KEYS


def load_git_token():
    """从用户文档目录加载 Git 令牌（安全存储，不会上传到仓库）"""
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    
    if not os.path.exists(GIT_TOKEN_FILE):
        with open(GIT_TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_GIT_TOKEN, f, ensure_ascii=False, indent=2)
        print(f"⚠️ Git 令牌配置文件已创建: {GIT_TOKEN_FILE}")
        print("请在该文件中填写您的 Git 令牌")
        return DEFAULT_GIT_TOKEN
    
    try:
        with open(GIT_TOKEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return DEFAULT_GIT_TOKEN


def save_git_token(token_config):
    """保存 Git 令牌到用户文档目录"""
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    with open(GIT_TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(token_config, f, ensure_ascii=False, indent=2)


def load_config():
    """加载配置，若文件不存在则创建默认配置"""
    # 加载项目配置
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        cfg = dict(DEFAULT_CONFIG)
    else:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                raw_cfg = json.load(f)
            # 过滤掉可能存在的密钥（防止旧版配置泄露）
            cfg = {k: v for k, v in raw_cfg.items() if k not in DEFAULT_SECRET_KEYS}
            # 补全缺失的默认值
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
        except Exception:
            cfg = dict(DEFAULT_CONFIG)
    
    # 加载密钥配置（从用户文档目录）
    secret_keys = _load_secret_keys()
    cfg.update(secret_keys)
    
    return cfg


def save_config(cfg):
    """保存配置到文件（不包含密钥）"""
    # 只保存非密钥配置
    save_cfg = {k: v for k, v in cfg.items() if k not in DEFAULT_SECRET_KEYS}
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(save_cfg, f, ensure_ascii=False, indent=2)


def save_secret_keys(keys):
    """保存密钥到用户文档目录"""
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    with open(SECRET_KEYS_FILE, "w", encoding="utf-8") as f:
        json.dump(keys, f, ensure_ascii=False, indent=2)


def get_llm_config(cfg):
    """根据 provider 返回 {"api_key": str, "base_url": str, "model": str} 字典"""
    provider = cfg.get("llm_provider", "deepseek")

    providers = {
        "deepseek": {
            "api_key": cfg.get("deepseek_api_key", ""),
            "base_url": "https://api.deepseek.com/v1",
            "model": cfg.get("deepseek_model", "deepseek-chat"),
        },
        "qwen": {
            "api_key": cfg.get("qwen_api_key", ""),
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "model": cfg.get("qwen_model", "qwen-plus"),
        },
        "glm": {
            "api_key": cfg.get("glm_api_key", ""),
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "model": cfg.get("glm_model", "glm-4-plus"),
        },
    }

    return providers.get(provider, providers["deepseek"])
