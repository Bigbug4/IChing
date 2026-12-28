# -*- coding: utf-8 -*-
"""卦象映射与错/综/互/之卦变换测试。"""

from __future__ import annotations

import pytest

from iching.core.hexagrams import (
    SELF_ZONG_KEYS,
    changed_key,
    cuo_key,
    hu_key,
    zong_key,
)
from tests.conftest import casting_from_key


@pytest.mark.parametrize("key,name,number", [
    ("111111", "乾为天", 1),
    ("000000", "坤为地", 2),
    ("010001", "水雷屯", 3),
    ("100010", "山水蒙", 4),
    ("111010", "天水讼", 6),
    ("000011", "地泽临", 19),
    ("110101", "风火家人", 37),
    ("010101", "水火既济", 63),
    ("101010", "火水未济", 64),
])
def test_key_to_canonical_name(bundle, key, name, number):
    hexagram = bundle.catalog.by_key(key)
    assert hexagram.name == name
    assert hexagram.number == number
    assert bundle.catalog.by_name(name).key == key
    assert bundle.catalog.by_number(number).key == key


def test_cuo_and_zong_invariants_over_all_64(bundle):
    keys = {h.key for h in bundle.catalog.all}
    fixed = set()
    for key in keys:
        cuo = cuo_key(key)
        zong = zong_key(key)
        assert cuo in keys and cuo != key
        assert cuo_key(cuo) == key
        assert zong_key(zong) == key
        if zong == key:
            fixed.add(key)
        assert bundle.catalog.cuo(key).key == cuo
        assert bundle.catalog.zong(key).key == zong
    assert fixed == set(SELF_ZONG_KEYS) == {
        "111111", "000000", "010010", "101101",
        "100001", "011110", "110011", "001100",
    }


def test_known_transform_examples(bundle):
    tun = bundle.catalog.by_name("水雷屯")  # 010001
    assert bundle.catalog.zong(tun.key).name == "山水蒙"  # 综：屯↔蒙
    assert bundle.catalog.cuo(tun.key).name == "火风鼎"   # 错：屯↔鼎
    song = bundle.catalog.by_name("天水讼")  # 111010
    assert hu_key(song.key) == "110101"
    assert bundle.catalog.hu(song.key).name == "风火家人"
    assert bundle.catalog.zong("111111").name == "乾为天"  # 自综


def test_changed_key_matches_moving_mask():
    assert changed_key(casting_from_key("111111", ())) == "111111"
    assert changed_key(casting_from_key("111111", (1,))) == "111110"
    assert changed_key(casting_from_key("111111", (1, 2, 3, 4, 5, 6))) == "000000"
    assert changed_key(casting_from_key("111111", (3, 5))) == "101011"
