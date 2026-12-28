# -*- coding: utf-8 -*-
"""Reading 完整快照序列化：内容包或规则升级后，旧历史解读仍按原样展示。"""

from __future__ import annotations

from typing import Any, Optional

from ..core.casting import LineValue
from ..core.models import Casting, FocusText, Hexagram, Reading, TraceStep


def _hexagram_to_dict(h: Hexagram) -> dict[str, Any]:
    return {
        "number": h.number,
        "key": h.key,
        "name": h.name,
        "short_name": h.short_name,
        "upper": h.upper,
        "lower": h.lower,
        "judgment": h.judgment,
        "lines": list(h.lines),
        "use": h.use,
        "translation": h.translation,
        "xiang": h.xiang,
        "keywords": list(h.keywords),
        "insight": h.insight,
        "source": dict(h.source),
    }


def _hexagram_from_dict(d: dict[str, Any]) -> Hexagram:
    return Hexagram(
        number=int(d["number"]),
        key=str(d["key"]),
        name=str(d["name"]),
        short_name=str(d["short_name"]),
        upper=str(d["upper"]),
        lower=str(d["lower"]),
        judgment=str(d["judgment"]),
        lines=tuple(str(x) for x in d["lines"]),
        use=d.get("use"),
        translation=str(d["translation"]),
        xiang=d.get("xiang"),
        keywords=tuple(str(x) for x in d.get("keywords", [])),
        insight=str(d["insight"]),
        source={str(k): str(v) for k, v in d.get("source", {}).items()},
    )


def reading_to_snapshot(reading: Reading) -> dict[str, Any]:
    """转为可 JSON 序列化的完整快照（含占卜、卦象、取用、追溯、分析）。"""
    casting = reading.casting
    return {
        "schema_version": 1,
        "casting": {
            "method": casting.method,
            "lines": [int(v) for v in casting.lines],
            "seed": casting.seed,
            "question": casting.question,
            "category": casting.category,
            "created_at": casting.created_at,
        },
        "primary": _hexagram_to_dict(reading.primary),
        "changed": _hexagram_to_dict(reading.changed) if reading.changed else None,
        "transforms": {k: _hexagram_to_dict(v) for k, v in reading.transforms.items()},
        "focus_texts": [
            {
                "hexagram_role": f.hexagram_role,
                "part": f.part,
                "line_no": f.line_no,
                "text": f.text,
                "primary": f.primary,
                "label": f.label,
            }
            for f in reading.focus_texts
        ],
        "trace": [
            {
                "step": t.step,
                "moving_count": t.moving_count,
                "rule_id": t.rule_id,
                "rule_text": t.rule_text,
                "citation": t.citation,
                "selections": list(t.selections),
            }
            for t in reading.trace
        ],
        "rule_profile_id": reading.rule_profile_id,
        "rule_profile_version": reading.rule_profile_version,
        "content_version": reading.content_version,
        "template_id": reading.template_id,
        "template_version": reading.template_version,
        "analysis": reading.analysis,
    }


def snapshot_to_reading(data: dict[str, Any]) -> Reading:
    """从快照无损还原 Reading；历史详情只用此函数，不重新起卦或重算规则。"""
    c = data["casting"]
    casting = Casting(
        method=str(c["method"]),
        lines=tuple(LineValue(int(v)) for v in c["lines"]),
        seed=c.get("seed"),
        question=c.get("question"),
        category=str(c.get("category", "general")),
        created_at=str(c["created_at"]),
    )
    focus = tuple(
        FocusText(
            hexagram_role=str(f["hexagram_role"]),
            part=str(f["part"]),
            line_no=f.get("line_no"),
            text=str(f["text"]),
            primary=bool(f["primary"]),
            label=str(f["label"]),
        )
        for f in data["focus_texts"]
    )
    trace = tuple(
        TraceStep(
            step=int(t["step"]),
            moving_count=int(t["moving_count"]),
            rule_id=str(t["rule_id"]),
            rule_text=str(t["rule_text"]),
            citation=str(t["citation"]),
            selections=tuple(str(s) for s in t["selections"]),
        )
        for t in data["trace"]
    )
    changed_raw = data.get("changed")
    return Reading(
        casting=casting,
        primary=_hexagram_from_dict(data["primary"]),
        changed=_hexagram_from_dict(changed_raw) if changed_raw else None,
        transforms={str(k): _hexagram_from_dict(v) for k, v in data["transforms"].items()},
        focus_texts=focus,
        trace=trace,
        rule_profile_id=str(data["rule_profile_id"]),
        rule_profile_version=str(data["rule_profile_version"]),
        content_version=str(data["content_version"]),
        template_id=data.get("template_id"),
        template_version=data.get("template_version"),
        analysis=data.get("analysis"),
    )


def snapshot_to_json(reading: Reading) -> str:
    import json

    return json.dumps(reading_to_snapshot(reading), ensure_ascii=False, indent=2)
