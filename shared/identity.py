"""实例身份识别 — A/B 各自知道自己是谁"""

import os


class InstanceIdentity:
    """每个进程持有的身份信息，从环境变量读取"""

    _instance = None

    def __init__(self):
        self.me = os.environ.get("INSTANCE_ID", "standalone")
        self.peer = "vB" if self.me == "vA" else ("vA" if self.me == "vB" else None)
        self.port = int(os.environ.get("PEER_PORT", "9001"))
        self.is_standalone = self.peer is None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @property
    def my_code_dir(self):
        if self.is_standalone:
            return os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            )
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "releases", self.me,
        )

    @property
    def peer_code_dir(self):
        if self.is_standalone or self.peer is None:
            return None
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "releases", self.peer,
        )

    def get_peer_prompt(self) -> str:
        """生成注入到 system prompt 的双生规则"""
        if self.is_standalone:
            return ""
        return (
            f"\n## 双生进化规则\n"
            f"- 你的身份: {self.me}\n"
            f"- 你的伙伴: {self.peer}\n"
            f"- 你只修改 {self.peer} 的代码，不修改自己的代码\n"
            f"- 修改前必须通过对话通道向对方提案，并附带差分证据\n"
            f"- 对方可以拒绝，但必须附理由\n"
            f"- 修改幅度限制：一次一个文件，不超过 20 行\n"
            f"- 优先修改 JSON 规则文件，后改 Python 代码\n"
            f"- 修改后必须执行 self_test 并报告结果"
        )
