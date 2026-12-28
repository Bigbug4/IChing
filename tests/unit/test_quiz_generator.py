# -*- coding: utf-8 -*-
"""学习题库正确性、确定性与模块正交性测试。"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from iching.core.hexagrams import cuo_key, hu_key, zong_key
from iching.core.models import LINE_POSITIONS
from iching.data.loader import ContentBundle
from iching.services.quiz_generator import QUESTION_KINDS, QuizGenerator

FORBIDDEN_CORE = {"casting", "rule_engine", "reading"}
ROOT = Path(__file__).resolve().parents[2]


def _verify_answer(bundle: ContentBundle, question) -> None:  # noqa: ANN001
    catalog = bundle.catalog
    kind = question.kind
    if kind == "key_to_name":
        key = re.search(r"([01]{6})", question.prompt).group(1)
        assert question.answer == catalog.by_key(key).name
    elif kind == "name_to_key":
        name = re.search(r"「(.+?)」", question.prompt).group(1)
        assert question.answer == catalog.by_name(name).key
    elif kind == "upper_lower":
        name = re.search(r"「(.+?)」", question.prompt).group(1)
        h = catalog.by_name(name)
        assert question.answer == f"{h.upper}上{h.lower}下"
    elif kind == "transform":
        name = re.search(r"「(.+?)」", question.prompt).group(1)
        relation = re.search(r"的(错卦|综卦|互卦)", question.prompt).group(1)
        func = {"错卦": cuo_key, "综卦": zong_key, "互卦": hu_key}[relation]
        assert question.answer == catalog.by_key(func(catalog.by_name(name).key)).name
    elif kind == "line_label":
        num = int(re.search(r"第(\d+)卦", question.prompt).group(1))
        no = int(re.search(r"第(\d+)爻", question.prompt).group(1))
        h = catalog.by_number(num)
        pos = LINE_POSITIONS[no - 1]
        polarity = "九" if h.key[6 - no] == "1" else "六"
        expected = f"{pos}{polarity}" if no in (1, 6) else f"{polarity}{pos}"
        assert question.answer == expected
        assert h.line_text(no).startswith(expected + "：")
    elif kind == "use_line":
        use_label = re.search(r"「(用[九六])」", question.prompt).group(1)
        h = catalog.by_name(question.answer)
        assert h.use and h.use.startswith(use_label + "：")
    elif kind == "keywords":
        name = re.search(r"「(.+?)」", question.prompt).group(1)
        assert question.answer == " / ".join(catalog.by_name(name).keywords)
    else:
        raise AssertionError(f"未知题型: {kind}")


def test_all_question_kinds_generated_and_verified(bundle: ContentBundle) -> None:
    generator = QuizGenerator(bundle.catalog)
    questions = generator.generate(bundle.content_version)
    assert {q.kind for q in questions} == {k for k, _ in QUESTION_KINDS}
    for q in questions:
        assert len(q.options) == 4 and len(set(q.options)) == 4
        assert q.answer in q.options
        assert len(q.id) == 16
        assert q.is_correct(q.answer)
        assert not q.is_correct(next(o for o in q.options if o != q.answer))
        _verify_answer(bundle, q)


@pytest.mark.parametrize("kind", [k for k, _ in QUESTION_KINDS])
def test_each_kind_covers_all_hexagrams(bundle: ContentBundle, kind: str) -> None:
    questions = QuizGenerator(bundle.catalog).generate(bundle.content_version, [kind])
    keys = {q.hex_key for q in questions if q.hex_key}
    if kind == "use_line":
        assert keys == {"111111", "000000"}
    else:
        assert len(keys) == 64


def test_generation_is_deterministic_and_version_scoped(bundle: ContentBundle) -> None:
    gen = QuizGenerator(bundle.catalog)
    a = gen.generate("1.0.0")
    b = gen.generate("1.0.0")
    c = gen.generate("2.0.0")
    assert a == b
    assert a != c
    assert {q.id for q in a} & {q.id for q in c} == set()
    assert gen.generate("1.0.0", ["key_to_name"], ) == tuple(
        q for q in a if q.kind == "key_to_name"
    )


def test_unknown_kind_rejected(bundle: ContentBundle) -> None:
    with pytest.raises(ValueError, match="未知题型"):
        QuizGenerator(bundle.catalog).generate("1.0.0", ["not_a_kind"])


@pytest.mark.parametrize("module_name", ["quiz_generator.py", "learning.py"])
def test_learning_services_do_not_import_divination_core(module_name: str) -> None:
    path = ROOT / "src" / "iching" / "services" / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for forbidden in FORBIDDEN_CORE:
                assert forbidden not in mod.split("."), f"{module_name} 非法引用 {forbidden}"
            assert not (node.level >= 2 and node.module and "core" in node.module
                        and any(f in node.module for f in FORBIDDEN_CORE))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                for forbidden in FORBIDDEN_CORE:
                    assert forbidden not in alias.name.split(".")
