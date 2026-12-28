# -*- coding: utf-8 -*-
"""测试公共夹具与构造辅助函数。"""

from __future__ import annotations

from typing import Sequence

import pytest

from iching.core.casting import SeededRandomSource, perform_casting
from iching.core.models import Casting, LineValue
from iching.core.reading import ReadingBuilder
from iching.data.loader import ContentBundle, load_bundle


def casting_from_key(key: str, moving: Sequence[int], *, method: str = "coins3") -> Casting:
    """按本卦 key 与动爻位置（1..6）构造确定性 Casting，用于规则单测。"""
    bits = [int(ch) for ch in reversed(key)]  # 初爻→上爻
    moving_set = set(moving)
    lines = tuple(
        LineValue.from_bit(bit, moving=(pos in moving_set))
        for pos, bit in enumerate(bits, start=1)
    )
    return Casting(method=method, lines=lines, seed=0)


@pytest.fixture(scope="session")
def bundle() -> ContentBundle:
    return load_bundle()


@pytest.fixture(scope="session")
def builder(bundle: ContentBundle) -> ReadingBuilder:
    return ReadingBuilder(
        catalog=bundle.catalog,
        profiles=bundle.profiles,
        templates=bundle.templates,
        content_version=bundle.content_version,
    )


@pytest.fixture
def seeded_coins():
    return lambda seed: perform_casting("coins3", source=SeededRandomSource(seed))
