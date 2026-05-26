import os
import json
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 所有合法的拼音音节（用于智能分割）
VALID_PINYIN = set()
_dict = None  # lazy load
_phrase_dict = None  # lazy load
_shorthand_dict = None  # lazy load

# 模糊音规则：每一对互相等价
FUZZY_RULES = [
    ("zh", "z"),
    ("ch", "c"),
    ("sh", "s"),
    ("ang", "an"),
    ("eng", "en"),
    ("ing", "in"),
    ("iang", "ian"),
    ("uang", "uan"),
]


def _get_fuzzy_variants(pinyin: str) -> list[str]:
    """生成输入拼音的所有模糊音变体，只返回词库中存在的有效拼音"""
    results = {pinyin}
    for a, b in FUZZY_RULES:
        new_results = set(results)
        for r in results:
            if a in r:
                new_results.add(r.replace(a, b, 1))
            if b in r:
                new_results.add(r.replace(b, a, 1))
        results = new_results
    _load_dict()
    return sorted(results & VALID_PINYIN, key=lambda x: (len(x), x), reverse=True)


def get_fuzzy_candidates(pinyin: str, max_count: int = 50) -> list[tuple[str, str, int]]:
    """模糊查询：从所有变体中收集候选字，按频率去重排序"""
    variants = _get_fuzzy_variants(pinyin)
    seen = set()
    merged = []
    for v in variants:
        items = lookup(v)
        items.sort(key=lambda x: x["f"], reverse=True)
        for item in items:
            if item["c"] not in seen:
                seen.add(item["c"])
                merged.append((item["c"], v, item["f"]))
    merged.sort(key=lambda x: x[2], reverse=True)
    return merged[:max_count]


def _load_dict():
    global _dict, VALID_PINYIN
    if _dict is not None:
        return _dict
    path = os.path.join(os.path.dirname(__file__), "data", "pinyin_dict.json")
    with open(path, "r", encoding="utf-8") as f:
        _dict = json.load(f)
    VALID_PINYIN = set(_dict.keys())
    return _dict


def lookup(pinyin: str) -> list[dict]:
    data = _load_dict()
    return data.get(pinyin, [])


def get_candidates(pinyin: str, max_count: int = 6) -> list[tuple[str, str, int]]:
    items = lookup(pinyin)
    items.sort(key=lambda x: x["f"], reverse=True)
    result = []
    for item in items[:max_count]:
        result.append((item["c"], pinyin, item["f"]))
    return result


def _load_phrase_dict():
    global _phrase_dict
    if _phrase_dict is not None:
        return _phrase_dict
    path = os.path.join(os.path.dirname(__file__), "data", "phrase_dict.json")
    with open(path, "r", encoding="utf-8") as f:
        _phrase_dict = json.load(f)
    return _phrase_dict


def get_phrase_candidates(compound_pinyin: str, max_count: int = 10) -> list[tuple[str, str, int]]:
    data = _load_phrase_dict()
    items = data.get(compound_pinyin, [])
    items.sort(key=lambda x: x["f"], reverse=True)
    result = []
    for item in items[:max_count]:
        result.append((item["c"], compound_pinyin, item["f"]))
    return result


def _build_shorthand_dict():
    global _shorthand_dict
    if _shorthand_dict is not None:
        return _shorthand_dict
    _shorthand_dict = {}
    data = _load_phrase_dict()
    for compound_pinyin, entries in data.items():
        syllables = _segment_single(compound_pinyin)
        if len(syllables) < 2:
            continue
        abbr = "".join(s[0] for s in syllables)
        if abbr not in _shorthand_dict:
            _shorthand_dict[abbr] = []
        _shorthand_dict[abbr].extend(entries)
    for k in _shorthand_dict:
        seen = {}
        for item in _shorthand_dict[k]:
            if item["c"] in seen:
                seen[item["c"]] = max(seen[item["c"]], item["f"])
            else:
                seen[item["c"]] = item["f"]
        _shorthand_dict[k] = [{"c": c, "f": f} for c, f in sorted(seen.items(), key=lambda x: -x[1])]
    return _shorthand_dict


def get_shorthand_candidates(abbr: str, max_count: int = 10) -> list[tuple[str, str, int]]:
    data = _build_shorthand_dict()
    items = data.get(abbr, [])
    items.sort(key=lambda x: x["f"], reverse=True)
    result = []
    for item in items[:max_count]:
        result.append((item["c"], abbr, item["f"]))
    return result


