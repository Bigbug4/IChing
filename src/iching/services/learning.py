# -*- coding: utf-8 -*-
"""易经学习模块服务与独立学习库（正交：不调用起卦、规则引擎与解读结果）。

学习库与占卜历史库物理分离，绝不写入 history 表；学习输出一律为
「文化学习参考 · 非占卜结论」，不输出吉凶断语或行动建议。
"""

from __future__ import annotations

import html
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

from ..core.hexagrams import HexagramCatalog, cuo_key, hu_key, zong_key
from ..core.models import Hexagram, now_iso
from .quiz_generator import Question, QuizGenerator

LEARNING_DISCLAIMER = (
    "文化学习参考 · 非决策建议：本模块仅呈现《易经》经文、白话与现代通俗解读，"
    "不构成对现实结果的判断或行动建议；白话、关键词与核心启示为现代通俗解读，非经文原义。"
)

# 基础入门内容：桌面与 Android 共用同一份文字，避免双端漂移。
BASIC_SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("一、阴阳与爻", (
        "《易经》以阳爻（—）与阴爻（--）为基本符号。阳爻称「九」，阴爻称「六」。",
        "六爻自下而上依次为：初、二、三、四、五、上。初/上爻把位置放在前（初九、上六），"
        "二至五爻把九六放在前（九二、六五）。",
        "三枚铜钱推演时，字=2、背=3，三钱之和得 6/7/8/9：6 老阴、7 少阳、8 少阴、9 老阳；"
        "老阴与老阳为动爻。此处为通行推演法说明，本学习模块不执行卦象推演。",
    )),
    ("二、八卦（三爻）", (
        "三爻自下而上叠成八卦，口诀：乾三连、坤六断、震仰盂、艮覆碗、离中虚、坎中满、兑上缺、巽下断。",
        "通行象征：乾为天、坤为地、震为雷、巽为风、坎为水、离为火、艮为山、兑为泽。",
        "二进制编码约定：阳=1、阴=0，六位 key 按「上爻→初爻」书写，例如乾 111111、坤 000000。",
    )),
    ("三、六十四卦如何生成", (
        "八卦两两相叠：上卦 + 下卦，共 8 × 8 = 64 卦。例如乾上坤下为「天地否」，坤上乾下为「地天泰」。",
        "本软件采用文王卦序（第 1 卦乾为天至第 64 卦火水未济），与纯二进制升序不同；"
        "阅读器可按卦序、卦名、二进制 key、上下卦与关键词检索。",
        "经文（卦辞、爻辞、用九用六）与白话、关键词分栏展示并各自标注来源，不混排为新权威结论。",
    )),
    ("四、错卦、综卦与互卦", (
        "错卦（旁通）：六爻阴阳全部反转，如乾 111111 ↔ 坤 000000，共 32 对。",
        "综卦（覆卦）：整卦上下颠倒，如泰 ↔ 否；乾、坤、坎、离、颐、大过、中孚、小过 8 卦「自综」，"
        "其余 56 卦构成 28 对综卦。",
        "互卦：取本卦二、三、四爻为下互，三、四、五爻为上互，合成的新卦，常用于观察内在结构。",
        "以上关系均由卦象变换引擎实时计算，不使用手写关系表。",
    )),
    ("五、关于方位与其他模型", (
        "先后天八卦方位存在不同口径；工作区两份 PDF 的数理/方位模型尚未完成人工核对，"
        "本版本刻意不纳入学习内容（标注「待核」），避免把未经校验的推演当作定论。",
    )),
)
SCHEMA_VERSION = 1


class LearningStoreError(RuntimeError):
    """学习库不可用或损坏。"""


def default_learning_db() -> Path:
    override = os.environ.get("ICHING_DATA_DIR")
    base = Path(override) if override else Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return base / "IChing" / "learning.db"


@dataclass(frozen=True)
class LearningNote:
    id: int
    hex_key: str
    text: str
    created_at: str
    updated_at: str
    content_version: str


