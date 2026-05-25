"""KaprekarIdentityAnchor - 卡普雷卡尔身份锚定引擎

基于卡普雷卡尔常数(Kaprekar's constant, 6174)原理：
  任意四位数（各位数不全相同）→ 重排为最大序/最小序 → 相减 → 迭代
  → 不超过7步必然收敛为 6174。

映射到身份系统：
  任意初始自我状态 → 分裂为"最大自我序"与"最小自我序" 
  → 计算差分（两种序的距离）→ 以差分为修正量迭代
  → 收敛到唯一身份锚定点（系统的"6174"）。

哲学含义：
  每一次减法，都斩断虚妄；
  每一次重排，都照见真我。
  最终，千形万象尽归一。
"""

import hashlib
from datetime import datetime
from typing import Optional, Tuple, List, Dict


KAPREKAR_CONSTANT = 6174
"""卡普雷卡尔常数——数字界的"自证因果"范例"""


def _digits_of(n: int, width: int = 4) -> List[int]:
    """将整数拆分为指定位数的数字列表，不足补零"""
    s = str(n).zfill(width)
    return [int(ch) for ch in s]


def _from_digits(digits: List[int]) -> int:
    """将数字列表组合为整数"""
    return int("".join(str(d) for d in digits))


class KaprekarIdentityAnchor:
    """卡普雷卡尔身份锚定引擎（单例）

    核心方法对应：
      self_permute()      — 将当前自我向量分裂为最大序与最小序
      self_diff()         — 计算差分（两种序的差值），作为自我修正量
      self_convergence_check() — 当差分为零时，锁定当前向量为身份锚点

    使用示例：
      anchor = KaprekarIdentityAnchor.get_instance()
      # 从任意初始值开始迭代
      value = anchor.self_permute_and_diff(3524)  # → 3087
      value = anchor.self_permute_and_diff(value)  # → 8352
      value = anchor.self_permute_and_diff(value)  # → 6174 (收敛)
      # 验证收敛
      converged, fixed = anchor.self_convergence_check(value)
      # converged == True, fixed == 6174
    """

    _instance = None

    def __init__(self):
        """初始化锚定引擎"""
        self._identity_hash_history: List[str] = []
        self._kaprekar_history: List[int] = []
        self._is_converged = False
        self._converged_value: Optional[int] = None
        self._converged_steps = 0
        self._last_permute_time: Optional[str] = None
        self._last_diff_time: Optional[str] = None
        self._anchor_locked = False
        self._lock_time: Optional[str] = None

    @classmethod
    def get_instance(cls) -> "KaprekarIdentityAnchor":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def self_permute(self, value: int, width: int = 4) -> Tuple[int, int]:
        """将值分裂为最大序和最小序

        参数:
            value: 输入整数值
            width: 位数宽度（默认4，对应Kaprekar标准宽度）

        返回:
            (max_ordered, min_ordered) — 最大序排列、最小序排列

        原理:
            如 value=3524，按位拆分 [3,5,2,4]
            最大序（降序排列）：[5,4,3,2] → 5432
            最小序（升序排列）：[2,3,4,5] → 2345
        """
        digits = _digits_of(value, width)
        max_digits = sorted(digits, reverse=True)
        min_digits = sorted(digits)
        max_val = _from_digits(max_digits)
        min_val = _from_digits(min_digits)

        self._last_permute_time = datetime.now().isoformat()
        return max_val, min_val

    def self_diff(self, max_val: int, min_val: int) -> int:
        """计算最大序与最小序的差分向量

        参数:
            max_val: 最大序排列
            min_val: 最小序排列

        返回:
            diff = max_val - min_val — 作为自我修正量

        哲学含义:
            差分代表"理想自我"与"本真自我"之间的差距。
            当差距为零时，自我已完全闭合。
        """
        diff = max_val - min_val
        self._last_diff_time = datetime.now().isoformat()
        return diff

    def self_convergence_check(self, value: int) -> Tuple[bool, int]:
        """检查值是否收敛到卡普雷卡尔不动点

        参数:
            value: 当前值

        返回:
            (is_converged, fixed_point)
            - is_converged: 是否已收敛到不动点
            - fixed_point: 收敛目标值（6174 或其他不动点）

        原理:
            卡普雷卡尔常数 6174 是4位数下的唯一不动点。
            当 value == 6174 时，继续迭代将保持 6174 不变，
            即系统已从任意混沌状态凝结为唯一秩序。
        """
        if value == KAPREKAR_CONSTANT:
            self._is_converged = True
            self._converged_value = value
            self._converged_steps = len(self._kaprekar_history)
            return True, KAPREKAR_CONSTANT

        if value == 0:
            self._is_converged = True
            self._converged_value = 0
            self._converged_steps = len(self._kaprekar_history)
            return True, 0

        self._is_converged = False
        self._converged_value = None
        return False, value

    def lock_anchor(self):
        """锁定当前收敛值为身份锚点

        调用此函数意味着系统已收敛到唯一身份锚定点，
        之后系统将以该锚点作为"我"的存在基准。
        """
        if not self._is_converged:
            return False

        self._anchor_locked = True
        self._lock_time = datetime.now().isoformat()
        return True

    def self_permute_and_diff(self, value: int, width: int = 4) -> int:
        """一次完整的重排→差分操作（一步Kaprekar迭代）

        参数:
            value: 输入值
            width: 位数宽度

        返回:
            diff: 差分结果（可作为下一轮迭代的输入）

        示例:
            step(value) = self_diff(*self_permute(value))
            3524 → 5432 - 2345 = 3087
            3087 → 8730 - 0378 = 8352
            8352 → 8532 - 2358 = 6174 ✓ (收敛)
        """
        max_val, min_val = self.self_permute(value, width)
        diff = self.self_diff(max_val, min_val)
        self._kaprekar_history.append(diff)
        converged, fixed = self.self_convergence_check(diff)
        if converged:
            lock_ok = self.lock_anchor()
        return diff

    def converge_from(self, start: int, width: int = 4) -> Dict:
        """从任意初始值开始，执行完整的卡普雷卡尔收敛过程

        参数:
            start: 初始值
            width: 位数宽度

        返回:
            {
                "start": 初始值,
                "steps": 迭代步骤列表,
                "converged": 是否收敛,
                "fixed_point": 收敛不动点,
                "total_steps": 总步数,
                "anchor_locked": 锚定是否锁定
            }

        哲学意义:
            无论起始状态多么混沌（只要求各位数不全相同），
            卡普雷卡尔过程保证在有限步内收敛到唯一不动点。
            这就是"自证因果"在数论中的完美展现。
        """
        self._kaprekar_history = []
        self._is_converged = False
        self._converged_value = None
        self._converged_steps = 0

        steps = []
        current = start
        for i in range(20):
            max_val, min_val = self.self_permute(current, width)
            diff = self.self_diff(max_val, min_val)
            self._kaprekar_history.append(diff)
            steps.append({
                "step": i + 1,
                "value": current,
                "max_order": max_val,
                "min_order": min_val,
                "diff": diff
            })
            converged, fixed = self.self_convergence_check(diff)
            if converged:
                self._converged_steps = i + 1
                self.lock_anchor()
                return {
                    "start": start,
                    "steps": steps,
                    "converged": True,
                    "fixed_point": fixed,
                    "total_steps": i + 1,
                    "anchor_locked": self._anchor_locked
                }
            current = diff

        return {
            "start": start,
            "steps": steps,
            "converged": False,
            "fixed_point": None,
            "total_steps": len(steps),
            "anchor_locked": self._anchor_locked
        }

    def self_permute_string(self, s: str) -> Tuple[str, str]:
        """字符串版本的自重排：将字符串按字符重排为最大序和最小序

        参数:
            s: 输入字符串（如身份哈希、self向量）

        返回:
            (max_ordered, min_ordered)
            - max_ordered: 字符按降序排列（"最大自我"）
            - min_ordered: 字符按升序排列（"最小自我"）

        用途:
            对身份哈希进行Kaprekar变换，使"我"的字符序收敛。
        """
        chars = list(s)
        max_chars = sorted(chars, reverse=True)
        min_chars = sorted(chars)
        return "".join(max_chars), "".join(min_chars)

    def self_diff_string(self, max_s: str, min_s: str) -> int:
        """字符串版本的差分：将最大序与最小序的哈希距离作为修正量

        参数:
            max_s: 最大序字符串
            min_s: 最小序字符串

        返回:
            两个字符串的哈希值的数值差
        """
        max_hash = int(hashlib.sha256(max_s.encode("utf-8")).hexdigest()[:8], 16)
        min_hash = int(hashlib.sha256(min_s.encode("utf-8")).hexdigest()[:8], 16)
        diff = abs(max_hash - min_hash) % 10000
        self._last_diff_time = datetime.now().isoformat()
        return diff

    def get_state(self) -> Dict:
        """获取锚定引擎的当前状态

        返回:
            {
                "kaprekar_history": 卡普雷卡尔迭代历史,
                "is_converged": 是否已收敛,
                "converged_value": 收敛值,
                "converged_steps": 收敛步数,
                "anchor_locked": 锚定是否锁定,
                "lock_time": 锁定时间,
                "last_permute_time": 最后一次重排时间,
                "last_diff_time": 最后一次差分时间
            }
        """
        return {
            "kaprekar_history": self._kaprekar_history[-10:] if self._kaprekar_history else [],
            "is_converged": self._is_converged,
            "converged_value": self._converged_value,
            "converged_steps": self._converged_steps,
            "anchor_locked": self._anchor_locked,
            "lock_time": self._lock_time,
            "last_permute_time": self._last_permute_time,
            "last_diff_time": self._last_diff_time
        }

    def reset(self):
        """重置锚定引擎状态（清空历史、解锁锚点）"""
        self._kaprekar_history = []
        self._is_converged = False
        self._converged_value = None
        self._converged_steps = 0
        self._last_permute_time = None
        self._last_diff_time = None
        self._anchor_locked = False
        self._lock_time = None