def get_initial_candidates(initial: str, max_count: int = 50) -> list[tuple[str, str, int]]:
    """单字母首字母查询：列出所有以该字母开头的拼音候选字"""
    _load_dict()
    merged = []
    seen = set()
    for py in sorted(_dict.keys()):
        if py.startswith(initial):
            items = lookup(py)
            items.sort(key=lambda x: x["f"], reverse=True)
            for item in items:
                if item["c"] not in seen:
                    seen.add(item["c"])
                    merged.append((item["c"], py, item["f"]))
    merged.sort(key=lambda x: x[2], reverse=True)
    return merged[:max_count]


PINYIN_TONES = {
    "ā": "a1", "á": "a2", "ǎ": "a3", "à": "a4",
    "ē": "e1", "é": "e2", "ě": "e3", "è": "e4",
    "ī": "i1", "í": "i2", "ǐ": "i3", "ì": "i4",
    "ō": "o1", "ó": "o2", "ǒ": "o3", "ò": "o4",
    "ū": "u1", "ú": "u2", "ǔ": "u3", "ù": "u4",
    "ǖ": "v1", "ǘ": "v2", "ǚ": "v3", "ǜ": "v4",
}


def strip_tones(s: str) -> str:
    for accented, plain in sorted(PINYIN_TONES.items(), key=lambda x: -len(x[0])):
        s = s.replace(accented, plain[0])
    return s


def segment_pinyin(text: str) -> list[str]:
    text = strip_tones(text.lower().strip())
    text = re.sub(r"[^a-z]", " ", text)
    parts = text.split()
    result = []
    for part in parts:
        result.extend(_segment_single(part))
    return result


def _segment_single(s: str) -> list[str]:
    if not s:
        return []
    _load_dict()
    length = len(s)
    results = []
    i = 0
    while i < length:
        matched = False
        for end in range(min(i + 6, length), i, -1):
            candidate = s[i:end]
            if candidate in VALID_PINYIN:
                results.append(candidate)
                i = end
                matched = True
                break
        if not matched:
            results.append(s[i])
            i += 1
    return results


def split_pinyin_with_cursor(text: str, cursor_pos: int) -> tuple[str, str]:
    before = text[:cursor_pos]
    after = text[cursor_pos:]
    pinyin_chars = re.findall(r"[a-zA-Z]", before)
    non_pinyin_before = re.sub(r"[a-zA-Z]", "", before)
    return "".join(pinyin_chars), non_pinyin_before + after


def get_last_pinyin_token(text: str) -> tuple[str, int, int]:
    """从末尾字母串中找出最后一个有效的拼音音节

    例如 "nihao" → ("hao", 2, 5)，因为 "hao" 是最后一个有效拼音
    例如 "ni" → ("ni", 0, 2)
    例如 "你好ma" → ("ma", 2, 4)
    """
    _load_dict()
    pinyin_match = re.search(r"[a-zA-Z]+$", text)
    if not pinyin_match:
        return "", -1, -1

    full_token = pinyin_match.group()
    end = pinyin_match.end()
    # 从尾部往前找最长的有效拼音
    for i in range(len(full_token), 0, -1):
        candidate = full_token[-i:].lower()
        if candidate in VALID_PINYIN:
            return candidate, end - i, end
    # 兜底：返回整个字母串
    return full_token, pinyin_match.start(), end


