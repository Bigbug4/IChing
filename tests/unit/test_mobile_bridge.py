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


def test_history_clear_removes_all_records() -> None:
    for seed in ("42", "7"):
        reading = call("cast", {"seed_text": seed})["data"]["reading"]
        assert call("history_save", {"reading": reading})["ok"]
    assert len(call("history_list")["data"]["items"]) == 2
    assert call("history_clear")["data"]["deleted"] == 2
    assert call("history_list")["data"]["items"] == []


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


# --------------------------------------------------------------------------- #
# 学习模块桥接（M4）
# --------------------------------------------------------------------------- #


def test_learning_basics_and_search() -> None:
    basics = call("learning_basics")
    assert basics["ok"], basics
    data = basics["data"]
    assert len(data["sections"]) == 5
    assert data["sections"][0]["title"].startswith("一、阴阳与爻")
    assert "文化学习参考 · 非占卜结论" in data["disclaimer"]

    everything = call("learning_search", {"query": ""})["data"]
    assert everything["total"] == 64
    assert len(everything["items"]) == 64
    assert everything["items"][0]["key"] == "111111"
    assert everything["items"][0]["name"] == "乾为天"

    by_number = call("learning_search", {"query": "26", "field": "number"})["data"]["items"]
    assert [h["name"] for h in by_number] == ["山天大畜"]
    by_trigram = call("learning_search", {"query": "乾", "field": "trigram"})["data"]["items"]
    assert any(h["name"] == "乾为天" for h in by_trigram)
    assert call("learning_search", {"query": "x", "field": "bogus"})["error"]["code"] == "invalid_request"


def test_learning_detail_bookmark_and_notes() -> None:
    detail = call("learning_detail", {"hex_key": "111111"})["data"]
    assert detail["hexagram"]["name"] == "乾为天"
    assert detail["hexagram"]["lines"][0].startswith("初九：")
    assert detail["transforms"]["cuo"]["key"] == "000000"
    assert detail["transforms"]["zong"]["key"] == "111111"
    assert detail["transforms"]["hu"]["key"] == "111111"
    assert detail["is_read"] is True
    assert detail["read_count"] == 1
    assert detail["bookmarked"] is False

    toggled = call("learning_bookmark", {"hex_key": "111111"})["data"]
    assert toggled["bookmarked"] is True
    explicit = call("learning_bookmark", {"hex_key": "111111", "enabled": False})["data"]
    assert explicit["bookmarked"] is False

    added = call("learning_note_add", {"hex_key": "111111", "text": "  天行健  "})
    assert added["ok"], added
    note = added["data"]["note"]
    assert note["text"] == "天行健"
    assert note["id"] > 0

    again = call("learning_detail", {"hex_key": "111111", "mark_read": False})["data"]
    assert [n["text"] for n in again["notes"]] == ["天行健"]
    assert again["read_count"] == 1

    empty = call("learning_note_add", {"hex_key": "111111", "text": "   "})
    assert empty["ok"] is False
    assert empty["error"]["code"] == "invalid_request"

    assert call("learning_note_delete", {"note_id": note["id"]})["data"]["deleted"] is True
    assert call("learning_note_delete", {"note_id": note["id"]})["data"]["deleted"] is False
    assert call("learning_detail", {"hex_key": "111111"})["data"]["notes"] == []
    assert call("learning_detail", {"hex_key": "999999"})["error"]["code"] == "invalid_request"


def test_learning_relations_match_engine() -> None:
    qian = call("learning_relations", {"hex_key": "111111"})["data"]
    assert qian["current"]["name"] == "乾为天"
    assert qian["relations"]["cuo"]["key"] == "000000"
    assert qian["relations"]["zong"]["key"] == "111111"
    stats = qian["stats"]
    assert stats["total"] == 64
    assert stats["cuo_pairs"] == 32
    assert stats["zong_pairs"] == 36
    self_zong = {h["name"] for h in stats["self_zong"]}
    assert {"乾为天", "坤为地", "坎为水", "离为火", "山雷颐", "泽风大过", "风泽中孚", "雷山小过"} == self_zong

    # 泰 ↔ 否 互为综卦
    tai = call("learning_relations", {"hex_key": "000111"})["data"]
    assert tai["current"]["name"] == "地天泰"
    assert tai["relations"]["zong"]["name"] == "天地否"


