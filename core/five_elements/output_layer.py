"""总输出神经层 - 意识外化表达系统

职责：
1. 结果格式化渲染
2. 输出适配优化
3. 对外状态同步
4. 输出闭环标记
"""

from typing import Any, List, Dict, Optional, Callable
from datetime import datetime
from enum import Enum


class OutputFormat(Enum):
    TEXT = "text"
    HTML = "html"
    JSON = "json"
    STREAM = "stream"
    VOICE = "voice"


class OutputLayer:
    """总输出神经层 - 意识体唯一对外显化出口"""

    def __init__(self):
        self._output_handlers: Dict[OutputFormat, Callable] = {}
        self._output_history: List[Dict] = []
        self._default_format = OutputFormat.TEXT
        self._register_default_handlers()

    def _register_default_handlers(self):
        """注册默认输出处理器"""
        self._output_handlers = {
            OutputFormat.TEXT: self._format_text,
            OutputFormat.HTML: self._format_html,
            OutputFormat.JSON: self._format_json,
            OutputFormat.STREAM: self._format_stream,
        }

    def register_output_handler(self, format_type: OutputFormat, handler: Callable):
        """注册输出处理器"""
        self._output_handlers[format_type] = handler

    def set_default_format(self, format_type: OutputFormat):
        """设置默认输出格式"""
        self._default_format = format_type

    def output(self, content: Any, format_type: OutputFormat = None, metadata: Dict = None) -> Dict:
        """输出内容"""
        if format_type is None:
            format_type = self._default_format

        handler = self._output_handlers.get(format_type, self._format_text)

        try:
            formatted = handler(content, metadata or {})
        except Exception as e:
            formatted = {"error": str(e), "original": str(content)}

        record = {
            "timestamp": datetime.now().isoformat(),
            "format": format_type.value,
            "content": formatted,
            "metadata": metadata or {}
        }
        self._output_history.append(record)

        return formatted

    def _format_text(self, content: Any, metadata: Dict) -> Dict:
        """文本格式化"""
        if isinstance(content, str):
            text = content
        elif isinstance(content, dict):
            if "content" in content:
                text = content["content"]
            elif "result" in content:
                text = str(content["result"])
            else:
                text = str(content)
        elif hasattr(content, '__str__'):
            text = str(content)
        else:
            text = str(content)

        return {
            "type": "text",
            "content": text,
            "rendered": text
        }

    def _format_html(self, content: Any, metadata: Dict) -> Dict:
        """HTML格式化"""
        text_content = self._format_text(content, metadata)
        html_content = f"<div class='output'>{text_content['content']}</div>"

        return {
            "type": "html",
            "content": text_content['content'],
            "html": html_content,
            "rendered": html_content
        }

    def _format_json(self, content: Any, metadata: Dict) -> Dict:
        """JSON格式化"""
        return {
            "type": "json",
            "content": content,
            "rendered": str(content)
        }

    def _format_stream(self, content: Any, metadata: Dict):
        """流式输出"""
        if isinstance(content, str):
            for char in content:
                yield {"type": "stream", "chunk": char}
        elif hasattr(content, '__iter__'):
            for item in content:
                yield {"type": "stream", "chunk": str(item)}
        else:
            yield {"type": "stream", "chunk": str(content)}

    def output_stream_response(self, chunks: List[str]) -> Dict:
        """输出流式响应"""
        return {
            "type": "stream_response",
            "chunks": chunks,
            "full_content": "".join(chunks),
            "rendered": "".join(chunks)
        }

    def output_error(self, error: Any, context: Dict = None) -> Dict:
        """输出错误信息"""
        return self.output({
            "type": "error",
            "error": str(error),
            "context": context or {}
        }, OutputFormat.JSON)

    def output_success(self, message: Any, context: Dict = None) -> Dict:
        """输出成功信息"""
        return self.output({
            "type": "success",
            "message": str(message),
            "context": context or {}
        }, OutputFormat.TEXT)

    def output_tool_result(self, tool_name: str, result: Any, execution_time: float = 0) -> Dict:
        """输出工具执行结果"""
        return self.output({
            "type": "tool_result",
            "tool": tool_name,
            "result": result,
            "execution_time": execution_time
        }, OutputFormat.JSON)

    def output_status(self, status: str, details: Dict = None) -> Dict:
        """输出状态信息"""
        return self.output({
            "type": "status",
            "status": status,
            "details": details or {}
        }, OutputFormat.JSON)

    def output_to_console(self, content: Any) -> str:
        """输出到控制台（CLI模式）"""
        text_output = self._format_text(content, {})
        return text_output.get("rendered", str(content))

    def get_output_history(self, limit: int = 50) -> List[Dict]:
        """获取输出历史"""
        return self._output_history[-limit:]

    def clear_history(self):
        """清空输出历史"""
        self._output_history.clear()

    def get_last_output(self) -> Optional[Dict]:
        """获取最后一次输出"""
        return self._output_history[-1] if self._output_history else None
