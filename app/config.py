"""配置文件 - API密钥存放在用户文档目录，避免上传到代码仓库"""

import os
import json

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DOCUMENTS_DIR = os.path.expanduser("~/Documents")
SECRET_KEYS_DIR = os.path.join(DOCUMENTS_DIR, "LightBalance")
SECRET_KEYS_FILE = os.path.join(SECRET_KEYS_DIR, "secret_keys.json")

CONFIG_FILE = os.path.join(_PROJECT_ROOT, "config.json")

DEFAULT_CONFIG = {
    "llm_provider": "deepseek",
    "deepseek_model": "deepseek-v4-flash",
    "qwen_model": "qwen-plus",
    "glm_model": "glm-4-plus",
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

DEFAULT_SECRET_KEYS = {
    "deepseek_api_key": "",
    "qwen_api_key": "",
    "glm_api_key": ""
}

GIT_TOKEN_FILE = os.path.join(SECRET_KEYS_DIR, "git_token.json")

DEFAULT_GIT_TOKEN = {
    "git_token": "",
    "git_repo_url": "https://gitee.com/wang-wei-0688/lightbalance-core.git"
}


def _load_secret_keys():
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
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    with open(GIT_TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(token_config, f, ensure_ascii=False, indent=2)


def load_config():
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        cfg = dict(DEFAULT_CONFIG)
    else:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                raw_cfg = json.load(f)
            cfg = {k: v for k, v in raw_cfg.items() if k not in DEFAULT_SECRET_KEYS}
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
        except Exception:
            cfg = dict(DEFAULT_CONFIG)
    secret_keys = _load_secret_keys()
    cfg.update(secret_keys)
    return cfg


def save_config(cfg):
    save_cfg = {k: v for k, v in cfg.items() if k not in DEFAULT_SECRET_KEYS}
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(save_cfg, f, ensure_ascii=False, indent=2)


def save_secret_keys(keys):
    os.makedirs(SECRET_KEYS_DIR, exist_ok=True)
    with open(SECRET_KEYS_FILE, "w", encoding="utf-8") as f:
        json.dump(keys, f, ensure_ascii=False, indent=2)


def get_llm_config(cfg):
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
