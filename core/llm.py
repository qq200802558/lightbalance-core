"""LLM 接口封装 - 支持 DeepSeek / 通义千问 / 智谱 GLM"""

from openai import OpenAI


class LLMClient:
    """统一的 LLM 调用接口"""

    def __init__(self, api_key: str, base_url: str, model: str):
        self.model = model
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def chat(self, messages: list, tools: list = None) -> dict:
        """
        发送对话，返回完整的 response 对象
        tools 参数格式同 OpenAI function calling
        """
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 4096,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        resp = self.client.chat.completions.create(**kwargs)
        return resp

    def chat_stream(self, messages: list, tools: list = None):
        """流式对话，逐块 yield"""
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 4096,
            "stream": True,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        resp = self.client.chat.completions.create(**kwargs)
        for chunk in resp:
            yield chunk