def test_learning_quiz_answer_wrong_review_and_stats() -> None:
    quiz = call("learning_quiz", {"kinds": ["key_to_name"], "limit": 5})["data"]
    questions = quiz["questions"]
    assert len(questions) == 5
    assert all("answer" not in q and "explanation" not in q for q in questions)
    assert len({q["kind"] for q in questions}) == 1
    # 同内容版本下题目与选项完全可复现
    repeat = call("learning_quiz", {"kinds": ["key_to_name"], "limit": 5})["data"]["questions"]
    assert repeat == questions

    first = questions[0]
    correct = call("learning_answer", {"question_id": first["id"], "chosen": first["options"][0]})
    result = correct["data"]
    assert result["answer"] in first["options"]
    assert result["explanation"]
    wrong_option = next(o for o in first["options"] if o != result["answer"])
    wrong = call("learning_answer", {"question_id": first["id"], "chosen": wrong_option})["data"]
    assert wrong["correct"] is False
    assert wrong["answer"] == result["answer"]

    stats = call("learning_stats")["data"]
    assert stats["total_attempts"] == 2
    assert stats["correct_attempts"] + 0 == (1 if result["correct"] else 0)

    review = call("learning_wrong")["data"]["questions"]
    assert [q["id"] for q in review] == [first["id"]]
    assert call("learning_answer", {"question_id": first["id"], "chosen": "不存在"})["error"]["code"] == "invalid_request"
    assert call("learning_answer", {"question_id": "nope", "chosen": "x"})["error"]["code"] == "not_found"


def test_learning_export_and_clear() -> None:
    call("learning_bookmark", {"hex_key": "111111", "enabled": True})
    call("learning_note_add", {"hex_key": "111111", "text": "学习笔记内容"})
    md = call("learning_export", {"fmt": "md"})["data"]
    assert md["filename"].endswith(".md")
    assert "学习笔记内容" in md["content"]
    assert "乾为天" in md["content"]
    html = call("learning_export", {"fmt": "html"})["data"]
    assert html["mime"] == "text/html"
    assert "学习笔记内容" in html["content"]

    assert call("learning_clear")["data"]["cleared"] is True
    stats = call("learning_stats")["data"]
    assert stats["bookmarks"] == 0 and stats["notes"] == 0 and stats["read_hexagrams"] == 0


