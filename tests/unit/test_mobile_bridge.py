# -*- coding: utf-8 -*-
"""移动端 JSON 桥接层单测（无需 Android 环境，直接验证契约与核心复用）。"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path

import pytest

from iching.mobile import bridge


@pytest.fixture(autouse=True)
def _isolated_bridge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """每个用例使用独立数据目录，并恢复被 bootstrap 写入的环境变量。"""
    old_data = os.environ.get("ICHING_DATA_DIR")
    old_config = os.environ.get("ICHING_CONFIG_DIR")
    monkeypatch.setattr(bridge, "_ctx", bridge._Context())
    result = json.loads(
        bridge.handle(
            "bootstrap",
            json.dumps(
                {
                    "data_dir": str(tmp_path / "data"),
                    "config_dir": str(tmp_path / "config"),
                }
            ),
        )
    )
    assert result["ok"], result
    yield result["data"]
    bridge._ctx = bridge._Context()
    for key, old in (("ICHING_DATA_DIR", old_data), ("ICHING_CONFIG_DIR", old_config)):
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old


def call(method: str, payload: dict | None = None) -> dict:
    return json.loads(bridge.handle(method, json.dumps(payload) if payload is not None else None))


def test_bootstrap_reports_content_and_metadata(_isolated_bridge: dict) -> None:
    meta = _isolated_bridge
    assert meta["hexagram_count"] == 64
    assert meta["content_version"] == "1.0.0"
    assert meta["footer"] == "娱乐与文化参考 · 非科学决策依据"
    assert [m["id"] for m in meta["methods"]] == ["coins3", "random_bits"]
    assert [c["id"] for c in meta["categories"]][:2] == ["general", "career"]
    # 默认太乙/朱熹规则与默认关闭的在线配置
    assert meta["settings"]["default_method"] == "coins3"
    assert meta["settings"]["default_rule"] == "zhuxi"
    assert meta["settings"]["online_enabled"] is False
    assert "api_key" not in json.dumps(meta).lower().replace("key_ref", "")


def test_smoke_test_returns_golden_vector() -> None:
    result = call("smoke_test")
    assert result["ok"], result
    checks = result["data"]["checks"]
    assert checks["seed42_primary"] == "山天大畜"
    assert checks["seed42_number"] == 26
    assert checks["seed42_lines"] == [7, 7, 7, 8, 8, 7]


def test_cast_requires_bootstrap() -> None:
    saved = bridge._ctx
    bridge._ctx = bridge._Context()
    try:
        result = call("cast", {"seed_text": "42"})
    finally:
        bridge._ctx = saved
    assert result["ok"] is False
    assert result["error"]["code"] == "not_initialized"


def test_cast_seed_is_reproducible_and_invalid_seed_is_reported() -> None:
    first = call("cast", {"question": "项目推进", "category": "career", "seed_text": "42"})
    second = call("cast", {"question": "项目推进", "category": "career", "seed_text": "42"})
    assert first["ok"] and second["ok"]
    assert first["data"]["reading"]["primary"]["name"] == "山天大畜"
    assert first["data"]["reading"]["casting"]["lines"] == [7, 7, 7, 8, 8, 7]
    assert first["data"]["reading"] == second["data"]["reading"]

    bad = call("cast", {"seed_text": "abc"})
    assert bad["ok"] is False
    assert bad["error"]["code"] == "invalid_request"


def test_history_favorite_export_roundtrip() -> None:
    reading = call("cast", {"question": "测试历史", "seed_text": "42", "category": "wealth"})["data"]["reading"]
    saved = call("history_save", {"reading": reading})
    assert saved["ok"]
    record_id = saved["data"]["id"]

    items = call("history_list", {"limit": 10})["data"]["items"]
    assert [(i["id"], i["primary_name"], i["favorite"]) for i in items] == [
        (record_id, "山天大畜", False)
    ]

    assert call("history_favorite", {"id": record_id, "favorite": True})["data"]["favorite"] is True
    favorites = call("history_list", {"favorite_only": True})["data"]["items"]
    assert [i["id"] for i in favorites] == [record_id]

    loaded = call("history_get", {"id": record_id})["data"]["reading"]
    assert loaded["primary"]["name"] == "山天大畜"
    assert loaded["analysis"]["category"] == "wealth"

    export = call("render_export", {"reading": reading, "fmt": "html"})["data"]
    assert export["filename"].endswith(".html")
    assert export["mime"] == "text/html"
    assert "<!DOCTYPE html>" in export["content"]

    assert call("history_delete", {"id": record_id})["data"]["deleted"] is True
    assert call("history_list")["data"]["items"] == []
    assert call("history_get", {"id": record_id})["error"]["code"] == "not_found"


def test_settings_roundtrip_and_disclaimer() -> None:
    updated = call(
        "settings_set",
        {
            "default_method": "random_bits",
            "default_rule": "nanjinhui",
            "default_category": "study",
            "online_enabled": False,
            "online_endpoint": "https://api.example.com/v1/chat/completions",
            "online_model": "demo-model",
        },
    )
    assert updated["ok"]
    assert updated["data"]["default_method"] == "random_bits"
    assert updated["data"]["default_rule"] == "nanjinhui"
    assert updated["data"]["default_category"] == "study"
    assert updated["data"]["online_enabled"] is False

    accepted = call("accept_disclaimer")
    assert accepted["data"]["disclaimer_accepted"] is True


def test_error_envelope_for_bad_payloads() -> None:
    assert call("unknown_method")["error"]["code"] == "unknown_method"
    assert json.loads(bridge.handle("cast", "{bad"))["error"]["code"] == "invalid_json"
    assert json.loads(bridge.handle("cast", "[1,2]"))["error"]["code"] == "invalid_json"
    assert call("history_get", {})["error"]["code"] == "invalid_argument"
    assert call("render_export", {"fmt": "pdf"})["error"]["code"] == "invalid_argument"


def test_bridge_has_no_qt_or_network_imports() -> None:
    root = Path(__file__).resolve().parents[2] / "src" / "iching" / "mobile"
    forbidden = {"PySide6", "socket", "urllib", "http", "httpx", "requests"}
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, path
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, path
