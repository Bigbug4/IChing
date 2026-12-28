# -*- coding: utf-8 -*-
"""起卦方法：可注入随机源，支持确定性 seed 以便测试复现。

三钱法规范（固定，跨版本不变）：
  自初爻至上爻共 6 轮；每轮 3 枚铜钱，逐枚调用 RandomSource.next_bit()，
  0 → 字=2，1 → 背=3；三枚之和得 6/7/8/9，对应 LineValue。
"""

from __future__ import annotations

import random
import secrets
from typing import Optional, Protocol

from .models import Casting, LineValue, now_iso


class RandomSource(Protocol):
    """随机位源协议：每次返回 0 或 1。"""

    def next_bit(self) -> int: ...


class SystemRandomSource:
    """生产环境随机源，基于操作系统 CSPRNG，不可复现。"""

    def __init__(self) -> None:
        self._rng = secrets.SystemRandom()

    def next_bit(self) -> int:
        return self._rng.getrandbits(1)


class SeededRandomSource:
    """测试/复现用伪随机源。相同 seed 与相同调用序列必得相同结果。"""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self._rng = random.Random(seed)

    def next_bit(self) -> int:
        return self._rng.getrandbits(1)


class CastingMethod(Protocol):
    """起卦方法协议；新增方法实现此接口即可注册。"""

    id: str
    display_name: str

    def cast(self, source: RandomSource) -> tuple[LineValue, ...]: ...


class Coins3Method:
    """三枚铜钱法（默认，主流六爻起卦法）。"""

    id = "coins3"
    display_name = "三枚铜钱法"

    def cast(self, source: RandomSource) -> tuple[LineValue, ...]:
        lines: list[LineValue] = []
        for _ in range(6):
            # 每枚：0=字(2)，1=背(3)；三枚相加 ∈ {6,7,8,9}
            total = sum(2 + source.next_bit() for _ in range(3))
            lines.append(LineValue(total))
        return tuple(lines)


class RandomBitsMethod:
    """简易随机法：六位公平随机，无动爻，非传统起卦法。"""

    id = "random_bits"
    display_name = "简易随机（非传统法，无动爻）"

    def cast(self, source: RandomSource) -> tuple[LineValue, ...]:
        return tuple(
            LineValue.YOUNG_YANG if source.next_bit() == 1 else LineValue.YOUNG_YIN
            for _ in range(6)
        )


DEFAULT_METHODS: dict[str, CastingMethod] = {
    Coins3Method.id: Coins3Method(),
    RandomBitsMethod.id: RandomBitsMethod(),
}


def make_random_source(seed: Optional[int] = None) -> RandomSource:
    """seed 非空时返回可复现随机源，否则返回系统随机源。"""
    return SeededRandomSource(seed) if seed is not None else SystemRandomSource()


def perform_casting(
    method: str = "coins3",
    source: Optional[RandomSource] = None,
    *,
    seed: Optional[int] = None,
    question: Optional[str] = None,
    category: str = "general",
    created_at: Optional[str] = None,
) -> Casting:
    """执行一次起卦。

    若同时传入 source 与 seed，优先使用显式注入的 source（依赖注入优先）；
    否则由 seed 决定随机源类型。
    """
    if method not in DEFAULT_METHODS:
        raise ValueError(f"未知起卦方法: {method}")
    actual_source = source if source is not None else make_random_source(seed)
    lines = DEFAULT_METHODS[method].cast(actual_source)
    return Casting(
        method=method,
        lines=lines,
        seed=seed if source is None else None,
        question=question,
        category=category,
        created_at=created_at or now_iso(),
    )
