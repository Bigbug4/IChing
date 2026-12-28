# -*- coding: utf-8 -*-
"""起卦确定性、分布与随机源测试。"""

from __future__ import annotations

from collections import Counter

import pytest

from iching.core.casting import (
    Coins3Method,
    RandomBitsMethod,
    SeededRandomSource,
    SystemRandomSource,
    perform_casting,
)
from iching.core.models import LineValue

# 算法冻结向量：三枚铜钱法每轮 3 次 getrandbits(1)，字=2 / 背=3
GOLDEN = {
    ("coins3", 42): ((7, 7, 7, 8, 8, 7), "100111", ()),
    ("coins3", 20261225): ((8, 9, 7, 7, 7, 7), "111110", (2,)),
    ("random_bits", 7): ((8, 7, 8, 8, 7, 8), "010010", ()),
}


def test_golden_seed_vectors():
    for (method, seed), (expected_lines, expected_key, expected_moving) in GOLDEN.items():
        casting = perform_casting(method, seed=seed)
        assert tuple(int(v) for v in casting.lines) == expected_lines
        assert casting.key == expected_key
        assert casting.moving_positions == expected_moving
        assert casting.seed == seed


def test_same_seed_is_deterministic_and_distinct_seeds_differ():
    a = perform_casting("coins3", seed=12345)
    b = perform_casting("coins3", seed=12345)
    c = perform_casting("coins3", seed=12346)
    assert a.lines == b.lines
    assert a.lines != c.lines


def test_injected_source_takes_precedence_and_does_not_record_seed():
    source = SeededRandomSource(42)
    casting = perform_casting("coins3", source=source, seed=999)
    assert tuple(int(v) for v in casting.lines) == GOLDEN[("coins3", 42)][0]
    assert casting.seed is None  # 随机来自注入源，不伪称 seed 可复现


def test_unknown_method_rejected():
    with pytest.raises(ValueError):
        perform_casting("unknown_method", seed=1)


def test_system_random_smoke():
    source = SystemRandomSource()
    assert set(source.next_bit() for _ in range(100)) <= {0, 1}
    casting = perform_casting("coins3", source=source)
    assert casting.key != "100111" or casting.lines != (LineValue.YOUNG_YANG,) * 6


def test_coins3_line_distribution_and_moving_count():
    """大样本验证 6/7/8/9 ≈ 1/8,3/8,3/8,1/8；动爻数 ≈ Binomial(6,1/4)。"""
    source = SeededRandomSource(20261225)
    method = Coins3Method()
    n_casts = 30_000
    counts = Counter()
    moving_dist = Counter()
    for _ in range(n_casts):
        lines = method.cast(source)
        counts.update(int(v) for v in lines)
        moving_dist[len([v for v in lines if v.is_moving])] += 1
    n_lines = n_casts * 6
    expected = {6: 0.125, 7: 0.375, 8: 0.375, 9: 0.125}
    for value, prob in expected.items():
        assert abs(counts[value] / n_lines - prob) < 0.01, (value, counts[value] / n_lines)
    # Binomial(6, 0.25) 理论概率，容忍 ±0.01
    from math import comb
    for k in range(7):
        theoretical = comb(6, k) * (0.25 ** k) * (0.75 ** (6 - k))
        assert abs(moving_dist[k] / n_casts - theoretical) < 0.01, (k, moving_dist[k] / n_casts)


def test_random_bits_uniform_and_no_moving():
    source = SeededRandomSource(987654)
    method = RandomBitsMethod()
    keys = Counter()
    for _ in range(12_000):
        lines = method.cast(source)
        assert all(not v.is_moving for v in lines)
        keys["".join(str(lines[i].bit) for i in range(5, -1, -1))] += 1
    assert len(keys) == 64
    for count in keys.values():
        assert abs(count / 12_000 - 1 / 64) < 0.01
