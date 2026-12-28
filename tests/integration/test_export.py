# -*- coding: utf-8 -*-
"""导出集成测试：三格式回读等价、HTML 转义、免责声明与密钥不泄露。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from iching.services.app_service import AppService, CastRequest, DISCLAIMER_TEXT, FOOTER_TEXT
from iching.services.export import ExportService, sanitize_filename
from iching.services.snapshot import snapshot_to_reading


@pytest.fixture()
def reading():
    return AppService().cast(
        CastRequest(question="<script>alert('x')</script> 投资节奏", category="wealth", seed_text="42")
    )


@pytest.mark.parametrize("fmt", ["md", "html", "json"])
def test_export_formats_and_disclaimers(reading, tmp_path: Path, fmt: str) -> None:
    path = ExportService(tmp_path).export(reading, fmt)
    assert path.is_file() and path.suffix == "." + fmt
    assert reading.primary.name in path.name
    text = path.read_text(encoding="utf-8")
    assert FOOTER_TEXT in text
    assert DISCLAIMER_TEXT in text


def test_html_escapes_user_input(reading, tmp_path: Path) -> None:
    path = ExportService(tmp_path).export(reading, "html")
    text = path.read_text(encoding="utf-8")
    assert "<script>alert('x')</script>" not in text
    assert "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;" in text


def test_json_roundtrip_equals_reading(reading, tmp_path: Path) -> None:
    path = ExportService(tmp_path).export(reading, "json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot_to_reading(data) == reading
    assert data["disclaimer"] == DISCLAIMER_TEXT


def test_export_whitelist_contains_no_secrets(reading, tmp_path: Path) -> None:
    service = ExportService(tmp_path)
    combined = ""
    for fmt in ("md", "html", "json"):
        combined += service.export(reading, fmt).read_text(encoding="utf-8")
    for token in ("api_key", "secret", "token", "password", "Authorization"):
        assert token not in combined


def test_sanitize_filename_and_invalid_format(reading, tmp_path: Path) -> None:
    assert sanitize_filename('a/b:c*?"<d>|e') == "a_b_c____d__e"
    assert sanitize_filename("...") == "卦象"
    with pytest.raises(ValueError, match="不支持"):
        ExportService(tmp_path).export(reading, "pdf")
