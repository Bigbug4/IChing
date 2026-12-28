# -*- coding: utf-8 -*-
"""声明式规则引擎：朱熹 0–6 动爻、乾坤用辞、南怀瑾备选与配置校验。"""

from __future__ import annotations

import copy

import pytest

from iching.core.rule_engine import RuleConfigError, evaluate_rules, parse_rule_profile
from tests.conftest import casting_from_key


def evaluate(bundle, key: str, moving, profile_id: str = "zhuxi"):
    casting = casting_from_key(key, moving)
    primary = bundle.catalog.by_key(casting.key)
    changed = bundle.catalog.changed(casting)
    return evaluate_rules(bundle.profiles[profile_id], casting, primary, changed)


def test_zhuxi_zero_moving_uses_primary_judgment(bundle):
    items, trace = evaluate(bundle, "010001", ())
    assert len(items) == 1
    assert items[0].hexagram_role == "primary" and items[0].part == "judgment"
    assert items[0].primary is True
    assert trace[0].moving_count == 0 and trace[0].rule_id == "zhuxi"
    assert "御纂周易折中" in trace[0].citation


def test_zhuxi_one_moving_uses_primary_moved_line(bundle):
    items, trace = evaluate(bundle, "010001", (3,))
    assert len(items) == 1
    assert items[0].part == "line" and items[0].line_no == 3
    assert items[0].text.startswith("六三：")
    assert items[0].primary is True
    assert trace[0].moving_count == 1


def test_zhuxi_two_moving_prefers_upper_line(bundle):
    items, trace = evaluate(bundle, "111111", (1, 4))
    assert [i.line_no for i in items] == [1, 4]
    assert [i.primary for i in items] == [False, True]
    assert all(i.hexagram_role == "primary" for i in items)
    assert "以上爻为主" in trace[0].rule_text


def test_zhuxi_three_moving_uses_both_judgments(bundle):
    items, trace = evaluate(bundle, "010001", (1, 3, 5))
    assert len(items) == 2
    assert all(i.part == "judgment" for i in items)
    assert [i.hexagram_role for i in items] == ["primary", "changed"]
    assert [i.primary for i in items] == [True, False]
    assert "之卦" in items[1].label and "谦：" in items[1].text
    assert trace[0].moving_count == 3


def test_zhuxi_four_moving_uses_changed_still_lines_prefers_lower(bundle):
    items, trace = evaluate(bundle, "010001", (1, 2, 3, 4))
    assert len(items) == 2
    assert all(i.hexagram_role == "changed" and i.part == "line" for i in items)
    assert [i.line_no for i in items] == [5, 6]
    assert [i.primary for i in items] == [True, False]
    assert "以下爻为主" in trace[0].rule_text


def test_zhuxi_five_moving_uses_changed_single_still_line(bundle):
    items, trace = evaluate(bundle, "010001", (1, 2, 3, 4, 5))
    assert len(items) == 1
    assert items[0].hexagram_role == "changed" and items[0].line_no == 6
    assert items[0].primary is True


def test_zhuxi_six_moving_qian_kun_and_other():
    from iching.data.loader import load_bundle
    bundle = load_bundle()
    qian_items, qian_trace = evaluate(bundle, "111111", (1, 2, 3, 4, 5, 6))
    assert len(qian_items) == 1
    assert qian_items[0].part == "use" and qian_items[0].text == "用九：见群龙无首，吉。"
    assert qian_items[0].primary is True

    kun_items, _ = evaluate(bundle, "000000", (1, 2, 3, 4, 5, 6))
    assert kun_items[0].part == "use" and kun_items[0].text == "用六：利永贞。"

    # 天地否(111000) 六爻全变 → 地天泰(000111)
    pi_items, _ = evaluate(bundle, "111000", (1, 2, 3, 4, 5, 6))
    assert len(pi_items) == 1
    assert pi_items[0].hexagram_role == "changed" and pi_items[0].part == "judgment"
    assert pi_items[0].label == "之卦卦辞" and pi_items[0].text.startswith("泰：")
    assert qian_trace[0].moving_count == 6


def test_nanjinhui_alternate_profile():
    from iching.data.loader import load_bundle
    bundle = load_bundle()
    # 两动爻皆老阳 → 回退取上动爻
    items, trace = evaluate(bundle, "111111", (1, 2), "nanjinhui")
    assert [i.line_no for i in items] == [1, 2]
    assert [i.primary for i in items] == [False, True]
    assert "回退" in trace[0].rule_text or "同为阳爻" in trace[0].rule_text

    # 一阴一阳动 → 取老阴（第2爻为阴）
    items, _ = evaluate(bundle, "111101", (1, 2), "nanjinhui")
    assert len(items) == 1 and items[0].line_no == 2 and items[0].primary is True

    # 三动爻取中间
    items, _ = evaluate(bundle, "111111", (1, 3, 5), "nanjinhui")
    assert [i.line_no for i in items] == [1, 3, 5]
    assert [i.primary for i in items] == [False, True, False]

    # 四动爻取下静之爻
    items, _ = evaluate(bundle, "111111", (1, 2, 3, 4), "nanjinhui")
    assert [i.line_no for i in items] == [5, 6]
    assert [i.primary for i in items] == [True, False]


def test_rule_profile_validation():
    from iching.data.loader import _read_json
    raw = _read_json("rules/zhuxi.json")
    assert parse_rule_profile(raw).id == "zhuxi"

    broken = copy.deepcopy(raw)
    del broken["rules"]["5"]
    with pytest.raises(RuleConfigError):
        parse_rule_profile(broken)

    broken2 = copy.deepcopy(raw)
    broken2["rules"]["1"]["select"][0]["hex"] = "invalid"
    with pytest.raises(RuleConfigError):
        parse_rule_profile(broken2)
