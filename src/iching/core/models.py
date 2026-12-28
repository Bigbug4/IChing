# -*- coding: utf-8 -*-
"""领域模型：爻值、起卦、卦象、取用文本、规则追溯与解读结果。

位置约定（全项目统一）：
  - line_no 使用 1..6，1 = 初爻（最下），6 = 上爻（最上）。
  - 六位二进制 key 为「上爻→初爻」，因此第 line_no 爻为 key[6 - line_no]。
  - Casting.lines 为初爻→上爻顺序，便于按人类习惯展示与遍历。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Optional

LINE_POSITIONS = ("初", "二", "三", "四", "五", "上")


class LineValue(IntEnum):
    """一爻的四种状态（三枚铜钱之和）。"""

    OLD_YIN = 6       # 老阴：动，阴变阳
    YOUNG_YANG = 7    # 少阳：静
    YOUNG_YIN = 8     # 少阴：静
    OLD_YANG = 9      # 老阳：动，阳变阴

    @property
    def is_yang(self) -> bool:
        return self in (LineValue.YOUNG_YANG, LineValue.OLD_YANG)

    @property
    def is_moving(self) -> bool:
        return self in (LineValue.OLD_YIN, LineValue.OLD_YANG)

    @property
    def bit(self) -> int:
        """本卦该爻的阴阳位（阳=1、阴=0），动与否不影响本卦位。"""
        return 1 if self.is_yang else 0

    def flip(self) -> LineValue:
        """动爻翻转后对应的静爻（仅动爻调用）。"""
        if self == LineValue.OLD_YIN:
            return LineValue.YOUNG_YANG
        if self == LineValue.OLD_YANG:
            return LineValue.YOUNG_YIN
        raise ValueError(f"静爻不可翻转: {self!r}")

    @classmethod
    def from_bit(cls, bit: int, moving: bool = False) -> LineValue:
        if bit == 1:
            return cls.OLD_YANG if moving else cls.YOUNG_YANG
        if bit == 0:
            return cls.OLD_YIN if moving else cls.YOUNG_YIN
        raise ValueError(f"bit 必须为 0 或 1: {bit}")


def now_iso() -> str:
    """带本地时区偏移的 ISO8601 时间字符串。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass(frozen=True)
class Casting:
    """一次完整起卦的原始结果。"""

    method: str
    lines: tuple[LineValue, ...]  # 初爻→上爻，长度 6
    seed: Optional[int] = None
    question: Optional[str] = None
    category: str = "general"
    created_at: str = field(default_factory=now_iso)

    def __post_init__(self) -> None:
        if len(self.lines) != 6:
            raise ValueError(f"起卦必须有 6 爻，实际 {len(self.lines)}")
        if not all(isinstance(x, LineValue) for x in self.lines):
            raise TypeError("lines 元素必须为 LineValue")

    @property
    def key(self) -> str:
        """本卦六位二进制串（上爻→初爻）。"""
        return "".join(str(self.lines[i].bit) for i in range(5, -1, -1))

    @property
    def moving_positions(self) -> tuple[int, ...]:
        """动爻位置（1..6，自下而上升序）。"""
        return tuple(i + 1 for i, value in enumerate(self.lines) if value.is_moving)

    @property
    def line_values_csv(self) -> str:
        return ",".join(str(int(v)) for v in self.lines)

    @property
    def moving_csv(self) -> str:
        return ",".join(str(p) for p in self.moving_positions)


@dataclass(frozen=True)
class Hexagram:
    """规范化后的单卦内容记录。"""

    number: int
    key: str
    name: str
    short_name: str
    upper: str
    lower: str
    judgment: str
    lines: tuple[str, ...]  # 初爻→上爻，含爻位标签前缀
    use: Optional[str]
    translation: str
    xiang: Optional[str]
    keywords: tuple[str, ...]
    insight: str
    source: dict[str, str]

    def line_text(self, line_no: int) -> str:
        if not 1 <= line_no <= 6:
            raise ValueError(f"line_no 须在 1..6: {line_no}")
        return self.lines[line_no - 1]

    @staticmethod
    def line_label(line_text: str) -> str:
        """取「初九：...」中的「初九」作为爻位标签。"""
        return line_text.split("：", 1)[0] if "：" in line_text else line_text


@dataclass(frozen=True)
class FocusText:
    """规则引擎选中的一条取用文本。"""

    hexagram_role: str     # "primary" | "changed"
    part: str              # "judgment" | "line" | "use"
    line_no: Optional[int]
    text: str
    primary: bool          # True=主，False=辅/并列
    label: str             # 展示标签，如「本卦卦辞」「之卦·九二」「乾·用九」


@dataclass(frozen=True)
class TraceStep:
    """一次取用的可追溯决策记录。"""

    step: int
    moving_count: int
    rule_id: str
    rule_text: str
    citation: str
    selections: tuple[str, ...]


@dataclass(frozen=True)
class Reading:
    """解卦结果：一次起卦 + 卦象关系 + 取用文本 + 规则追溯。"""

    casting: Casting
    primary: Hexagram
    changed: Optional[Hexagram]
    transforms: dict[str, Hexagram]   # cuo / zong / hu
    focus_texts: tuple[FocusText, ...]
    trace: tuple[TraceStep, ...]
    rule_profile_id: str
    rule_profile_version: str
    content_version: str
    template_id: Optional[str] = None
    template_version: Optional[str] = None
    analysis: Optional[dict[str, object]] = None


def hexagrams_match(a: Hexagram, b: Hexagram) -> bool:
    """两个卦象是否同一卦（按 key 比较）。"""
    return a.key == b.key
