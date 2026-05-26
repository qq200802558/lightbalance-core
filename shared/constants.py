"""轻衡系统不可变常量 — 7 条永不违反法则 + 路径常量"""

import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── 7 条不可变法则 ──────────────────────────────────

IMMUTABLE_LAWS = {
    "never_exec": "永不调用 exec() / eval() 执行动态代码字符串",
    "never_self_modify": "实例不修改自己的代码文件，只修改对方",
    "failover_first": "修改失败优先回滚，不尝试模糊修复",
    "always_self_test": "所有修改必须附带 self_test，未通过不回滚",
    "amplitude_limit": "单次修改不超过一个文件中的 20 连续行",
    "offline_first": "修改提案必须先离线生成，再投递对话通道",
    "guardian_final": "守护程序一旦稳定永不修改，系统崩溃则交出控制权给守护",
}


# ── 系统路径 ──────────────────────────────────────

def get_data_path(*parts: str) -> str:
    return os.path.join(PROJECT_ROOT, "data", *parts)


def get_release_path(version: str, *parts: str) -> str:
    return os.path.join(PROJECT_ROOT, "releases", version, *parts)


# ── 身份验证 — 卡普雷卡尔仪式 (6174) ──────────────────

KAPREKAR_CONSTANT = 6174


def kaprekar_routine(n: int) -> int:
    """卡普雷卡尔迭代例程 → 验证是否收敛到 6174"""
    def step(x: int):
        s = str(x).zfill(4)
        a = int("".join(sorted(s, reverse=True)))
        b = int("".join(sorted(s)))
        return a - b
    seen = set()
    while n != KAPREKAR_CONSTANT:
        n = step(n)
        if n in seen:
            return n
        seen.add(n)
    return KAPREKAR_CONSTANT
