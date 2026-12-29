# -*- coding: utf-8 -*-
"""朗读稿生成：把 Reading / 学习详情 / 基础入门转为分段纯文本。

纯 Python、无 Qt/音频/网络依赖；双端共用同一份文本组织逻辑，
平台侧只负责按顺序播报 segments，不重新拼装解读内容。
"""

from __future__ import annotations

from typing import Any, Optional

from ..core.models import Reading
from .learning import BASIC_SECTIONS, HexagramDetail

PREVIEW_TEXT = "IChing 易学助手，离线朗读测试。卦象仅供文化学习参考，不构成任何决策建议。"


def _segment(seg_id: str, label: str, text: str) -> Optional[dict[str, str]]:
    clean = " ".join(str(text).split())
    if not clean:
        return None
    return {"id": seg_id, "label": label, "text": clean}


def _script(title: str, segments: list[Optional[dict[str, str]]]) -> dict[str, Any]:
    return {
        "title": title,
        "segments": [item for item in segments if item is not None],
    }


def _analysis_text(analysis: Optional[dict[str, object]]) -> str:
    if not analysis:
        return ""
    parts: list[str] = []
    for key, prefix in (("title", ""), ("intro", ""), ("perspective", "观察视角：")):
        value = analysis.get(key)
        if value:
            parts.append(prefix + str(value))
    for key, prefix in (("reflection_questions", "反思问题："), ("action_tips", "行动提示：")):
        items = analysis.get(key) or []
        if isinstance(items, (list, tuple)) and items:
            parts.append(prefix + "；".join(str(x) for x in items))
    out = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if out and out[-1] not in "。！？；":
            out += "。"
        out += part
    return out


def speech_script_for_reading(
    reading: Reading,
    analysis: Optional[dict[str, object]] = None,
) -> dict[str, Any]:
    """结果页朗读稿：卦名概要 → 取用依据 → 卦辞/白话/启示 → 定向分析。

    不朗读六爻全文（保持 1–2 分钟长度）；完整经文在学习阅读器中朗读。
    """
    primary = reading.primary
    title = f"第{primary.number}卦 {primary.name}"
    summary = f"{title}，{primary.upper}上{primary.lower}下。"
    if reading.changed:
        summary += f"之卦为第{reading.changed.number}卦 {reading.changed.name}。"
    moving = reading.casting.moving_positions
    if moving:
        summary += f"共 {len(moving)} 个动爻。"

    segments: list[Optional[dict[str, str]]] = [_segment("summary", "本卦概要", summary)]
    for index, item in enumerate(reading.focus_texts, start=1):
        segments.append(
            _segment(f"focus_{index}", item.label or "取用依据", f"{item.label}：{item.text}")
        )
    segments.extend([
        _segment("judgment", "卦辞", f"卦辞：{primary.judgment}"),
        _segment("translation", "白话", f"白话：{primary.translation}"),
        _segment("insight", "核心启示", f"核心启示：{primary.insight}"),
        _segment("analysis", "定向分析", _analysis_text(analysis if analysis is not None else reading.analysis)),
    ])
    return _script(title, segments)


def speech_script_for_learning_detail(detail: HexagramDetail) -> dict[str, Any]:
    """学习阅读器朗读稿：卦名概要 → 卦辞 → 六爻 → 白话 → 核心启示 → 用九用六。"""
    h = detail.hexagram
    title = f"第{h.number}卦 {h.name}"
    summary = f"{title}，{h.upper}上{h.lower}下。"
    if h.keywords:
        summary += "关键词：" + "、".join(h.keywords) + "。"

    lines = [str(x).strip() for x in h.lines if str(x).strip()]
    segments: list[Optional[dict[str, str]]] = [
        _segment("summary", "本卦概要", summary),
        _segment("judgment", "卦辞", f"卦辞：{h.judgment}"),
        _segment("lines_1", "初爻至三爻", "；".join(lines[:3])),
        _segment("lines_2", "四爻至上爻", "；".join(lines[3:6])),
        _segment("translation", "白话", f"白话：{h.translation}"),
        _segment("insight", "核心启示", f"核心启示：{h.insight}"),
        _segment("use", "用九用六", h.use or ""),
    ]
    return _script(title, segments)


def speech_script_for_basics() -> dict[str, Any]:
    """基础入门朗读稿：按 BASIC_SECTIONS 逐节播报。"""
    segments: list[Optional[dict[str, str]]] = []
    for heading, paragraphs in BASIC_SECTIONS:
        body = "；".join(str(p).strip() for p in paragraphs if str(p).strip())
        segments.append(_segment(heading, heading, f"{heading}。{body}"))
    return _script("易经基础入门", segments)


def speech_preview_script() -> dict[str, Any]:
    """设置页试听朗读稿。"""
    return _script("朗读试听", [_segment("preview", "试听", PREVIEW_TEXT)])