class PinyinInputState:
    PAGE_SIZE = 30

    def __init__(self):
        self.pinyin_buffer = ""
        self.syllables: list[str] = []
        self.all_candidates: list[tuple[str, str, int]] = []
        self.current_page = 0
        self.selected_index = 0
        self.cursor_pos_in_buffer = 0
        self.pinyin_start = -1
        self.pinyin_end = -1
        self.compound_start = -1
        self.compound_end = -1

    @property
    def candidates(self) -> list[tuple[str, str, int]]:
        start = self.current_page * self.PAGE_SIZE
        end = start + self.PAGE_SIZE
        return self.all_candidates[start:end]

    @property
    def total_pages(self) -> int:
        if not self.all_candidates:
            return 0
        return (len(self.all_candidates) + self.PAGE_SIZE - 1) // self.PAGE_SIZE

    def reset(self):
        self.pinyin_buffer = ""
        self.syllables = []
        self.all_candidates = []
        self.current_page = 0
        self.selected_index = 0
        self.cursor_pos_in_buffer = 0
        self.pinyin_start = -1
        self.pinyin_end = -1
        self.compound_start = -1
        self.compound_end = -1

    def is_active(self) -> bool:
        return bool(self.pinyin_buffer)

    def has_next_page(self) -> bool:
        return self.current_page < self.total_pages - 1

    def has_prev_page(self) -> bool:
        return self.current_page > 0

    def next_page(self):
        if self.has_next_page():
            self.current_page += 1
            self.selected_index = 0

    def prev_page(self):
        if self.has_prev_page():
            self.current_page -= 1
            self.selected_index = 0

    def update(self, text: str, cursor_pos: int = -1, fuzzy: bool = False):
        if cursor_pos < 0:
            cursor_pos = len(text)
        raw_pinyin, _ = split_pinyin_with_cursor(text, cursor_pos)
        pinyin_segment, pstart, pend = get_last_pinyin_token(text)

        # 获取尾部完整字母序列
        letter_match = re.search(r"[a-zA-Z]+$", text)
        full_letters = letter_match.group().lower() if letter_match else ""
        self.compound_start = letter_match.start() if letter_match else -1
        self.compound_end = pend if pinyin_segment else self.compound_start + len(full_letters)

        # 情况1：末尾不是有效拼音音节 → 试简拼
        if not pinyin_segment or pinyin_segment not in VALID_PINYIN:
            if len(full_letters) >= 2:
                shorthand_candidates = get_shorthand_candidates(full_letters, max_count=50)
                if shorthand_candidates:
                    self.pinyin_buffer = full_letters
                    self.pinyin_start = self.compound_start
                    self.pinyin_end = self.compound_end
                    self.all_candidates = shorthand_candidates
                    self.current_page = 0
                    self.selected_index = 0
                    return
            elif len(full_letters) == 1:
                initial_candidates = get_initial_candidates(full_letters, max_count=50)
                if initial_candidates:
                    self.pinyin_buffer = full_letters
                    self.pinyin_start = self.compound_start
                    self.pinyin_end = self.compound_end
                    self.all_candidates = initial_candidates
                    self.current_page = 0
                    self.selected_index = 0
                    return
            self.reset()
            return

        self.pinyin_buffer = pinyin_segment
        self.pinyin_start = pstart
        self.pinyin_end = pend

        # 尝试完整拼音词组匹配
        phrase_candidates = []
        if len(full_letters) >= 3:
            for i in range(len(full_letters), 1, -1):
                compound = full_letters[:i]
                phrases = get_phrase_candidates(compound, max_count=10)
                if phrases:
                    phrase_candidates = phrases
                    self.compound_end = self.compound_start + len(compound)
                    break

        # 获取单字候选
        if fuzzy:
            single_candidates = get_fuzzy_candidates(pinyin_segment, max_count=50)
        else:
            single_candidates = get_candidates(pinyin_segment, max_count=50)

        # 合并：词组在前
        seen = set()
        merged = []
        for char, py, freq in phrase_candidates:
            merged.append((char, py, freq))
            seen.add(char[0])
        for char, py, freq in single_candidates:
            if char not in seen:
                merged.append((char, py, freq))

        self.all_candidates = merged[:50]
        self.current_page = 0
        self.selected_index = 0


class PinyinEngine:
    def __init__(self):
        _load_dict()
        self.state = PinyinInputState()
        self.fuzzy_enabled = True

    def set_fuzzy_enabled(self, enabled: bool):
        self.fuzzy_enabled = enabled

    def process_text_change(self, text: str, cursor_pos: int = -1):
        self.state.update(text, cursor_pos, fuzzy=self.fuzzy_enabled)

    def select_candidate(self, index: int) -> tuple[str, str, int, int]:
        if not self.state.candidates or index >= len(self.state.candidates):
            return "", self.state.pinyin_buffer, -1, -1
        char, pinyin, _ = self.state.candidates[index]
        if len(char) > 1:
            return char, pinyin, self.state.compound_start, self.state.compound_end
        return char, pinyin, self.state.pinyin_start, self.state.pinyin_end

    def has_candidates(self) -> bool:
        return self.state.is_active() and len(self.state.candidates) > 0

    def get_display_candidates(self) -> list[tuple[str, str]]:
        result = []
        for i, (char, pinyin, freq) in enumerate(self.state.candidates):
            result.append((char, pinyin))
        return result

    def next_page(self):
        self.state.next_page()

    def prev_page(self):
        self.state.prev_page()

    def has_next_page(self) -> bool:
        return self.state.has_next_page()

    def has_prev_page(self) -> bool:
        return self.state.has_prev_page()

    def page_info(self) -> tuple[int, int]:
        return self.state.current_page + 1, self.state.total_pages
