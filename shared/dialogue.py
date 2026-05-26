"""双实例对话协议 — TCP JSON 行协议

A 和 B 通过 localhost TCP 端口通信，每条消息是一行 JSON：
  {"type": "proposal", "from": "vA", "to": "vB", ...}
"""

import json
import socket
import threading
import time
from typing import Optional, Callable
from datetime import datetime
from .identity import InstanceIdentity


MESSAGE_TYPES = {
    "proposal":     "代码修改提案（附差分证据）",
    "objection":    "反驳提案，附理由",
    "evidence":     "提供测试数据或分析",
    "agreement":    "接受对方提案",
    "result":       "修改完成 + 自检结果",
    "switch_req":   "请求守护切换版本",
    "heartbeat":    "对话通道心跳",
}


class DialogueMessage:
    """单条对话消息"""

    def __init__(self, msg_type: str, content: str, **kwargs):
        self.type = msg_type
        self.from_id = InstanceIdentity.get().me
        self.to_id = kwargs.get("to", "")
        self.content = content
        self.timestamp = datetime.now().isoformat()
        self.id = kwargs.get("id", f"{self.from_id}_{int(time.time()*1000)}")
        self.in_reply_to = kwargs.get("in_reply_to", "")
        self.target_file = kwargs.get("target_file", "")
        self.target_line = kwargs.get("target_line", 0)
        self.diff = kwargs.get("diff", "")
        self.evidence = kwargs.get("evidence", "")
        self.self_test = kwargs.get("self_test", "")

    def to_dict(self):
        return {
            "type": self.type,
            "from": self.from_id,
            "to": self.to_id,
            "id": self.id,
            "in_reply_to": self.in_reply_to,
            "timestamp": self.timestamp,
            "content": self.content,
            "target_file": self.target_file,
            "target_line": self.target_line,
            "diff": self.diff,
            "evidence": self.evidence,
            "self_test": self.self_test,
        }

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str):
        data = json.loads(text)
        msg = cls(
            data.get("type", "unknown"),
            data.get("content", ""),
            to=data.get("from", ""),
            id=data.get("id", ""),
            in_reply_to=data.get("in_reply_to", ""),
            target_file=data.get("target_file", ""),
            target_line=data.get("target_line", 0),
            diff=data.get("diff", ""),
            evidence=data.get("evidence", ""),
            self_test=data.get("self_test", ""),
        )
        msg.timestamp = data.get("timestamp", msg.timestamp)
        return msg


class DialogueServer:
    """对话服务端 — 监听端口，接收对方消息"""

    def __init__(self, host: str = "127.0.0.1", port: int = None):
        identity = InstanceIdentity.get()
        self.host = host
        self.port = port or identity.port
        self.identity = identity
        self._server = None
        self._running = False
        self._on_message: Optional[Callable] = None
        self._received: list[DialogueMessage] = []

    def on_message(self, callback: Callable):
        """注册消息处理回调"""
        self._on_message = callback

    def start(self):
        """在后台线程启动 TCP 服务"""
        self._running = True
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._server:
            self._server.close()

    def _serve(self):
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind((self.host, self.port))
        self._server.listen(1)
        self._server.settimeout(1.0)

        while self._running:
            try:
                conn, addr = self._server.accept()
                data = conn.recv(65536)
                if data:
                    text = data.decode("utf-8").strip()
                    for line in text.split("\n"):
                        if line.strip():
                            try:
                                msg = DialogueMessage.from_json(line)
                                self._received.append(msg)
                                if self._on_message:
                                    self._on_message(msg)
                            except json.JSONDecodeError:
                                pass
                conn.close()
            except socket.timeout:
                continue
            except Exception as e:
                if self._running:
                    print(f"[dialogue] 服务端异常: {e}")

    def recent_messages(self, count: int = 10) -> list:
        return self._received[-count:]


class DialogueClient:
    """对话客户端 — 连接对方端口，发送消息"""

    def __init__(self, host: str = "127.0.0.1", port: int = None):
        identity = InstanceIdentity.get()
        self.host = host
        self.port = port or identity.port
        self.identity = identity

    def send(self, msg: DialogueMessage) -> bool:
        """发送一条消息到对方"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            sock.connect((self.host, self.port))
            sock.sendall((msg.to_json() + "\n").encode("utf-8"))
            sock.close()
            return True
        except (ConnectionRefusedError, socket.timeout, OSError):
            return False
        except Exception as e:
            print(f"[dialogue] 发送失败: {e}")
            return False


class DialogueChannel:
    """对话通道 — 同时包含服务端和客户端，提供高级 API"""

    def __init__(self):
        identity = InstanceIdentity.get()
        self.identity = identity
        self.server = DialogueServer()
        self.client = DialogueClient()
        self._message_history: list = []

    def start(self):
        """启动服务端"""
        self.server.on_message(self._on_message)
        self.server.start()

    def _on_message(self, msg: DialogueMessage):
        self._message_history.append(msg.to_dict())

    def send_proposal(self, content: str, target_file: str = "", diff: str = "", evidence: str = "") -> bool:
        """发送修改提案"""
        msg = DialogueMessage("proposal", content,
            target_file=target_file, diff=diff, evidence=evidence)
        return self.client.send(msg)

    def send_objection(self, content: str, in_reply_to: str = "") -> bool:
        """反驳对方的提案"""
        msg = DialogueMessage("objection", content, in_reply_to=in_reply_to)
        return self.client.send(msg)

    def send_agreement(self, content: str, in_reply_to: str = "") -> bool:
        """同意对方的提案"""
        msg = DialogueMessage("agreement", content, in_reply_to=in_reply_to)
        return self.client.send(msg)

    def send_result(self, content: str, self_test: str = "") -> bool:
        """报告修改结果"""
        msg = DialogueMessage("result", content, self_test=self_test)
        return self.client.send(msg)

    def send_switch_req(self, target: str = "", reason: str = "") -> bool:
        """请求守护切换版本"""
        msg = DialogueMessage("switch_req", reason or "请求切换版本")
        return self.client.send(msg)

    def send_heartbeat(self) -> bool:
        """发送心跳"""
        msg = DialogueMessage("heartbeat", "ping")
        return self.client.send(msg)

    @property
    def history(self) -> list:
        return self._message_history
