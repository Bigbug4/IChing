# -*- coding: utf-8 -*-
"""解卦编排：把起卦、卦象变换、规则取用与模板渲染串成完整结果。"""

from __future__ import annotations

from dataclasses import replace
from typing import Optional

from .hexagrams import HexagramCatalog
from .models import Casting, Reading
from .rule_engine import RuleProfile, evaluate_rules
from .templates import TemplateRepository


class ReadingBuilder:
    """无状态编排器：任何 GUI/服务层都通过它获得 Reading。"""

    def __init__(
        self,
        catalog: HexagramCatalog,
        profiles: dict[str, RuleProfile],
        templates: TemplateRepository,
        content_version: str,
        default_rule_profile: str = "zhuxi",
    ) -> None:
        self.catalog = catalog
        self.profiles = profiles
        self.templates = templates
        self.content_version = content_version
        self.default_rule_profile = default_rule_profile

    def build(self, casting: Casting, rule_profile_id: Optional[str] = None) -> Reading:
        profile_id = rule_profile_id or self.default_rule_profile
        if profile_id not in self.profiles:
            raise ValueError(f"未知规则档案: {profile_id}")
        profile = self.profiles[profile_id]
        primary = self.catalog.by_key(casting.key)
        changed = self.catalog.changed(casting)
        transforms = self.catalog.transformed(primary.key)
        focus_texts, trace = evaluate_rules(profile, casting, primary, changed)
        return Reading(
            casting=casting,
            primary=primary,
            changed=changed,
            transforms=transforms,
            focus_texts=focus_texts,
            trace=trace,
            rule_profile_id=profile.id,
            rule_profile_version=profile.version,
            content_version=self.content_version,
        )

    def with_analysis(self, reading: Reading, category: Optional[str] = None) -> Reading:
        """附加定向分析结果（确定性，可重复调用）。"""
        analysis = self.templates.render(reading, category or reading.casting.category)
        return replace(
            reading,
            template_id=str(analysis["template_id"]),
            template_version=str(analysis["template_version"]),
            analysis=analysis,
        )


def render_reading_text(reading: Reading) -> str:
    """纯文本/Markdown 渲染，用于控制台验证与阶段 1 演示（不含模板分析）。"""
    lines: list[str] = []
    lines.append(f"【本卦】第{reading.primary.number}卦 {reading.primary.name}"
                 f"（{reading.primary.upper}上{reading.primary.lower}下，{reading.primary.key}）")
    lines.append(f"  卦辞：{reading.primary.judgment}")
    lines.append(f"  白话：{reading.primary.translation}")
    lines.append(f"  关键词：{'、'.join(reading.primary.keywords)}")
    lines.append("  六爻（自下而上）：")
    for idx, line in enumerate(reading.primary.lines, start=1):
        marker = " ← 动" if idx in reading.casting.moving_positions else ""
        lines.append(f"    {line}{marker}")
    if reading.casting.moving_positions:
        lines.append(f"  动爻：{','.join(str(p) for p in reading.casting.moving_positions)}爻")
        if reading.changed:
            lines.append(f"【之卦】第{reading.changed.number}卦 {reading.changed.name}"
                         f"（{reading.changed.key}）")
            lines.append(f"  卦辞：{reading.changed.judgment}")
    lines.append(f"【错卦】{reading.transforms['cuo'].name}"
                 f"  【综卦】{reading.transforms['zong'].name}"
                 f"  【互卦】{reading.transforms['hu'].name}")
    step = reading.trace[0]
    lines.append(f"【取用规则】{step.rule_id} v{reading.rule_profile_version} · {step.rule_text}")
    lines.append(f"  出处：{step.citation}")
    lines.append("【取用文本】")
    for item in reading.focus_texts:
        lines.append(f"  {'[主] ' if item.primary else '[辅] '}{item.label} | {item.text}")
    return "\n".join(lines)