def test_learning_is_isolated_from_divination_history(_isolated_bridge: dict, tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    call("learning_detail", {"hex_key": "111111"})
    call("learning_bookmark", {"hex_key": "111111", "enabled": True})
    call("learning_note_add", {"hex_key": "111111", "text": "仅学习库"})
    assert call("history_list")["data"]["items"] == []
    assert (data_dir / "learning.db").is_file()
    assert (data_dir / "iching.db").is_file()

    # 占卜历史不会出现在学习库，反之亦然
    reading = call("cast", {"seed_text": "42"})["data"]["reading"]
    call("history_save", {"reading": reading})
    assert len(call("history_list")["data"]["items"]) == 1
    assert call("learning_stats")["data"]["notes"] == 1
    assert call("history_get", {"id": "missing"})["error"]["code"] == "not_found"


def test_learning_requires_bootstrap() -> None:
    saved = bridge._ctx
    bridge._ctx = bridge._Context()
    try:
        result = call("learning_search", {"query": "乾"})
    finally:
        bridge._ctx = saved
    assert result["ok"] is False
    assert result["error"]["code"] == "not_initialized"


def test_online_enhance_degrades_without_network_when_disabled_or_misconfigured() -> None:
    # 默认关闭：不发请求，直接返回可展示的离线降级结果
    disabled = call("online_test", {"endpoint": "https://api.example.com/v1", "model": "m", "api_key": "k"})
    assert disabled["ok"] and disabled["data"]["ok"] is False
    assert disabled["data"]["error_code"] == "disabled"

    # 非 https 端点被拒绝
    bad_url = call(
        "online_test",
        {"enabled": True, "endpoint": "http://api.example.com/v1", "model": "m", "api_key": "k"},
    )
    assert bad_url["data"]["error_code"] == "invalid_config"

    # 缺少密钥时不联网，仅返回 no_key
    no_key = call(
        "online_test",
        {"enabled": True, "endpoint": "https://api.example.com/v1", "model": "m", "api_key": ""},
    )
    assert no_key["data"]["error_code"] == "no_key"

    # 增强结果不写入任何配置文件，密钥不出现在响应里
    reading = call("cast", {"seed_text": "42"})["data"]["reading"]
    result = call(
        "online_enhance",
        {"reading": reading, "enabled": True, "endpoint": "https://api.example.com/v1", "model": "m", "api_key": ""},
    )
    assert result["ok"] and result["data"]["error_code"] == "no_key"
    assert "api_key" not in json.dumps(result)
    assert call("online_enhance", {"reading": "bad"})["error"]["code"] == "invalid_argument"


def test_audio_settings_and_speech_scripts() -> None:
    initial = call("settings_get")["data"]
    assert initial["sound_enabled"] is True
    assert initial["sfx_volume"] == 0.7
    assert initial["speech_rate"] == 1.0

    updated = call(
        "settings_set",
        {
            "sound_enabled": False,
            "sfx_volume": 0.4,
            "speech_rate": 1.2,
            "speech_voice": "Test Voice",
        },
    )
    assert updated["ok"] and updated["data"]["sound_enabled"] is False
    assert updated["data"]["sfx_volume"] == 0.4
    assert updated["data"]["speech_rate"] == 1.2
    assert updated["data"]["speech_voice"] == "Test Voice"
    assert call("settings_set", {"sound_enabled": "maybe"})["error"]["code"] == "invalid_argument"

    reading = call("cast", {"seed_text": "42"})["data"]["reading"]
    saved = call("history_save", {"reading": reading})["data"]
    script = call("speech_reading", {"id": saved["id"], "category": "career"})["data"]
    assert script["title"] == "第26卦 山天大畜"
    assert any(item["id"] == "analysis" for item in script["segments"])

    by_snapshot = call("speech_reading", {"reading": reading})["data"]
    assert by_snapshot["title"] == "第26卦 山天大畜"
    assert call("speech_reading", {"id": "missing"})["error"]["code"] == "not_found"
    assert call("speech_reading", {})["error"]["code"] == "invalid_argument"

    detail = call("speech_learning_detail", {"key": "111111"})["data"]
    assert detail["title"] == "第1卦 乾为天"
    assert any(item["id"] == "lines_1" for item in detail["segments"])
    assert call("speech_learning_detail", {"key": "bad"})["ok"] is False

    basics = call("speech_basics")["data"]
    assert basics["title"] == "易经基础入门" and len(basics["segments"]) == 5
    assert "试听" in call("speech_preview")["data"]["segments"][0]["label"]


def test_audio_settings_and_speech_scripts() -> None:
    initial = call("settings_get")["data"]
    assert initial["sound_enabled"] is True
    assert initial["sfx_volume"] == 0.7
    assert initial["speech_rate"] == 1.0

    updated = call(
        "settings_set",
        {
            "sound_enabled": False,
            "sfx_volume": 0.4,
            "speech_rate": 1.2,
            "speech_voice": "Test Voice",
        },
    )
    assert updated["ok"] and updated["data"]["sound_enabled"] is False
    assert updated["data"]["sfx_volume"] == 0.4
    assert updated["data"]["speech_rate"] == 1.2
    assert updated["data"]["speech_voice"] == "Test Voice"
    assert call("settings_set", {"sound_enabled": "maybe"})["error"]["code"] == "invalid_argument"

    reading = call("cast", {"seed_text": "42"})["data"]["reading"]
    saved = call("history_save", {"reading": reading})["data"]
    script = call("speech_reading", {"id": saved["id"], "category": "career"})["data"]
    assert script["title"] == "第26卦 山天大畜"
    assert any(item["id"] == "analysis" for item in script["segments"])

    by_snapshot = call("speech_reading", {"reading": reading})["data"]
    assert by_snapshot["title"] == "第26卦 山天大畜"
    assert call("speech_reading", {"id": "missing"})["error"]["code"] == "not_found"
    assert call("speech_reading", {})["error"]["code"] == "invalid_argument"

    detail = call("speech_learning_detail", {"key": "111111"})["data"]
    assert detail["title"] == "第1卦 乾为天"
    assert any(item["id"] == "lines_1" for item in detail["segments"])
    assert call("speech_learning_detail", {"key": "bad"})["ok"] is False

    basics = call("speech_basics")["data"]
    assert basics["title"] == "易经基础入门" and len(basics["segments"]) == 5
    assert "试听" in call("speech_preview")["data"]["segments"][0]["label"]
