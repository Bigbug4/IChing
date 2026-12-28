# -*- coding: utf-8 -*-
"""定向分析模板库：按分类确定性渲染结构化参考文本。

模板是「视角 + 反思问题 + 行动提示 + 边界提醒」，不伪造吉凶断语；
相同 Reading 与分类永远产生相同输出。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Sequence

from .models import Reading


class TemplateConfigError(ValueError):
    """模板配置错误。"""


@dataclass(frozen=True)
class AnalysisTemplate:
    id: str
    category: str
    name: str
    intro: str
    perspective: str
    reflection_questions: tuple[str, ...]
    action_tips: tuple[str, ...]
    disclaimer: Optional[str]
    version: str


class TemplateRepository:
    """只读模板库；未知分类回退到 general。"""

    def __init__(self, data: dict[str, Any]) -> None:
        self.version = str(data.get("template_version", "unknown"))
        self.general_disclaimer = str(data.get("general_disclaimer", ""))
        entries = data.get("templates", [])
        if not isinstance(entries, list) or not entries:
            raise TemplateConfigError("模板配置缺少 templates 列表")
        self._by_category: dict[str, AnalysisTemplate] = {}
        for raw in entries:
            required = ("id", "category", "name", "intro", "perspective")
            for key in required:
                if not raw.get(key):
                    raise TemplateConfigError(f"模板缺少字段: {key}")
            tpl = AnalysisTemplate(
                id=str(raw["id"]),
                category=str(raw["category"]),
                name=str(raw["name"]),
                intro=str(raw["intro"]),
                perspective=str(raw["perspective"]),
                reflection_questions=tuple(str(q) for q in raw.get("reflection_questions", [])),
                action_tips=tuple(str(t) for t in raw.get("action_tips", [])),
                disclaimer=raw.get("disclaimer") or None,
                version=self.version,
            )
            if tpl.category in self._by_category:
                raise TemplateConfigError(f"重复分类模板: {tpl.category}")
            self._by_category[tpl.category] = tpl
        if "general" not in self._by_category:
            raise TemplateConfigError("必须提供 general 兜底模板")

    @property
    def categories(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_category.keys()))

    def select(self, category: Optional[str]) -> AnalysisTemplate:
        if category is None:
            return self._by_category["general"]
        return self._by_category.get(category, self._by_category["general"])

    def render(self, reading: Reading, category: Optional[str] = None) -> dict[str, object]:
        """确定性拼装定向分析结果；可序列化保存进历史快照。"""
        cat = category or reading.casting.category
        tpl = self.select(cat)
        disclaimers = [self.general_disclaimer]
        if tpl.disclaimer:
            disclaimers.append(tpl.disclaimer)
        focus = [
            {
                "label": item.label,
                "text": item.text,
                "primary": item.primary,
                "part": item.part,
                "line_no": item.line_no,
            }
            for item in reading.focus_texts
        ]
        return {
            "template_id": tpl.id,
            "template_version": tpl.version,
            "category": tpl.category,
            "title": tpl.name,
            "intro": tpl.intro,
            "perspective": tpl.perspective,
            "keywords": list(reading.primary.keywords),
            "insight": reading.primary.insight,
            "focus_texts": focus,
            "reflection_questions": list(tpl.reflection_questions),
            "action_tips": list(tpl.action_tips),
            "disclaimers": disclaimers,
        }


def unique_disclaimers(items: Sequence[str]) -> list[str]:
    """去重并保序。"""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out
