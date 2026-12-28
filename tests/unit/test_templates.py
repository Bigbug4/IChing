# -*- coding: utf-8 -*-
"""定向模板选择、确定性渲染与免责声明测试。"""

from __future__ import annotations

import pytest

from iching.core.casting import perform_casting

EXPECTED_CATEGORIES = {"general", "career", "love", "wealth", "health", "study", "decision"}


def test_all_seven_categories_exist(bundle):
    assert set(bundle.templates.categories) == EXPECTED_CATEGORIES
    assert bundle.templates.version == "1.0.0"


def test_unknown_category_falls_back_to_general(bundle, builder):
    reading = builder.build(perform_casting("coins3", seed=42))
    assert bundle.templates.select("not_a_category").id == "general"
    result = builder.templates.render(reading, "not_a_category")
    assert result["template_id"] == "general"
    assert result["category"] == "general"


def test_render_is_deterministic_and_contains_focus(bundle, builder):
    reading = builder.build(perform_casting("coins3", seed=20261225))
    a = bundle.templates.render(reading, "career")
    b = bundle.templates.render(reading, "career")
    assert a == b
    assert a["title"] == "事业视角"
    assert a["keywords"] == list(reading.primary.keywords)
    assert [f["label"] for f in a["focus_texts"]] == [i.label for i in reading.focus_texts]
    assert len(a["reflection_questions"]) >= 3
    assert len(a["action_tips"]) >= 2


@pytest.mark.parametrize("category,keyword", [
    ("health", "不是医疗建议"),
    ("wealth", "不构成任何投资"),
    ("decision", "不构成法律"),
])
def test_sensitive_categories_have_extra_disclaimers(bundle, builder, category, keyword):
    reading = builder.build(perform_casting("coins3", seed=42))
    result = bundle.templates.render(reading, category)
    joined = "".join(result["disclaimers"])
    assert "娱乐与文化参考" in joined
    assert keyword in joined