@dataclass(frozen=True)
class HexagramDetail:
    hexagram: Hexagram
    transforms: dict[str, Hexagram]
    bookmarked: bool
    is_read: bool
    read_count: int
    notes: tuple[LearningNote, ...]


@dataclass(frozen=True)
class RelationStats:
    self_zong_keys: tuple[str, ...]
    zong_pairs: int
    cuo_pairs: int
    total: int


@dataclass(frozen=True)
class QuizStats:
    total_attempts: int
    correct_attempts: int
    unique_questions: int
    wrong_question_ids: tuple[str, ...]
    read_hexagrams: int
    bookmarks: int
    notes: int


@dataclass(frozen=True)
class AttemptResult:
    correct: bool
    answer: str
    explanation: str


class LearningStore:
    """SQLite 学习库：书签、笔记、已读进度、答题快照。"""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_learning_db()
        self.corrupt_backup: Optional[Path] = None
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._connection() as conn:
                conn.execute("SELECT 1 FROM learning_progress LIMIT 1")
        except sqlite3.DatabaseError:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = self.db_path.with_name(f"learning.db.corrupt-{stamp}")
            os.replace(self.db_path, backup)
            self.corrupt_backup = backup
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS bookmark (
                    hex_key TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    content_version TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS note (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hex_key TEXT NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    content_version TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_note_hex ON note(hex_key);
                CREATE TABLE IF NOT EXISTS learning_progress (
                    hex_key TEXT PRIMARY KEY,
                    read_count INTEGER NOT NULL DEFAULT 0,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    last_read_at TEXT,
                    content_version TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quiz_attempt (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question_id TEXT NOT NULL,
                    question_kind TEXT NOT NULL,
                    hex_key TEXT,
                    prompt TEXT NOT NULL,
                    chosen TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    correct INTEGER NOT NULL,
                    content_version TEXT NOT NULL,
                    answered_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_attempt_question ON quiz_attempt(question_id);
                """
            )

    # ---- 书签 ----

    def set_bookmark(self, hex_key: str, content_version: str, enabled: bool = True) -> bool:
        with self._connection() as conn:
            if enabled:
                conn.execute(
                    "INSERT OR IGNORE INTO bookmark(hex_key, created_at, content_version) VALUES (?, ?, ?)",
                    (hex_key, now_iso(), content_version),
                )
            else:
                conn.execute("DELETE FROM bookmark WHERE hex_key = ?", (hex_key,))
        return enabled

    def is_bookmarked(self, hex_key: str) -> bool:
        with self._connection() as conn:
            return conn.execute(
                "SELECT 1 FROM bookmark WHERE hex_key = ?", (hex_key,)
            ).fetchone() is not None

    def bookmarked_keys(self) -> tuple[str, ...]:
        with self._connection() as conn:
            rows = conn.execute("SELECT hex_key FROM bookmark ORDER BY created_at DESC").fetchall()
        return tuple(str(r["hex_key"]) for r in rows)

    # ---- 笔记 ----

    def notes_for(self, hex_key: str) -> tuple[LearningNote, ...]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM note WHERE hex_key = ? ORDER BY updated_at DESC, id DESC",
                (hex_key,),
            ).fetchall()
        return tuple(self._note_from_row(r) for r in rows)

    @staticmethod
    def _note_from_row(row: sqlite3.Row) -> LearningNote:
        return LearningNote(
            id=int(row["id"]),
            hex_key=str(row["hex_key"]),
            text=str(row["text"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            content_version=str(row["content_version"]),
        )

    def add_note(self, hex_key: str, text: str, content_version: str) -> LearningNote:
        cleaned = text.strip()
        if not cleaned:
            raise LearningStoreError("笔记内容不能为空")
        if len(cleaned) > 2000:
            raise LearningStoreError("单条笔记不超过 2000 字")
        stamp = now_iso()
        with self._connection() as conn:
            cur = conn.execute(
                "INSERT INTO note(hex_key, text, created_at, updated_at, content_version) "
                "VALUES (?, ?, ?, ?, ?)",
                (hex_key, cleaned, stamp, stamp, content_version),
            )
            note_id = int(cur.lastrowid)
        return LearningNote(note_id, hex_key, cleaned, stamp, stamp, content_version)

    def update_note(self, note_id: int, text: str) -> LearningNote:
        cleaned = text.strip()
        if not cleaned:
            raise LearningStoreError("笔记内容不能为空")
        if len(cleaned) > 2000:
            raise LearningStoreError("单条笔记不超过 2000 字")
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM note WHERE id = ?", (note_id,)).fetchone()
            if row is None:
                raise LearningStoreError(f"笔记不存在: {note_id}")
            stamp = now_iso()
            conn.execute(
                "UPDATE note SET text = ?, updated_at = ? WHERE id = ?",
                (cleaned, stamp, note_id),
            )
        return LearningNote(
            int(row["id"]), str(row["hex_key"]), cleaned, str(row["created_at"]),
            stamp, str(row["content_version"]),
        )

    def delete_note(self, note_id: int) -> bool:
        with self._connection() as conn:
            cur = conn.execute("DELETE FROM note WHERE id = ?", (note_id,))
        return cur.rowcount > 0

    # ---- 已读进度 ----

    def mark_read(self, hex_key: str, content_version: str) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO learning_progress(hex_key, read_count, is_read, last_read_at, content_version)
                VALUES (?, 1, 1, ?, ?)
                ON CONFLICT(hex_key) DO UPDATE SET
                    read_count = read_count + 1,
                    is_read = 1,
                    last_read_at = excluded.last_read_at,
                    content_version = excluded.content_version
                """,
                (hex_key, now_iso(), content_version),
            )

    def progress_for(self, hex_key: str) -> tuple[bool, int]:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT is_read, read_count FROM learning_progress WHERE hex_key = ?",
                (hex_key,),
            ).fetchone()
        return (bool(row["is_read"]), int(row["read_count"])) if row else (False, 0)

    def read_keys(self) -> tuple[str, ...]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT hex_key FROM learning_progress WHERE is_read = 1 ORDER BY last_read_at DESC"
            ).fetchall()
        return tuple(str(r["hex_key"]) for r in rows)

    # ---- 答题快照 ----

    def record_attempt(self, question: Question, chosen: str, content_version: str) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO quiz_attempt(
                    question_id, question_kind, hex_key, prompt, chosen, answer,
                    correct, content_version, answered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    question.id, question.kind, question.hex_key, question.prompt,
                    chosen, question.answer, 1 if question.is_correct(chosen) else 0,
                    content_version, now_iso(),
                ),
            )

    def attempt_stats(self) -> tuple[int, int, int, tuple[str, ...]]:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total, COALESCE(SUM(correct), 0) AS correct, "
                "COUNT(DISTINCT question_id) AS uniq FROM quiz_attempt"
            ).fetchone()
            wrong_rows = conn.execute(
                """
                SELECT DISTINCT question_id FROM quiz_attempt
                WHERE correct = 0 AND question_id NOT IN (
                    SELECT question_id FROM quiz_attempt WHERE correct = 1
                )
                """
            ).fetchall()
        return (
            int(row["total"]), int(row["correct"]), int(row["uniq"]),
            tuple(str(r["question_id"]) for r in wrong_rows),
        )

    def all_notes(self) -> tuple[LearningNote, ...]:
        with self._connection() as conn:
            rows = conn.execute("SELECT * FROM note ORDER BY updated_at DESC, id DESC").fetchall()
        return tuple(self._note_from_row(r) for r in rows)

    def clear_all(self) -> None:
        with self._connection() as conn:
            for table in ("bookmark", "note", "learning_progress", "quiz_attempt"):
                conn.execute(f"DELETE FROM {table}")


