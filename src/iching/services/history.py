# -*- coding: utf-8 -*-
"""SQLite 历史记录与收藏仓库（单用户，快照不变性）。"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..core.models import Reading, now_iso
from .snapshot import reading_to_snapshot, snapshot_to_reading

SCHEMA_VERSION = 1


class HistoryStoreError(RuntimeError):
    """历史库不可用或损坏。"""


def default_data_dir() -> Path:
    override = os.environ.get("ICHING_DATA_DIR")
    base = Path(override) if override else Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return base / "IChing"


@dataclass(frozen=True)
class HistorySummary:
    id: str
    created_at: str
    question: Optional[str]
    category: str
    primary_key: str
    primary_name: str
    changed_name: str
    moving_csv: str
    favorite: bool
    favorited_at: Optional[str]


class HistoryRepository:
    """历史记录持久化；详情始终从 snapshot_json 还原。"""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_data_dir() / "iching.db"
        self.corrupt_backup: Optional[Path] = None
        self._initialize()

    _DDL = (
        """
        CREATE TABLE IF NOT EXISTS history (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            question TEXT,
            category TEXT NOT NULL,
            method TEXT NOT NULL,
            seed INTEGER,
            primary_key TEXT NOT NULL,
            primary_name TEXT NOT NULL,
            changed_key TEXT,
            changed_name TEXT NOT NULL DEFAULT '',
            moving_csv TEXT NOT NULL,
            line_values_csv TEXT NOT NULL,
            rule_profile_id TEXT NOT NULL,
            rule_profile_version TEXT NOT NULL,
            template_id TEXT,
            template_version TEXT,
            content_version TEXT NOT NULL,
            app_version TEXT NOT NULL,
            favorite INTEGER NOT NULL DEFAULT 0,
            favorited_at TEXT,
            schema_version INTEGER NOT NULL,
            snapshot_json TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_history_created ON history(created_at DESC)",
    )

    @contextmanager
    def _connection(self):
        """确保 Windows 下每次操作后显式关闭连接，避免占用数据库文件。"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._connection() as conn:
                for ddl in self._DDL:
                    conn.execute(ddl)
        except sqlite3.DatabaseError:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = self.db_path.with_name(f"iching.db.corrupt-{stamp}")
            os.replace(self.db_path, backup)
            self.corrupt_backup = backup
            with self._connection() as conn:
                for ddl in self._DDL:
                    conn.execute(ddl)

    def save(self, reading: Reading, app_version: str = "0.1.0") -> str:
        """保存一条解读快照，返回记录 id。"""
        record_id = uuid.uuid4().hex
        c = reading.casting
        snapshot_json = json.dumps(reading_to_snapshot(reading), ensure_ascii=False)
        values = (
            record_id,
            c.created_at,
            c.question,
            c.category,
            c.method,
            c.seed,
            reading.primary.key,
            reading.primary.name,
            reading.changed.key if reading.changed else None,
            reading.changed.name if reading.changed else "",
            c.moving_csv,
            c.line_values_csv,
            reading.rule_profile_id,
            reading.rule_profile_version,
            reading.template_id,
            reading.template_version,
            reading.content_version,
            app_version,
            0,
            None,
            SCHEMA_VERSION,
            snapshot_json,
        )
        try:
            with self._connection() as conn:
                conn.execute(
                    """
                    INSERT INTO history VALUES (
                        ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
                    )
                    """,
                    values,
                )
        except sqlite3.Error as exc:
            raise HistoryStoreError(f"保存历史失败: {exc}") from exc
        return record_id

    @staticmethod
    def _to_summary(row: sqlite3.Row) -> HistorySummary:
        return HistorySummary(
            id=str(row["id"]),
            created_at=str(row["created_at"]),
            question=row["question"],
            category=str(row["category"]),
            primary_key=str(row["primary_key"]),
            primary_name=str(row["primary_name"]),
            changed_name=str(row["changed_name"] or ""),
            moving_csv=str(row["moving_csv"]),
            favorite=bool(row["favorite"]),
            favorited_at=row["favorited_at"],
        )

    def list(
        self,
        *,
        search: Optional[str] = None,
        category: Optional[str] = None,
        favorite_only: bool = False,
        limit: int = 500,
    ) -> tuple[HistorySummary, ...]:
        clauses: list[str] = []
        params: list[object] = []
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(question LIKE ? OR primary_name LIKE ? OR changed_name LIKE ?)")
            params.extend([like, like, like])
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if favorite_only:
            clauses.append("favorite = 1")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        order = (
            "favorited_at DESC, created_at DESC, rowid DESC"
            if favorite_only
            else "created_at DESC, rowid DESC"
        )
        sql = f"SELECT * FROM history{where} ORDER BY {order} LIMIT ?"
        params.append(limit)
        try:
            with self._connection() as conn:
                rows = conn.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            raise HistoryStoreError(f"读取历史失败: {exc}") from exc
        return tuple(self._to_summary(r) for r in rows)

    def get_reading(self, record_id: str) -> Optional[Reading]:
        try:
            with self._connection() as conn:
                row = conn.execute(
                    "SELECT snapshot_json FROM history WHERE id = ?", (record_id,)
                ).fetchone()
        except sqlite3.Error as exc:
            raise HistoryStoreError(f"读取快照失败: {exc}") from exc
        if row is None:
            return None
        return snapshot_to_reading(json.loads(str(row["snapshot_json"])))

    def toggle_favorite(self, record_id: str, favorite: Optional[bool] = None) -> bool:
        """切换或设定收藏状态，返回更新后的状态；记录不存在时抛 HistoryStoreError。"""
        with self._connection() as conn:
            row = conn.execute("SELECT favorite FROM history WHERE id = ?", (record_id,)).fetchone()
            if row is None:
                raise HistoryStoreError(f"历史记录不存在: {record_id}")
            new_state = (not bool(row["favorite"])) if favorite is None else favorite
            conn.execute(
                "UPDATE history SET favorite = ?, favorited_at = ? WHERE id = ?",
                (1 if new_state else 0, now_iso() if new_state else None, record_id),
            )
        return new_state

    def delete(self, record_id: str) -> bool:
        with self._connection() as conn:
            cur = conn.execute("DELETE FROM history WHERE id = ?", (record_id,))
            return cur.rowcount > 0

    def clear_all(self) -> int:
        with self._connection() as conn:
            cur = conn.execute("DELETE FROM history")
            return cur.rowcount
