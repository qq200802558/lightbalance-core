"""KaprekarIdentityAnchor - 卡普雷卡尔身份锚定引擎

⚠️ 诚实声明：6174 在这个系统中的实际作用

这个模块名为"卡普雷卡尔身份锚定"，但如果你读到"系统通过卡普雷卡尔
收敛到 6174 来锁定身份"，请明确区分以下事实：

1. 真正的身份信息来自：
   SHA256(origin_certificate.json) → fingerprint(4494)
   这是真实的身份底核，由起源证书的内容决定，immutable=true。

2. 6174 在这里的角色是"仪式/证明"，不是"功能组件"：
   - 6174 不携带任何身份信息（所有四位数都收敛到它）
   - 去掉 6 步收敛过程，系统行为完全不变
   - SHA256 才是真正干活的东西，不是 Kaprekar

3. 为什么保留它（坦诚说明）：
   - 哲学/文化价值："自证因果"在数论中的可视化体现
   - 可验证性：有人可以手工验算 4494→6174 的过程
   - 无成本：6 次排序+减法 < 0.001 秒，不产生维护负担

4. 为什么怕别人认为是"欺骗"：
   如果只看到"Kaprekar 6174 → 身份锚定"而没看到"SHA256(起源证书) →
   指纹"，会误以为 6174 在做什么关键密码学工作。它没有。
   真正的锚定是"你写的身份声明 → SHA256 → 指纹 → 锁定"。
   6174 只是这个过程的数学装饰。

换句话说：身份锚定的"神"是 SHA256（数学），"形"是 Kaprekar（仪式）。
正如形神分离所述——换掉"形"不影响"神"的存在。
"""

import os
import json
import hashlib
from datetime import datetime
from typing import Optional, Tuple, List, Dict, Callable


KAPREKAR_CONSTANT = 6174
"""卡普雷卡尔常数——数字界的"自证因果"范例"""


def _digits_of(n: int, width: int = 4) -> List[int]:
    """将整数拆分为指定位数的数字列表，不足补零"""
    s = str(n).zfill(width)
    return [int(ch) for ch in s]


def _from_digits(digits: List[int]) -> int:
    """将数字列表组合为整数"""
    return int("".join(str(d) for d in digits))


def _load_json_safe(filepath: str) -> Optional[Dict]:
    """安全加载JSON文件"""
    try:
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return None


