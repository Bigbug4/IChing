# -*- coding: utf-8 -*-
"""核心编排端到端与核心层隔离性测试。"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from iching.core.casting import perform_casting
from iching.core.reading import render_reading_text

CORE_DIR = Path(__file__).resolve().parents[2] / "src" / "iching" / "core"
FORBIDDEN_IMPORTS = {"PySide6", "PyQt6", "sqlite3", "urllib", "http", "httpx", "requests", "keyring"}


def test_build_and_render_full_reading(builder):
    casting = perform_casting("coins3", seed=20261225, question="项目推进节奏", category="career")
    reading = builder.build(casting)
    assert reading.primary.name == "天风姤"
    assert reading.changed is not None
    assert len(reading.casting.moving_positions) == 1
    assert len(reading.focus_texts) == 1 and reading.focus_texts[0].primary is True
    assert set(reading.transforms) == {"cuo", "zong", "hu"}
    assert reading.trace[0].citation

    enriched = builder.with_analysis(reading, "career")
    assert enriched.template_id == "career"
    assert enriched.analysis["title"] == "事业视角"

    text = render_reading_text(enriched)
    assert "【本卦】第44卦 天风姤" in text or "【本卦】" in text
    assert "【之卦】" in text
    assert "【取用规则】zhuxi" in text
    assert "【取用文本】" in text


def test_reading_snapshot_is_json_serializable(builder):
    reading = builder.with_analysis(builder.build(perform_casting("coins3", seed=42)), "general")
    payload = {
        "method": reading.casting.method,
        "lines": reading.casting.line_values_csv,
        "moving": reading.casting.moving_csv,
        "primary_key": reading.primary.key,
        "changed_key": reading.changed.key if reading.changed else None,
        "rule": f"{reading.rule_profile_id}@{reading.rule_profile_version}",
        "focus": [{"label": f.label, "text": f.text, "primary": f.primary} for f in reading.focus_texts],
        "trace": [t.__dict__ for t in reading.trace],
        "analysis": reading.analysis,
    }
    restored = json.loads(json.dumps(payload, ensure_ascii=False))
    assert restored["primary_key"] == reading.primary.key
    assert restored["focus"] == payload["focus"]
    assert restored["analysis"]["template_id"] == "general"


def test_core_has_no_gui_db_or_network_imports():
    violations = []
    for path in sorted(CORE_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in FORBIDDEN_IMPORTS:
                        violations.append((path.name, alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                if root in FORBIDDEN_IMPORTS or root in ("iching.data", "iching.services", "iching.ui"):
                    violations.append((path.name, node.module))
    assert violations == [], violations
