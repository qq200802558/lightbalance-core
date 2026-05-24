"""LLM 路由器 - 模型无关调度核心（增强版）

职责：
1. 自动发现本地可用模型（Ollama）
2. 智能路由：优先使用云端模型，本地作为备份
3. 自动降级：云端不可用自动切换本地
4. 友好提示：引导用户配置

核心特性：
- 启动时自动检测本地 Ollama 服务
- 获取可用的本地模型列表
- 优先使用云端模型（响应更快、能力更强）
- 云端不可用时自动降级到本地
- 提供清晰的错误提示和配置引导
"""

import requests
from typing import Any, Dict, List, Optional, Callable
from enum import Enum
from config import load_config, get_llm_config, SECRET_KEYS_FILE

class ModelProvider(Enum):
    LOCAL = "local"
    DEEPSEEK = "deepseek"
    QWEN = "qwen"
    GLM = "glm"
    ERNIE = "ernie"

class LLMRouter:
    """LLM 路由器 - 实现模型无关性和智能切换"""

    def __init__(self):
        self._config = load_config()
        self._current_provider: ModelProvider = self._detect_provider()
        self._local_models: List[str] = []
        self._local_available = False
        self._cloud_available = False
        self._llm_client = None
        
        # 启动时自动检测
        self._detect_local_models()
        self._check_cloud_availability()
        self._init_client()

    def _detect_provider(self) -> ModelProvider:
        """检测配置的模型提供商"""
        provider_map = {
            "deepseek": ModelProvider.DEEPSEEK,
            "qwen": ModelProvider.QWEN,
            "glm": ModelProvider.GLM,
            "ernie": ModelProvider.ERNIE,
        }
        provider = self._config.get("llm_provider", "deepseek")
        return provider_map.get(provider, ModelProvider.DEEPSEEK)

    def _detect_local_models(self):
        """自动检测本地 Ollama 服务和可用模型"""
        try:
            resp = requests.get("http://127.0.0.1:11434/api/tags", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                self._local_models = [model["name"] for model in data.get("models", [])]
                self._local_available = len(self._local_models) > 0
                
                if self._local_available:
                    print(f"[OK] 本地 Ollama 服务已连接，可用模型: {self._local_models}")
                else:
                    print("[INFO] 本地 Ollama 服务已连接，但未找到可用模型")
            else:
                self._local_available = False
                print("[INFO] 本地 Ollama 服务不可用（状态码异常）")
        except requests.exceptions.ConnectionError:
            self._local_available = False
            print("[INFO] 本地 Ollama 服务未启动或不可达")
        except Exception as e:
            self._local_available = False
            print(f"[ERROR] 检测本地模型时出错: {e}")

    def _check_cloud_availability(self):
        """检查云端模型配置是否完整"""
        llm_cfg = get_llm_config(self._config)
        api_key = llm_cfg.get("api_key", "").strip()
        self._cloud_available = bool(api_key)
        
        if self._cloud_available:
            print(f"[OK] 云端模型 {self._current_provider.value} 已配置")
        else:
            print(f"[WARN] 云端模型 {self._current_provider.value} 未配置 API Key")

    def _init_client(self):
        """初始化 LLM 客户端"""
        if not self._cloud_available:
            return

        llm_cfg = get_llm_config(self._config)
        api_key = llm_cfg.get("api_key", "")

        try:
            from core.llm import LLMClient
            self._llm_client = LLMClient(
                api_key=api_key,
                base_url=llm_cfg.get("base_url", ""),
                model=llm_cfg.get("model", "gpt-4")
            )
        except Exception as e:
            self._llm_client = None
            print(f"[ERROR] 初始化云端客户端失败: {e}")

    def _try_local_model(self, messages: List[Dict]) -> Optional[str]:
        """尝试用本地模型处理"""
        if not self._local_available or not self._local_models:
            return None

        try:
            import openai
            client = openai.OpenAI(
                api_key="dummy",
                base_url="http://127.0.0.1:11434/v1"
            )

            # 使用第一个可用的本地模型
            model_name = self._local_models[0]
            
            # 构建消息：只包含用户消息，不添加系统提示词（避免干扰）
            # 过滤出非系统消息
            user_messages = [m for m in messages if m.get("role") != "system"]
            
            # 如果没有用户消息，返回 None
            if not user_messages:
                return None
                
            # 只取最近的用户消息
            recent_messages = user_messages[-3:]

            response = client.chat.completions.create(
                model=model_name,
                messages=recent_messages,
                stream=False,
                max_tokens=1024
            )
            
            content = response.choices[0].message.content.strip()
            
            # 检查是否需要升级到云端
            if content and ("ESCALATE" in content):
                content = content.replace("ESCALATE", "").strip()
                return None  # 返回 None 表示需要升级
            
            # 如果内容为空，返回 None 让云端处理
            if not content:
                return None
            
            return content

        except Exception as e:
            print(f"[ERROR] 本地模型处理失败: {e}")
            return None

    def chat(self, messages: List[Dict], tools: List = None, model: str = None) -> Dict:
        """发送对话请求（智能路由）- 优先使用云端模型"""
        # 1. 先检查配置状态
        if not self._local_available and not self._cloud_available:
            return {
                "error": "no_model_available",
                "message": self._get_no_model_message()
            }

        # 2. 优先使用云端模型（响应更快、能力更强）
        if self._cloud_available:
            if self._llm_client is None:
                self._init_client()

            if self._llm_client is not None:
                try:
                    return self._llm_client.chat(messages, tools)
                except Exception as e:
                    print(f"[WARN] 云端模型调用失败，降级到本地: {e}")

        # 3. 云端不可用，降级到本地模型
        if self._local_available:
            local_result = self._try_local_model(messages)
            if local_result is not None:
                return {"choices": [{"message": {"content": local_result}}]}

        # 4. 都不可用
        return {
            "error": "all_models_unavailable",
            "message": "云端和本地模型都不可用，请检查配置"
        }

    def chat_stream(self, messages: List[Dict], tools: List = None):
        """流式对话（直接使用云端）"""
        if not self._cloud_available:
            yield {"error": "cloud_not_configured", "message": self._get_cloud_config_message()}
            return

        if self._llm_client is None:
            self._init_client()

        if self._llm_client is None:
            yield {"error": "LLM client not initialized"}
            return

        try:
            yield from self._llm_client.chat_stream(messages, tools)
        except Exception as e:
            yield {"error": str(e)}

    def _requires_cloud_model(self, messages: List[Dict], tools: List = None) -> bool:
        """判断是否需要云端模型"""
        # 如果有工具调用，需要云端
        if tools and len(tools) > 0:
            return True

        # 分析对话内容判断复杂度
        recent_messages = [m for m in messages if m.get("role") == "user"][-3:]
        
        complexity_keywords = [
            "写代码", "编程", "修改代码", "生成代码",
            "分析", "设计", "规划", "计划",
            "总结", "报告", "文档", "详细",
            "复杂", "困难", "挑战", "深度"
        ]

        for msg in recent_messages:
            content = msg.get("content", "").lower()
            if any(keyword in content for keyword in complexity_keywords):
                return True

        # 长对话需要更多上下文，使用云端
        if len(messages) > 8:
            return True

        return False

    def _get_no_model_message(self) -> str:
        """获取没有可用模型时的提示消息"""
        return f"""
当前没有可用的 AI 模型，请按以下步骤配置：

【方式一：使用云端模型（推荐）】
1. 打开密钥配置文件: {SECRET_KEYS_FILE}
2. 在对应模型的 API Key 字段填入您的密钥
3. 支持的模型: DeepSeek、通义千问、智谱 GLM

【方式二：使用本地模型】
1. 安装 Ollama: https://ollama.com/
2. 拉取一个模型: `ollama pull llama3`
3. 启动 Ollama 服务: `ollama serve`

配置完成后请重启应用。
        """.strip()

    def _get_cloud_config_message(self) -> str:
        """获取云端配置提示消息"""
        return f"""
云端模型未配置，请配置 API Key：

配置文件位置: {SECRET_KEYS_FILE}

当前配置的提供商: {self._current_provider.value}

请在文件中填入对应模型的 API Key：
{{
  "{self._current_provider.value}_api_key": "your-api-key-here"
}}

获取 API Key 的地址：
- DeepSeek: https://platform.deepseek.com/
- 通义千问: https://help.aliyun.com/zh/model-studio/
- 智谱 GLM: https://open.bigmodel.cn/
        """.strip()

    def switch_provider(self, provider: ModelProvider):
        """切换模型提供商"""
        if self._current_provider != provider:
            self._current_provider = provider
            self._llm_client = None
            self._check_cloud_availability()
            self._init_client()

    def get_current_provider(self) -> ModelProvider:
        """获取当前提供商"""
        return self._current_provider

    def is_available(self) -> bool:
        """检查 LLM 是否可用"""
        return self._local_available or self._cloud_available

    def get_local_models(self) -> List[str]:
        """获取可用的本地模型列表"""
        return self._local_models

    def is_local_available(self) -> bool:
        """检查本地模型是否可用"""
        return self._local_available

    def is_cloud_available(self) -> bool:
        """检查云端模型是否可用"""
        return self._cloud_available

    def chat_with_fallback(self, messages: List[Dict], tools: List = None) -> Dict:
        """带降级的对话"""
        return self.chat(messages, tools)