class LearningService:
    """学习模块唯一服务入口：检索、阅读、书签笔记、关系图谱、练习与导出。"""

    def __init__(
        self,
        catalog: HexagramCatalog,
        *,
        store: Optional[LearningStore] = None,
        content_version: str = "1.0.0",
    ) -> None:
        self.catalog = catalog
        self.store = store if store is not None else LearningStore()
        self.content_version = content_version
        self.generator = QuizGenerator(catalog)

    def search(self, query: str = "", field: str = "all") -> tuple[Hexagram, ...]:
        q = query.strip().lower()
        if not q:
            return self.catalog.all
        if field not in ("all", "number", "name", "key", "trigram", "keyword"):
            raise ValueError(f"未知检索字段: {field}")

        def matches(h: Hexagram) -> bool:
            if field in ("all", "number") and str(h.number) == q:
                return True
            if field in ("all", "name") and (q in h.name.lower() or q in h.short_name.lower()):
                return True
            if field in ("all", "key") and q in h.key.lower():
                return True
            if field in ("all", "trigram") and (q in h.upper.lower() or q in h.lower.lower()):
                return True
            if field in ("all", "keyword") and any(q in k.lower() for k in h.keywords):
                return True
            return False

        return tuple(h for h in self.catalog.all if matches(h))

    def detail(self, hex_key: str, *, mark_read: bool = True) -> HexagramDetail:
        hexagram = self.catalog.by_key(hex_key)
        if mark_read:
            self.store.mark_read(hex_key, self.content_version)
        is_read, read_count = self.store.progress_for(hex_key)
        return HexagramDetail(
            hexagram=hexagram,
            transforms=self.catalog.transformed(hex_key),
            bookmarked=self.store.is_bookmarked(hex_key),
            is_read=is_read,
            read_count=read_count,
            notes=self.store.notes_for(hex_key),
        )

    def toggle_bookmark(self, hex_key: str) -> bool:
        self.catalog.by_key(hex_key)
        return self.store.set_bookmark(
            hex_key, self.content_version, not self.store.is_bookmarked(hex_key)
        )

    def add_note(self, hex_key: str, text: str) -> LearningNote:
        self.catalog.by_key(hex_key)
        return self.store.add_note(hex_key, text, self.content_version)

    def delete_note(self, note_id: int) -> bool:
        return self.store.delete_note(note_id)

    def relation_stats(self) -> RelationStats:
        self_zong = tuple(h.key for h in self.catalog.all if zong_key(h.key) == h.key)
        seen_zong: set[str] = set()
        for h in self.catalog.all:
            pair = tuple(sorted((h.key, zong_key(h.key))))
            seen_zong.add(pair)
        seen_cuo: set[str] = set()
        for h in self.catalog.all:
            pair = tuple(sorted((h.key, cuo_key(h.key))))
            seen_cuo.add(pair)
        return RelationStats(
            self_zong_keys=self_zong,
            zong_pairs=len(seen_zong),
            cuo_pairs=len(seen_cuo),
            total=len(self.catalog.all),
        )

    def relations_for(self, hex_key: str) -> dict[str, Hexagram]:
        self.catalog.by_key(hex_key)
        return {
            "cuo": self.catalog.cuo(hex_key),
            "zong": self.catalog.zong(hex_key),
            "hu": self.catalog.hu(hex_key),
        }

    def questions(self, kinds: Optional[list[str]] = None, limit: Optional[int] = None) -> tuple[Question, ...]:
        all_questions = self.generator.generate(self.content_version, kinds)
        if limit is None:
            return all_questions
        return all_questions[:max(0, limit)]

    def question_by_id(self, question_id: str) -> Optional[Question]:
        for question in self.questions():
            if question.id == question_id:
                return question
        return None

    def submit_answer(self, question: Question, chosen: str) -> AttemptResult:
        if chosen not in question.options:
            raise ValueError("选项不在题目范围内")
        self.store.record_attempt(question, chosen, self.content_version)
        return AttemptResult(
            correct=question.is_correct(chosen),
            answer=question.answer,
            explanation=question.explanation,
        )

    def wrong_questions(self) -> tuple[Question, ...]:
        _, _, _, wrong_ids = self.store.attempt_stats()
        by_id = {q.id: q for q in self.questions()}
        return tuple(by_id[qid] for qid in wrong_ids if qid in by_id)

    def stats(self) -> QuizStats:
        total, correct, uniq, wrong_ids = self.store.attempt_stats()
        return QuizStats(
            total_attempts=total,
            correct_attempts=correct,
            unique_questions=uniq,
            wrong_question_ids=wrong_ids,
            read_hexagrams=len(self.store.read_keys()),
            bookmarks=len(self.store.bookmarked_keys()),
            notes=len(self.store.all_notes()),
        )

    # ---- 学习笔记导出 ----

    def render_notes(self, fmt: str = "md") -> str:
        if fmt not in ("md", "html"):
            raise ValueError(f"不支持的学习笔记格式: {fmt}")
        notes = self.store.all_notes()
        bookmarks = self.store.bookmarked_keys()
        stats = self.stats()
        if fmt == "md":
            lines = [
                "# 易经学习笔记",
                "",
                f"- 内容版本：{self.content_version}",
                f"- 已读卦数：{stats.read_hexagrams}/64 · 书签：{stats.bookmarks} · 笔记：{stats.notes}",
                "",
                "> " + LEARNING_DISCLAIMER,
                "",
                "## 书签",
                "",
            ]
            if bookmarks:
                for key in bookmarks:
                    h = self.catalog.by_key(key)
                    lines.append(f"- 第{h.number}卦 {h.name}（{h.key}）")
            else:
                lines.append("- （暂无）")
            lines += ["", "## 我的笔记", ""]
            for note in notes:
                h = self.catalog.by_key(note.hex_key)
                lines.append(f"### 第{h.number}卦 {h.name}（{note.updated_at[:16]}）")
                lines.append("")
                lines.append(note.text)
                lines.append("")
            return "\n".join(lines)

        esc = lambda s: html.escape(str(s), quote=True)
        parts = [
            "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>",
            "<title>易经学习笔记</title>",
            "<style>body{font-family:'Microsoft YaHei',sans-serif;max-width:820px;margin:32px auto;padding:0 20px;color:#2B2823;line-height:1.7}"
            "h1,h2,h3{color:#2F5D62}.disclaimer{background:#F1EBDD;border-left:4px solid #B23A2B;padding:10px 14px}</style>",
            "</head><body>",
            "<h1>易经学习笔记</h1>",
            f"<p>内容版本：{esc(self.content_version)} · 已读 {stats.read_hexagrams}/64 · "
            f"书签 {stats.bookmarks} · 笔记 {stats.notes}</p>",
            f"<p class='disclaimer'>{esc(LEARNING_DISCLAIMER)}</p>",
            "<h2>书签</h2><ul>",
        ]
        for key in bookmarks:
            h = self.catalog.by_key(key)
            parts.append(f"<li>第{h.number}卦 {esc(h.name)}（{esc(h.key)}）</li>")
        parts.append("</ul><h2>我的笔记</h2>")
        for note in notes:
            h = self.catalog.by_key(note.hex_key)
            parts.append(f"<h3>第{h.number}卦 {esc(h.name)} · {esc(note.updated_at[:16])}</h3>")
            parts.append(f"<p>{esc(note.text)}</p>")
        parts.append("</body></html>")
        return "\n".join(parts)

    def export_notes(self, fmt: str, output_dir: Optional[Path] = None) -> Path:
        from .export import default_export_dir, sanitize_filename

        target_dir = Path(output_dir) if output_dir is not None else default_export_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = target_dir / sanitize_filename(f"iching_学习笔记_{stamp}.{fmt}", 120)
        tmp = target.with_name(target.name + ".tmp")
        try:
            tmp.write_text(self.render_notes(fmt), encoding="utf-8")
            os.replace(tmp, target)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise OSError(f"导出学习笔记失败: {exc}") from exc
        return target
