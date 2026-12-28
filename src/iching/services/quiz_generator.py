# -*- coding: utf-8 -*-
"""学习题库确定性派生（正交模块：不依赖起卦、规则引擎或解读结果）。

所有答案由内容包与 `core.hexagrams` / `core.models` 计算并断言，
不手写 64 条题目；相同内容版本下题面、选项、id 完全可复现。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Iterable, Optional

from ..core.hexagrams import HexagramCatalog, cuo_key, hu_key, zong_key
from ..core.models import LINE_POSITIONS, Hexagram

QUESTION_KINDS: tuple[tuple[str, str], ...] = (
    ("key_to_name", "二进制 → 卦名"),
    ("name_to_key", "卦名 → 二进制"),
    ("upper_lower", "上下卦组合"),
    ("transform", "错 / 综 / 互卦"),
    ("line_label", "爻位与九六"),
    ("use_line", "用九 / 用六"),
    ("keywords", "关键词对应"),
)

TRANSFORM_LABELS = {"cuo": "错卦", "zong": "综卦", "hu": "互卦"}
TRANSFORM_FUNCS = {"cuo": cuo_key, "zong": zong_key, "hu": hu_key}


class QuizGenerationError(ValueError):
    """题库生成时答案与内容包不一致。"""


@dataclass(frozen=True)
class Question:
    id: str
    kind: str
    kind_label: str
    prompt: str
    options: tuple[str, ...]
    answer: str
    explanation: str
    hex_key: Optional[str] = None

    def is_correct(self, chosen: str) -> bool:
        return chosen == self.answer


def _digest(text: str) -> bytes:
    return hashlib.sha256(text.encode("utf-8")).digest()


def _ordered(options: Iterable[str], salt: str) -> tuple[str, ...]:
    unique = tuple(dict.fromkeys(options))
    return tuple(sorted(unique, key=lambda item: _digest(f"{salt}|{item}")))


def _four_choices(answer: str, pool: Iterable[str], salt: str) -> tuple[str, ...]:
    candidates = [x for x in dict.fromkeys(pool) if x != answer]
    if len(candidates) < 3:
        raise QuizGenerationError(f"选项池不足，无法为「{answer}」生成 4 选 1")
    start = int.from_bytes(_digest(f"{salt}|pick")[:8], "big") % len(candidates)
    distractors: list[str] = []
    for offset in (0, 1, 2):
        idx = (start + offset * 7 + offset) % len(candidates)
        while candidates[idx] in distractors or candidates[idx] == answer:
            idx = (idx + 1) % len(candidates)
        distractors.append(candidates[idx])
    return _ordered([answer, *distractors], f"{salt}|order")


def _question_id(content_version: str, kind: str, prompt: str, answer: str) -> str:
    raw = f"{content_version}|{kind}|{prompt}|{answer}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class QuizGenerator:
    """按内容包与卦象引擎生成全部客观题。"""

    def __init__(self, catalog: HexagramCatalog) -> None:
        self.catalog = catalog
        self._all = catalog.all

    def generate(
        self,
        content_version: str,
        kinds: Optional[Iterable[str]] = None,
    ) -> tuple[Question, ...]:
        selected = set(kinds) if kinds is not None else {k for k, _ in QUESTION_KINDS}
        unknown = selected - {k for k, _ in QUESTION_KINDS}
        if unknown:
            raise QuizGenerationError(f"未知题型: {sorted(unknown)}")

        builders = {
            "key_to_name": self._key_to_name,
            "name_to_key": self._name_to_key,
            "upper_lower": self._upper_lower,
            "transform": self._transform,
            "line_label": self._line_label,
            "use_line": self._use_line,
            "keywords": self._keywords,
        }
        questions: list[Question] = []
        for kind, label in QUESTION_KINDS:
            if kind in selected:
                questions.extend(builders[kind](content_version, label))
        return tuple(questions)

    def _make(
        self,
        content_version: str,
        kind: str,
        kind_label: str,
        prompt: str,
        answer: str,
        options: tuple[str, ...],
        explanation: str,
        hex_key: Optional[str] = None,
    ) -> Question:
        if answer not in options or len(options) != 4:
            raise QuizGenerationError(f"{kind} 题目选项非法: {prompt}")
        return Question(
            id=_question_id(content_version, kind, prompt, answer),
            kind=kind,
            kind_label=kind_label,
            prompt=prompt,
            options=options,
            answer=answer,
            explanation=explanation,
            hex_key=hex_key,
        )

    def _key_to_name(self, version: str, label: str) -> list[Question]:
        names = [h.name for h in self._all]
        out = []
        for h in self._all:
            prompt = f"二进制卦象 {h.key}（上爻→初爻）对应哪一卦？"
            out.append(self._make(
                version, "key_to_name", label, prompt, h.name,
                _four_choices(h.name, names, f"{version}|key_to_name|{h.key}"),
                f"{h.key} 为第{h.number}卦「{h.name}」，{h.upper}上{h.lower}下。",
                h.key,
            ))
        return out

    def _name_to_key(self, version: str, label: str) -> list[Question]:
        keys = [h.key for h in self._all]
        out = []
        for h in self._all:
            prompt = f"第{h.number}卦「{h.name}」的六位二进制 key（上爻→初爻）是？"
            out.append(self._make(
                version, "name_to_key", label, prompt, h.key,
                _four_choices(h.key, keys, f"{version}|name_to_key|{h.key}"),
                f"{h.name} 由{h.upper}上{h.lower}下组成，key 为 {h.key}。",
                h.key,
            ))
        return out

    def _upper_lower(self, version: str, label: str) -> list[Question]:
        combos = [f"{h.upper}上{h.lower}下" for h in self._all]
        out = []
        for h in self._all:
            answer = f"{h.upper}上{h.lower}下"
            prompt = f"「{h.name}」由哪两个八卦上下相叠而成？"
            out.append(self._make(
                version, "upper_lower", label, prompt, answer,
                _four_choices(answer, combos, f"{version}|upper_lower|{h.key}"),
                f"第{h.number}卦「{h.name}」：{answer}，二进制 {h.key}。",
                h.key,
            ))
        return out

    def _transform(self, version: str, label: str) -> list[Question]:
        names = [h.name for h in self._all]
        out = []
        for h in self._all:
            for kind, func in TRANSFORM_FUNCS.items():
                target_key = func(h.key)
                target = self.catalog.by_key(target_key)
                answer = target.name
                relation = TRANSFORM_LABELS[kind]
                prompt = f"第{h.number}卦「{h.name}」的{relation}是哪一卦？"
                out.append(self._make(
                    version, "transform", label, prompt, answer,
                    _four_choices(answer, names, f"{version}|transform|{kind}|{h.key}"),
                    f"{relation}由卦象变换得到：{h.key} → {target_key}，即「{answer}」。",
                    h.key,
                ))
        return out

    def _line_label(self, version: str, label: str) -> list[Question]:
        labels = tuple(f"{pos}{polarity}" for pos in LINE_POSITIONS for polarity in ("九", "六"))
        out = []
        for h in self._all:
            for line_no in range(1, 7):
                bit = int(h.key[6 - line_no])
                pos = LINE_POSITIONS[line_no - 1]
                polarity = "九" if bit == 1 else "六"
                # 初/上爻称「初九/上六」，二至五爻称「九二/六五」
                answer = f"{pos}{polarity}" if line_no in (1, 6) else f"{polarity}{pos}"
                text = h.line_text(line_no)
                if not text.startswith(answer + "："):
                    raise QuizGenerationError(
                        f"第{h.number}卦第{line_no}爻标签断言失败: {answer} vs {text}"
                    )
                prompt = f"第{h.number}卦「{h.name}」的第{line_no}爻（自下而上）爻位标签是？"
                out.append(self._make(
                    version, "line_label", label, prompt, answer,
                    _four_choices(answer, labels, f"{version}|line_label|{h.key}|{line_no}"),
                    f"该爻为{'阳' if bit == 1 else '阴'}爻，故称「{answer}」：{text}",
                    h.key,
                ))
        return out

    def _use_line(self, version: str, label: str) -> list[Question]:
        out = []
        for h in self._all:
            if not h.use:
                continue
            polarity = "九" if "用九" in h.use else "六"
            prompt = f"「{h.use.split('：', 1)[0]}」属于六十四卦中的哪一卦？"
            out.append(self._make(
                version, "use_line", label, prompt, h.name,
                _four_choices(h.name, [x.name for x in self._all],
                              f"{version}|use_line|{h.key}"),
                f"{h.name}（{h.key}）附有「{h.use.split('：', 1)[0]}」：{h.use}",
                h.key,
            ))
            assert polarity in ("九", "六")
        return out

    def _keywords(self, version: str, label: str) -> list[Question]:
        combos = [" / ".join(h.keywords) for h in self._all if h.keywords]
        out = []
        for h in self._all:
            if not h.keywords:
                continue
            answer = " / ".join(h.keywords)
            prompt = f"「{h.name}」对应的现代通俗关键词是哪一组？"
            out.append(self._make(
                version, "keywords", label, prompt, answer,
                _four_choices(answer, combos, f"{version}|keywords|{h.key}"),
                f"《六十四卦.md》对第{h.number}卦「{h.name}」的关键词为：{answer}（通俗解读，非经文原义）。",
                h.key,
            ))
        return out
