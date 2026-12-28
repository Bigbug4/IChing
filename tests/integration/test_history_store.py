# -*- coding: utf-8 -*-
"""历史库集成测试：持久化、筛选、收藏、快照不变性与损坏恢复。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from iching.services.app_service import AppService, CastRequest
from iching.services.history import HistoryRepository, HistoryStoreError


@pytest.fixture()
def repo(tmp_path: Path) -> HistoryRepository:
    return HistoryRepository(tmp_path / "iching.db")


def _make_reading(seed: int, question: str, category: str = "general"):
    return AppService().cast(CastRequest(question=question, category=category, seed_text=str(seed)))


def test_save_list_and_restore_equivalent(repo: HistoryRepository) -> None:
    r1 = _make_reading(42, "事业方向", "career")
    r2 = _make_reading(20261225, "学习节奏", "study")
    id1, id2 = repo.save(r1), repo.save(r2)
    assert id1 != id2
    items = repo.list()
    assert [i.id for i in items] == [id2, id1]
    assert items[0].question == "学习节奏"
    assert repo.get_reading(id1) == r1
    assert repo.get_reading(id2) == r2
    assert repo.get_reading("nonexistent") is None


def test_search_category_and_favorite_filters(repo: HistoryRepository) -> None:
    id1 = repo.save(_make_reading(42, "事业方向", "career"))
    id2 = repo.save(_make_reading(20261225, "学习节奏", "study"))
    assert len(repo.list(search="事业")) == 1
    assert repo.list(search="事业")[0].id == id1
    assert [i.id for i in repo.list(category="study")] == [id2]
    assert repo.list(favorite_only=True) == ()

    assert repo.toggle_favorite(id1) is True
    assert repo.toggle_favorite(id1, favorite=True) is True
    fav = repo.list(favorite_only=True)
    assert [i.id for i in fav] == [id1]
    assert fav[0].favorite and fav[0].favorited_at
    assert repo.toggle_favorite(id1, favorite=False) is False
    assert repo.list(favorite_only=True) == ()
    with pytest.raises(HistoryStoreError):
        repo.toggle_favorite("missing")


def test_detail_reads_snapshot_not_recalculated(repo: HistoryRepository, tmp_path: Path) -> None:
    reading = _make_reading(42, "快照测试")
    record_id = repo.save(reading)
    import sqlite3

    with sqlite3.connect(str(tmp_path / "iching.db")) as conn:
        row = conn.execute("SELECT snapshot_json FROM history WHERE id = ?", (record_id,)).fetchone()
    data = json.loads(str(row[0]))
    data["primary"]["judgment"] = "内容升级后旧记录仍显示此文本"
    with sqlite3.connect(str(tmp_path / "iching.db")) as conn:
        conn.execute(
            "UPDATE history SET snapshot_json = ? WHERE id = ?",
            (json.dumps(data, ensure_ascii=False), record_id),
        )
    restored = repo.get_reading(record_id)
    assert restored is not None and restored.primary.judgment == "内容升级后旧记录仍显示此文本"


def test_delete_and_clear(repo: HistoryRepository) -> None:
    id1 = repo.save(_make_reading(1, "A"))
    id2 = repo.save(_make_reading(2, "B"))
    assert repo.delete(id1) is True
    assert repo.delete(id1) is False
    assert [i.id for i in repo.list()] == [id2]
    assert repo.clear_all() == 1
    assert repo.list() == ()


def test_corrupt_database_is_backed_up_and_rebuilt(tmp_path: Path) -> None:
    db = tmp_path / "iching.db"
    db.write_bytes(b"not a sqlite database" * 20)
    repo = HistoryRepository(db)
    assert repo.corrupt_backup is not None and repo.corrupt_backup.is_file()
    assert repo.list() == ()
    assert len(repo.save(_make_reading(7, "重建后"))) > 0
