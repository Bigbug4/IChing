# -*- coding: utf-8 -*-
"""内容包完整性与 fail-fast 校验测试。"""

from __future__ import annotations

import copy
import pytest

from iching.data.loader import load_content_pack
from iching.data.validators import ContentValidationError, validate_content_pack


def test_pack_has_64_complete_hexagrams():
    pack = load_content_pack()
    assert pack["content_version"] == "1.0.0"
    items = pack["hexagrams"]
    assert len(items) == 64
    assert [h["number"] for h in items] == list(range(1, 65))
    for h in items:
        assert len(h["lines"]) == 6
        assert h["judgment"] and h["translation"] and h["insight"]
        assert h["keywords"]
        assert h["source"]
        assert h["upper"] in "乾坤震巽坎离艮兑"
        assert h["lower"] in "乾坤震巽坎离艮兑"


def test_missing_lin_hexagram_is_restored():
    pack = load_content_pack()
    lin = next(h for h in pack["hexagrams"] if h["key"] == "000011")
    assert lin["number"] == 19
    assert lin["name"] == "地泽临"
    assert lin["upper"] == "坤" and lin["lower"] == "兑"
    assert "元亨利贞" in lin["judgment"].replace("，", "")
    assert len(lin["lines"]) == 6
    assert lin["use"] is None


def test_qian_kun_use_texts_present():
    pack = load_content_pack()
    qian, kun = pack["hexagrams"][0], pack["hexagrams"][1]
    assert qian["use"] == "用九：见群龙无首，吉。"
    assert kun["use"] == "用六：利永贞。"
    assert sum(1 for h in pack["hexagrams"] if h["use"]) == 2


def test_validator_rejects_corrupted_pack():
    pack = load_content_pack()
    bad = copy.deepcopy(pack)
    bad["hexagrams"][23]["lines"][5] = "上九：迷复，凶。"  # 第24卦上六爻位标签被破坏
    with pytest.raises(ContentValidationError):
        validate_content_pack(bad)

    bad2 = copy.deepcopy(pack)
    bad2["hexagrams"].pop()
    with pytest.raises(ContentValidationError):
        validate_content_pack(bad2)

    bad3 = copy.deepcopy(pack)
    bad3["hexagrams"][0]["lines"][0] = "初六：潜龙勿用。"
    with pytest.raises(ContentValidationError):
        validate_content_pack(bad3)