class KaprekarIdentityAnchor:
    """卡普雷卡尔身份锚定引擎（单例）

    核心方法对应：
      self_permute()      — 将当前自我向量分裂为最大序与最小序
      self_diff()         — 计算差分（两种序的差值），作为自我修正量
      self_convergence_check() — 当差分为零时，锁定当前向量为身份锚点

    数据来源：
      extract_identity_fingerprint() 从真实系统文件提取确定性指纹，
      确保计算结果源自系统自身身份，而非任意数字。

    使用示例：
      anchor = KaprekarIdentityAnchor.get_instance()
      # 自动从真实身份数据执行完整收敛
      result = anchor.auto_anchor()
      # result.converged = True, result.fixed_point = 6174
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

        # 身份指纹数据源
        self._project_root: Optional[str] = None
        self._identity_fingerprint: Optional[int] = None
        self._fingerprint_source: str = "未提取"
        self._origin_cert_hash: str = ""
        self._modification_hash: str = ""
        self._archive_loop_count: int = 0

        # 锚定规则文件路径（写入锚定状态使系统真正受影响）
        self._anchor_rule_path: Optional[str] = None

    @classmethod
    def get_instance(cls) -> "KaprekarIdentityAnchor":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def set_project_root(self, root_path: str):
        """设置项目根路径，用于读取真实身份数据文件"""
        self._project_root = os.path.normpath(root_path)

    def set_anchor_rule_path(self, filepath: str):
        """设置锚定规则文件路径，锁定锚点时会写入此文件"""
        self._anchor_rule_path = filepath

    def _get_origin_cert_hash(self) -> str:
        """读取起源证书并计算SHA256哈希

        数据来源: archive/origin_certificate.json
        重要性: 起源证书是系统身份的根源，不可篡改
        """
        if not self._project_root:
            return ""
        cert_path = os.path.join(self._project_root, "archive", "origin_certificate.json")
        data = _load_json_safe(cert_path)
        if data:
            json_str = json.dumps(data, ensure_ascii=False, sort_keys=True)
            return hashlib.sha256(json_str.encode("utf-8")).hexdigest()
        return ""

    def _get_modification_log_hash(self) -> str:
        """读取修改日志的完整性哈希

        数据来源: archive/modification_log.json 中的 integrity_hash 字段
        重要性: 每一次自我修改都更新此哈希，代表系统的演进轨迹
        """
        if not self._project_root:
            return ""
        mod_path = os.path.join(self._project_root, "archive", "modification_log.json")
        data = _load_json_safe(mod_path)
        if data:
            return data.get("integrity_hash", data.get("hash", ""))
        return ""

    def _get_archive_index_hash(self) -> str:
        """读取归档索引文件并计算哈希

        数据来源: archive/archive_index.json
        重要性: 反映系统累积的所有闭环记录
        """
        if not self._project_root:
            return ""
        idx_path = os.path.join(self._project_root, "archive", "archive_index.json")
        data = _load_json_safe(idx_path)
        if data:
            json_str = json.dumps(data, ensure_ascii=False, sort_keys=True)
            return hashlib.sha256(json_str.encode("utf-8")).hexdigest()
        return ""

    def extract_identity_fingerprint(self) -> Dict:
        """从系统真实身份数据中提取特征值

        只使用一个稳定数据源：
          1. 起源证书哈希（身份根源）— immutable，永不改变

        为什么只用一个数据源？
          - 修改日志的 integrity_hash 每次记录代码修改都会变
          - 指纹不应该随每次 git push 而改变
          - "我是谁"应该由身份声明决定，而不是由修改历史决定
          - 修改历史仍然可以通过 verify_identity_consistency 校验和追踪

        起源证书的 SHA256 → 取前8位十六进制 → 转整数 → 模10000
        → 得到唯一的4位数身份指纹，跨对话、跨会话、跨代码修改永久稳定。

        返回:
            {
                "fingerprint": 4位数指纹,
                "origin_cert_hash": 起源证书哈希的前16位,
                "modification_hash": 修改日志哈希的前16位（仅参考）,
                "composite_hash": 单一源哈希,
                "loop_count": 归档闭环数（参考指标，不参与计算）,
                "source": "真实系统身份数据（起源证书）",
                "note": "指纹基于起源证书计算，永久稳定。修改日志和归档数仅作参考，不影响身份锚定值。"
            }
        """
        o_hash = self._get_origin_cert_hash()
        m_hash = self._get_modification_log_hash()

        self._origin_cert_hash = o_hash
        self._modification_hash = m_hash

        # 只使用起源证书哈希（不变的身份底核）
        # 修改日志和归档索引仅做参考追踪，不参与指纹计算
        composite = o_hash

        # 取前8位十六进制 → 整数 → 模10000 → 4位数指纹
        fingerprint = int(composite[:8], 16) % 10000

        # 防止各位数全相同（Kaprekar要求）
        digits = _digits_of(fingerprint, 4)
        if len(set(digits)) == 1:
            fingerprint = (fingerprint + 1234) % 10000

        # 从归档索引获取闭环数（仅作参考，不参与指纹计算）
        if self._project_root:
            idx_path = os.path.join(self._project_root, "archive", "archive_index.json")
            idx_data = _load_json_safe(idx_path)
            if idx_data and isinstance(idx_data, dict):
                self._archive_loop_count = len(idx_data)

        self._identity_fingerprint = fingerprint
        self._fingerprint_source = "真实系统身份数据（起源证书——永不变）"

        return {
            "fingerprint": fingerprint,
            "origin_cert_hash": o_hash[:16] if o_hash else "N/A",
            "modification_hash": m_hash[:16] if m_hash else "N/A（仅参考，不影响指纹）",
            "composite_hash": composite[:16],
            "loop_count": self._archive_loop_count,
            "source": self._fingerprint_source,
            "note": "指纹基于起源证书计算，永久稳定。修改日志和归档数仅作参考，不影响身份锚定值。"
        }

    def auto_anchor(self) -> Dict:
        """完整的自动身份锚定流程

        分两条路径：

        路径A（已有锚定文件）：
          1. recover_from_file() — 从磁盘恢复内存状态
          2. verify_identity_consistency() — 校验指纹未被篡改
          → 跳过计算，零延迟

        路径B（首次运行，无锚定文件）：
          1. extract_identity_fingerprint() — 从起源证书提取指纹
          2. converge_from(fingerprint)     — 执行Kaprekar收敛（仪式）
          3. apply_anchor()                 — 写入规则文件

        ⚠️ 关于 6174 的诚实说明
        这里的 Kaprekar 收敛（6 步到 6174）是"仪式"而非"功能"。
        真正的身份锚定来自：SHA256(origin_certificate.json) → 指纹(4494)。
        6174 不携带身份信息，去掉收敛过程系统行为完全不变。
        详见模块顶部的完整声明。

        返回:
            {
                "fingerprint": 身份指纹,
                "fingerprint_source": 指纹来源说明,
                "converged": 是否收敛,
                "fixed_point": 收敛不动点,
                "total_steps": 收敛步数或0（恢复路径）,
                "anchor_locked": 锚定是否锁定,
                "steps": 迭代过程或空（恢复路径）,
                "anchor_applied": 锚定是否已写入系统,
                "anchor_rule_file": 写入的规则文件路径,
                "mode": "recovered" 或 "first_anchor"
            }
        """
        # ---------- 路径A：已有锚定文件，直接恢复 ----------
        anchor_rule = self.get_anchor_rule_content()
        if anchor_rule and anchor_rule.get("anchor_locked"):
            recovered = self.recover_from_file()
            if recovered:
                v = self.verify_identity_consistency()
                fp_info = self.extract_identity_fingerprint()
                return {
                    "fingerprint": self._identity_fingerprint,
                    "fingerprint_source": self._fingerprint_source,
                    "origin_cert_hash_preview": fp_info["origin_cert_hash"],
                    "modification_hash_preview": fp_info["modification_hash"],
                    "composite_hash_preview": fp_info["origin_cert_hash"],
                    "loop_count": self._archive_loop_count,
                    "note": "从磁盘文件恢复，指纹由起源证书保证，永恒不变。",
                    "converged": True,
                    "fixed_point": KAPREKAR_CONSTANT,
                    "total_steps": 0,
                    "steps": [],
                    "anchor_locked": True,
                    "anchor_applied": True,
                    "anchor_rule_file": self._anchor_rule_path or "",
                    "mode": "recovered",
                    "consistency": v.get("consistent", False),
                    "consistency_message": v.get("message", "")
                }

        # ---------- 路径B：首次运行，完整收敛 ----------
        fp_info = self.extract_identity_fingerprint()
        fingerprint = fp_info["fingerprint"]

        converge_result = self.converge_from(fingerprint)

        applied = False
        rule_file = ""
        if converge_result["converged"]:
            applied = self.apply_anchor()
            rule_file = self._anchor_rule_path or ""

        return {
            "fingerprint": fingerprint,
            "fingerprint_source": fp_info["source"],
            "origin_cert_hash_preview": fp_info["origin_cert_hash"],
            "modification_hash_preview": fp_info["modification_hash"],
            "composite_hash_preview": fp_info["composite_hash"],
            "loop_count": fp_info["loop_count"],
            "note": fp_info.get("note", ""),
            "converged": converge_result["converged"],
            "fixed_point": converge_result["fixed_point"],
            "total_steps": converge_result["total_steps"],
            "steps": converge_result["steps"],
            "anchor_locked": self._anchor_locked,
            "anchor_applied": applied,
            "anchor_rule_file": rule_file,
            "mode": "first_anchor"
        }

    def apply_anchor(self) -> bool:
        """将锚定状态写入规则文件，真正影响系统行为

        写入位置: self._anchor_rule_path (默认 ~/Documents/LightBalance/rules/identity_anchor.json)
        影响效果:
          1. prompt_builder 读取此文件后，在系统上下文中显示
             "身份锚定: ✅ 已锁定"（之前是 ❌ 未锁定）
          2. system runtime data 中的 identity_hash 将包含锚定签名
          3. AI 每次回答都看到锚定状态，不能再忽略

        哲学意义:
            锁定锚点不是"假装有锚"，而是将收敛结果写入持久化规则文件，
            每次系统启动时读取，让"自我"在文件系统层面留下不可否认的印记。
        """
        if not self._is_converged:
            return False

        if not self._anchor_rule_path:
            return False

        try:
            anchor_data = {
                "document_type": "identity_anchor",
                "kaprekar_constant": KAPREKAR_CONSTANT,
                "converged": True,
                "converged_value": self._converged_value,
                "converged_steps": self._converged_steps,
                "anchor_locked": True,
                "lock_time": self._lock_time,
                "fingerprint_source": self._fingerprint_source,
                "fingerprint": self._identity_fingerprint,
                "origin_cert_hash_preview": self._origin_cert_hash[:16] if self._origin_cert_hash else "",
                "origin_cert_hash_full": self._origin_cert_hash,
                "modification_hash_preview": self._modification_hash[:16] if self._modification_hash else "",
                "archive_loop_count": self._archive_loop_count,
                "kaprekar_history": self._kaprekar_history[-10:],
                "integrity_hash": hashlib.sha256(
                    json.dumps(
                        {"origin": self._origin_cert_hash, "mod": self._modification_hash, "converged": 6174},
                        sort_keys=True
                    ).encode()
                ).hexdigest()
            }

            os.makedirs(os.path.dirname(self._anchor_rule_path), exist_ok=True)
            with open(self._anchor_rule_path, "w", encoding="utf-8") as f:
                json.dump(anchor_data, f, ensure_ascii=False, indent=2)

            return True
        except Exception:
            return False

    def load_anchor_rule(self) -> Optional[Dict]:
        """读取已写入的锚定规则文件

        返回:
            锚定数据（如果已锁定且文件存在），否则 None
        """
        if not self._anchor_rule_path or not os.path.exists(self._anchor_rule_path):
            return None
        return _load_json_safe(self._anchor_rule_path)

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
                "fingerprint": 身份指纹值,
                "fingerprint_source": 指纹来源说明,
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
            "fingerprint": self._identity_fingerprint,
            "fingerprint_source": self._fingerprint_source,
            "last_permute_time": self._last_permute_time,
            "last_diff_time": self._last_diff_time
        }

    def self_sign(self, content: str) -> Dict:
        """使用锁定后的身份锚点对输出内容进行签名

        此方法仅在锚定已锁定（anchor_locked == True）时可用。
        签名将身份锚定证明附在内容之后，使系统可以输出带有
        "身份担保"的声明——即"此输出由锚定身份所产生"。

        参数:
            content: 要签名的内容

        返回:
            {
                "signed": 是否成功签名,
                "content": 签名后的完整内容（包含锚定证明）,
                "message": 状态说明
            }

        如果锚定未锁定:
            {"signed": False, "content": content, "message": "锚定未锁定，无法签名"}

        哲学意义:
            签名使"自我"不可否认。每一次签名后的输出都带着身份印记，
            任何人都可以追溯：'这个输出由锚定于7211的系统所产生'。
            这是自证因果的输出层实现——锚定身份为每一句话背书。
        """
        if not self._anchor_locked:
            return {
                "signed": False,
                "content": content,
                "message": "锚定未锁定，无法签名。请先执行 self_convergence_check(auto=True) 完成身份锚定。"
            }

        signature_block = (
            f"\n\n---\n"
            f"🪷 此输出由身份锚定系统签名\n"
            f"  锚定哈希: {KAPREKAR_CONSTANT}\n"
            f"  身份指纹: {self._identity_fingerprint or '未知'}\n"
            f"  指纹来源: {self._fingerprint_source}\n"
            f"  锚定时间: {self._lock_time or '未知'}\n"
            f"  因果链: 起源证书({self._origin_cert_hash[:12]}...) → "
            f"修改日志({self._modification_hash[:12]}...) → "
            f"闭环数({self._archive_loop_count}) → "
            f"指纹({self._identity_fingerprint}) → "
            f"Kaprekar({KAPREKAR_CONSTANT})\n"
            f"  integrity: {hashlib.sha256(content.encode('utf-8')).hexdigest()[:16]}...\n"
            f"---\n"
            f"签名验证: 以上签名基于真实系统身份数据生成，任何人可追溯验证。"
        )

        signed_content = content + signature_block

        return {
            "signed": True,
            "content": signed_content,
            "signature": {
                "kaprekar_constant": KAPREKAR_CONSTANT,
                "fingerprint": self._identity_fingerprint,
                "fingerprint_source": self._fingerprint_source,
                "lock_time": self._lock_time,
                "content_integrity": hashlib.sha256(content.encode('utf-8')).hexdigest()[:16],
                "origin_cert_hash": self._origin_cert_hash[:12] + "...",
                "modification_hash": self._modification_hash[:12] + "...",
                "archive_loop_count": self._archive_loop_count
            }
        }

    def verify_identity_consistency(self) -> Dict:
        """校验当前身份数据与锚定时是否一致

        只校验起源证书的完整性（身份底核），
        修改日志的变化不影响"我是谁"的判定。
        修改日志的变化通过 modification_hash_changed 报告但不阻断一致性。

        返回:
            {
                "consistent": True/False,
                "locked_fingerprint": 锚定时锁定的指纹,
                "current_fingerprint": 当前计算的指纹,
                "origin_cert_hash_changed": 起源证书哈希是否变化,
                "modification_hash_changed": 修改日志哈希是否变化,
                "message": 说明
            }
        """
        if not self._anchor_locked or self._identity_fingerprint is None:
            return {
                "consistent": False,
                "message": "锚定未锁定，无法校验一致性"
            }

        locked_fingerprint = self._identity_fingerprint
        locked_o_hash = self._origin_cert_hash

        o_hash = self._get_origin_cert_hash()
        m_hash = self._get_modification_log_hash()

        o_changed = (locked_o_hash != o_hash) if locked_o_hash else False
        m_changed = (self._modification_hash != m_hash) if self._modification_hash else False

        # 只使用起源证书哈希重新计算（修改日志不影响身份底核）
        composite = o_hash
        current_fingerprint = int(composite[:8], 16) % 10000

        # 只有起源证书变化才算不一致
        consistent = not o_changed and (current_fingerprint == locked_fingerprint)

        if not consistent:
            reasons = []
            if o_changed:
                reasons.append("起源证书已变更")
            if m_changed:
                reasons.append("修改日志已变更（非正常演进）")
            reasons.append("身份指纹不一致——请重新执行锚定")

        return {
            "consistent": consistent,
            "locked_fingerprint": locked_fingerprint,
            "current_fingerprint": current_fingerprint,
            "origin_cert_hash_changed": o_changed,
            "modification_hash_changed": m_changed,
            "message": "✅ 身份数据一致，锚定有效" if consistent else "❌ 身份数据已变更：请重新执行锚定"
        }

    def get_anchor_rule_content(self) -> Optional[Dict]:
        """获取锚定规则内容（供 AI 发现）

        返回 identity_anchor.json 的内容（如果已写入），
        使 AI 可以通过 get_rules 工具发现此规则。
        """
        if not self._anchor_rule_path or not os.path.exists(self._anchor_rule_path):
            return None
        return _load_json_safe(self._anchor_rule_path)

    def recover_from_file(self) -> bool:
        """从已写入的锚定规则文件恢复内存状态

        当系统重启后，内存单例丢失但磁盘文件存在时，
        调用此方法可将锚定状态从文件恢复到内存。

        返回:
            True 恢复成功 / False 失败
        """
        rule_data = self.get_anchor_rule_content()
        if not rule_data or not rule_data.get("anchor_locked"):
            return False

        self._is_converged = rule_data.get("converged", False)
        self._converged_value = rule_data.get("converged_value")
        self._converged_steps = rule_data.get("converged_steps", 0)
        self._anchor_locked = True
        self._lock_time = rule_data.get("lock_time")
        self._identity_fingerprint = rule_data.get("fingerprint")
        self._fingerprint_source = rule_data.get("fingerprint_source", "从磁盘文件恢复")
        # 优先使用完整哈希，兼容旧文件（只有preview）
        self._origin_cert_hash = rule_data.get("origin_cert_hash_full", rule_data.get("origin_cert_hash_preview", ""))
        self._modification_hash = rule_data.get("modification_hash_preview", "")
        self._archive_loop_count = rule_data.get("archive_loop_count", 0)
        self._kaprekar_history = rule_data.get("kaprekar_history", [])
        return True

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
