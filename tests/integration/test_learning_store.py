# -*- coding: utf-8 -*-
"""学习库持久化、快照不变性、导出与隔离性集成测试。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from iching.data.loader import ContentBundle
from iching.services.history import HistoryRepository
from iching.services.learning import (
    LEARNING_DISCLAIMER,
    LearningService,
    LearningStore,
    LearningStoreError,
)


def _service(bundle: ContentBundle, tmp_path: Path, version: str = "1.0.0") -> LearningService:
    return LearningService(
        bundle.catalog,
        store=LearningStore(tmp_path / "learning.db"),
        content_version=version,
    )


def test_bookmarks_notes_progress_persist(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path)
    key = bundle.catalog.by_number(1).key
    detail = svc.detail(key)
    assert detail.is_read and detail.read_count == 1
    assert svc.toggle_bookmark(key) is True
    note = svc.add_note(key, "乾卦六爻皆阳，注意<script>alert(1)</script>转义")
    assert svc.detail(key).read_count == 2
    assert svc.detail(key).bookmarked is True

    restarted = _service(bundle, tmp_path)
    d = restarted.detail(key)
    assert d.bookmarked is True
    assert len(d.notes) == 1 and d.notes[0].text == note.text
    assert d.read_count == 4
    assert restarted.stats().bookmarks == 1 and restarted.stats().notes == 1
    assert restarted.delete_note(note.id) is True
    assert _service(bundle, tmp_path).detail(key).notes == ()
    assert restarted.toggle_bookmark(key) is False


def test_note_validation(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path)
    key = bundle.catalog.by_number(2).key
    with pytest.raises(LearningStoreError, match="不能为空"):
        svc.add_note(key, "   ")
    with pytest.raises(LearningStoreError, match="2000"):
        svc.add_note(key, "字" * 2001)


def test_quiz_attempts_wrong_review_and_version_snapshot(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path, "1.0.0")
    key_q = next(q for q in svc.questions(["key_to_name"]) if q.hex_key == "000000")
    wrong = next(o for o in key_q.options if o != key_q.answer)
    assert svc.submit_answer(key_q, wrong).correct is False
    correct = svc.submit_answer(key_q, key_q.answer)
    assert correct.correct and correct.answer == key_q.answer
    assert svc.stats().total_attempts == 2 and svc.stats().correct_attempts == 1
    assert svc.wrong_questions() == ()

    bad_q = next(q for q in svc.questions(["upper_lower"]) if q.hex_key == "111000")
    svc.submit_answer(bad_q, next(o for o in bad_q.options if o != bad_q.answer))
    assert bad_q.id in svc.stats().wrong_question_ids
    assert bad_q in svc.wrong_questions()

    # 内容版本升级：题目 id 更新，但旧答题记录快照保持原样
    upgraded = _service(bundle, tmp_path, "2.0.0")
    assert key_q.id not in {q.id for q in upgraded.questions()}
    assert upgraded.stats().total_attempts == 3
    with sqlite3.connect(str(tmp_path / "learning.db")) as conn:
        rows = conn.execute(
            "SELECT prompt, answer, content_version FROM quiz_attempt ORDER BY id LIMIT 1"
        ).fetchall()
    assert rows[0][2] == "1.0.0"
    assert rows[0][0] == key_q.prompt and rows[0][1] == key_q.answer


def test_learning_does_not_touch_history_db(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path)
    svc.detail(bundle.catalog.by_number(1).key)
    svc.toggle_bookmark(bundle.catalog.by_number(1).key)
    svc.add_note(bundle.catalog.by_number(1).key, "学习笔记")
    q = svc.questions(limit=1)[0]
    svc.submit_answer(q, q.answer)
    history = HistoryRepository(tmp_path / "iching.db")
    assert history.list() == ()


def test_relation_stats_computed_by_engine(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path)
    stats = svc.relation_stats()
    assert len(stats.self_zong_keys) == 8
    assert stats.zong_pairs == 36  # 8 自综 + 28 对综
    assert stats.cuo_pairs == 32
    assert stats.total == 64
    rel = svc.relations_for("010101")
    assert set(rel) == {"cuo", "zong", "hu"}


def test_export_notes_escapes_html_and_keeps_disclaimer(bundle: ContentBundle, tmp_path: Path) -> None:
    svc = _service(bundle, tmp_path)
    key = bundle.catalog.by_number(1).key
    svc.toggle_bookmark(key)
    svc.add_note(key, "笔记 <script>alert('x')</script> & 测试")
    md = svc.render_notes("md")
    html_text = svc.render_notes("html")
    assert LEARNING_DISCLAIMER in md and LEARNING_DISCLAIMER in html_text
    assert "乾为天" in md and "乾为天" in html_text
    assert "<script>" not in html_text and "&lt;script&gt;" in html_text
    assert "api_key" not in md and "api_key" not in html_text
    out = svc.export_notes("html", tmp_path / "导出")
    assert out.is_file() and "<!DOCTYPE html>" in out.read_text(encoding="utf-8")


def test_corrupt_learning_db_is_backed_up(bundle: ContentBundle, tmp_path: Path) -> None:
    db = tmp_path / "learning.db"
    db.write_bytes(b"NOT A SQLITE DATABASE" * 20)
    svc = LearningService(bundle.catalog, store=LearningStore(db), content_version="1.0.0")
    assert svc.store.corrupt_backup is not None
    assert svc.store.corrupt_backup.exists()
    assert svc.search("乾为天")
