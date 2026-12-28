# -*- coding: utf-8 -*-
"""卦象目录与变换：本卦/之卦、错卦、综卦、互卦。

全部变换在六位 key（上爻→初爻）上计算，结果与经文目录关联。
"""

from __future__ import annotations

from typing import Iterable, Optional

from .models import Casting, Hexagram

SELF_ZONG_KEYS = frozenset({
    "111111",  # 乾
    "000000",  # 坤
    "010010",  # 坎
    "101101",  # 离
    "100001",  # 颐
    "011110",  # 大过
    "110011",  # 中孚
    "001100",  # 小过
})


def cuo_key(key: str) -> str:
    """错卦（旁通）：六爻阴阳全反。"""
    _validate_key(key)
    return "".join("1" if ch == "0" else "0" for ch in key)


def zong_key(key: str) -> str:
    """综卦（覆卦/反卦）：整卦上下颠倒。"""
    _validate_key(key)
    return key[::-1]


def hu_key(key: str) -> str:
    """互卦：本卦 2/3/4 爻为下互、3/4/5 爻为上互。"""
    _validate_key(key)
    # bottom→top: key[5],key[4],key[3],key[2],key[1],key[0]
    lower_inter = key[4:1:-1]  # 第2/3/4爻（底→顶）
    upper_inter = key[3:0:-1]  # 第3/4/5爻（底→顶）
    return (upper_inter[::-1] + lower_inter[::-1])  # 各转为顶→底后拼接


def changed_key(casting: Casting) -> str:
    """之卦（变卦）：动爻逐个翻转，静爻不变；无动爻时返回本卦 key。"""
    bits = [v.bit for v in casting.lines]  # 初→上
    for pos in casting.moving_positions:
        bits[pos - 1] ^= 1
    return "".join(str(b) for b in reversed(bits))  # 上→初


def _validate_key(key: str) -> None:
    if len(key) != 6 or any(ch not in "01" for ch in key):
        raise ValueError(f"六位二进制 key 非法: {key!r}")


class HexagramCatalog:
    """只读卦象目录，支持按 key / 序号 / 卦名查询。"""

    def __init__(self, hexagrams: Iterable[Hexagram]) -> None:
        items = list(hexagrams)
        if len(items) != 64:
            raise ValueError(f"卦象目录须含 64 卦，实际 {len(items)}")
        self._by_key = {h.key: h for h in items}
        self._by_number = {h.number: h for h in items}
        self._by_name = {h.name: h for h in items}
        if len(self._by_key) != 64 or len(self._by_number) != 64 or len(self._by_name) != 64:
            raise ValueError("卦象目录存在重复 key、number 或 name")

    @property
    def all(self) -> tuple[Hexagram, ...]:
        return tuple(self._by_number[n] for n in range(1, 65))

    def by_key(self, key: str) -> Hexagram:
        _validate_key(key)
        return self._by_key[key]

    def by_number(self, number: int) -> Hexagram:
        return self._by_number[number]

    def by_name(self, name: str) -> Hexagram:
        return self._by_name[name]

    def cuo(self, key: str) -> Hexagram:
        return self.by_key(cuo_key(key))

    def zong(self, key: str) -> Hexagram:
        return self.by_key(zong_key(key))

    def hu(self, key: str) -> Hexagram:
        return self.by_key(hu_key(key))

    def transformed(self, key: str) -> dict[str, Hexagram]:
        """返回本卦的辅助对照卦（错/综/互）。"""
        return {
            "cuo": self.cuo(key),
            "zong": self.zong(key),
            "hu": self.hu(key),
        }

    def changed(self, casting: Casting) -> Optional[Hexagram]:
        """仅当有动爻时返回之卦；静卦返回 None。"""
        if not casting.moving_positions:
            return None
        return self.by_key(changed_key(casting))
