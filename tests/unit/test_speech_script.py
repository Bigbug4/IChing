# -*- coding: utf-8 -*-
"""朗读稿契约与音频配置单测（纯 Python，无 Qt / Android 依赖）。"""

from __future__ import annotations

import ast
from pathlib import Path

from iching.services import speech_script
from iching.services.app_service import AppService, CastRequest
from iching.services.learning import BASIC_SECTIONS, LearningService
from iching.services.settings import SettingsService


def _reading():
    return AppService().cast(CastRequest(method="coins3", rule_profile_id="zhuxi", seed_text="42"))


def test_reading_script_matches_seed42_golden() -> None:
    reading = _reading()
    script = speech_script.speech_script_for_reading(reading)
    assert script["title"] == "第26卦 山天大畜"
    segments = {item["id"]: item["text"] for item in script["segments"]}
    assert "山天大畜" in segments["summary"]
    assert "共 0 个动爻" not in segments["summary"]  # 静卦不念动爻
    assert reading.focus_texts[0].text in segments["focus_1"]
    assert reading.primary.judgment in segments["judgment"]
    assert reading.primary.translation in segments["translation"]
    assert reading.primary.insight in segments["insight"]
    assert all(item["text"] and item["label"] and item["id"] for item in script["segments"])
    # 结果页不朗读六爻全文（完整经文由学习阅读器播报）
    assert not any(key.startswith("lines_") for key in segments)


def test_reading_script_category_analysis() -> None:
    service = AppService()
    reading = service.cast(CastRequest(method="coins3", seed_text="42"))
    script = speech_script.speech_script_for_reading(
        reading, service.with_category(reading, "career").analysis
    )
    analysis = next(item["text"] for item in script["segments"] if item["id"] == "analysis")
    expected = service.with_category(reading, "career").analysis or {}
    assert str(expected.get("intro", ""))[:10] in analysis
    assert "观察视角" in analysis


def test_learning_detail_and_basics_scripts() -> None:
    service = AppService()
    detail = LearningService(service.bundle.catalog).detail("111111", mark_read=False)
    script = speech_script.speech_script_for_learning_detail(detail)
    assert script["title"] == "第1卦 乾为天"
    ids = [item["id"] for item in script["segments"]]
    assert ids == ["summary", "judgment", "lines_1", "lines_2", "translation", "insight", "use"]
    joined = " ".join(item["text"] for item in script["segments"])
    assert detail.hexagram.judgment in joined
    assert detail.hexagram.lines[0] in joined
    assert detail.hexagram.lines[5] in joined

    basics = speech_script.speech_script_for_basics()
    assert len(basics["segments"]) == len(BASIC_SECTIONS)
    assert all(BASIC_SECTIONS[i][0] in basics["segments"][i]["text"] for i in range(len(BASIC_SECTIONS)))
    assert "试听" in speech_script.speech_preview_script()["segments"][0]["label"]


def test_audio_settings_defaults_clamping_and_persistence(tmp_path: Path) -> None:
    settings = SettingsService(tmp_path / "config.ini")
    assert settings.sound_enabled is True
    assert settings.sfx_volume == 0.7
    assert settings.speech_rate == 1.0
    assert settings.speech_voice == ""

    settings.set_audio_config(sound_enabled=False, sfx_volume=9.0, speech_rate=0.1, speech_voice=" Microsoft Huihui ")
    reloaded = SettingsService(tmp_path / "config.ini")
    assert reloaded.sound_enabled is False
    assert reloaded.sfx_volume == 1.0
    assert reloaded.speech_rate == 0.6
    assert reloaded.speech_voice == "Microsoft Huihui"

    reloaded.set_audio_config(sfx_volume=-1.0, speech_rate=9.9)
    assert reloaded.sfx_volume == 0.0
    assert reloaded.speech_rate == 1.6


def test_speech_script_has_no_qt_or_network_imports() -> None:
    root = Path(__file__).resolve().parents[2] / "src" / "iching" / "services"
    tree = ast.parse((root / "speech_script.py").read_text(encoding="utf-8"))
    forbidden = {"PySide6", "socket", "urllib", "http", "httpx", "requests", "sqlite3"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name.split(".")[0] not in forbidden for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden
