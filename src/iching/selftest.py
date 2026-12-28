# -*- coding: utf-8 -*-
"""打包后无界面自检：校验内容包、核心引擎、规则、模板与本地服务。

不导入 PySide6，不写用户数据目录（临时目录隔离），供 `--self-test` 调用。
"""

from __future__ import annotations

from importlib import resources
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from .core.casting import perform_casting
from .core.hexagrams import cuo_key, hu_key, zong_key
from .core.models import Casting, LineValue
from .core.rule_engine import evaluate_rules
from .data.loader import load_bundle
from .services.app_service import APP_VERSION, AppService, CastRequest
from .services.export import ExportService
from .services.history import HistoryRepository
from .services.snapshot import reading_to_snapshot, snapshot_to_reading

GOLDEN_VECTORS = (
    ("coins3", 42, (7, 7, 7, 8, 8, 7), "100111", ()),
    ("coins3", 20261225, (8, 9, 7, 7, 7, 7), "111110", (2,)),
    ("random_bits", 7, (8, 7, 8, 8, 7, 8), "010010", ()),
)


def _check_content_and_engine(report: dict[str, Any]) -> None:
    service = AppService()
    bundle = service.bundle
    catalog = bundle.catalog
    assert len(catalog.all) == 64, "内容包不是 64 卦"

    for method, seed, want_lines, want_key, want_moving in GOLDEN_VECTORS:
        casting = perform_casting(method, seed=seed)
        assert tuple(int(v) for v in casting.lines) == want_lines, f"黄金向量不符: {method}/{seed}"
        assert casting.key == want_key, f"卦象 key 不符: {method}/{seed}"
        assert casting.moving_positions == want_moving, f"动爻不符: {method}/{seed}"

    # 64 卦错/综/互性质
    self_zong = 0
    for hexagram in catalog.all:
        key = hexagram.key
        assert cuo_key(cuo_key(key)) == key and cuo_key(key) != key
        z = zong_key(key)
        assert zong_key(z) == key
        if z == key:
            self_zong += 1
        assert len(hu_key(key)) == 6
    assert self_zong == 8, f"自综卦应为 8 个，实际 {self_zong}"

    # 0-6 动爻全部规则可评估
    for count in range(7):
        lines = tuple(LineValue(9 if i % 2 == 0 else 6) for i in range(count)) + tuple(
            LineValue(7 if i % 2 == 0 else 8) for i in range(count, 6)
        )
        casting = Casting(method="coins3", lines=lines)
        primary = catalog.by_key(casting.key)
        changed = catalog.changed(casting)
        items, trace = evaluate_rules(bundle.profiles["zhuxi"], casting, primary, changed)
        assert items and trace and trace[0].moving_count == count
        assert any(item.primary for item in items), f"{count} 变未标注主取文本"

    # 7 类定向分析
    for category, _label in (
        ("general", "综合"), ("career", "事业"), ("love", "情感"),
        ("wealth", "财运"), ("health", "健康"), ("study", "学业"), ("decision", "决策"),
    ):
        reading = service.cast(CastRequest(question="自检", category=category, seed_text="20261225"))
        assert reading.analysis and reading.analysis["category"] == category

    report["content_version"] = bundle.content_version
    report["rule_profiles"] = sorted(bundle.profiles)
    report["checks"].append("内容包 64 卦 + 黄金向量 + 错综互 + 0-6 动爻规则 + 7 类模板")


def _check_persistence(report: dict[str, Any]) -> None:
    service = AppService()
    reading = service.cast(CastRequest(question="端到端自检", category="career", seed_text="20261225"))
    snap_json = json.dumps(reading_to_snapshot(reading), ensure_ascii=False)
    restored = snapshot_to_reading(json.loads(snap_json))
    assert reading_to_snapshot(restored) == reading_to_snapshot(reading)

    with tempfile.TemporaryDirectory(prefix="iching_selftest_") as tmp:
        tmp_path = Path(tmp)
        repo = HistoryRepository(tmp_path / "iching.db")
        record_id = repo.save(reading, app_version=APP_VERSION)
        assert repo.get_reading(record_id) is not None
        assert len(repo.list()) == 1
        exporter = ExportService(tmp_path / "导出")
        for fmt in ("md", "html", "json"):
            out = exporter.export(reading, fmt)
            assert out.exists() and out.stat().st_size > 100

        from .services.learning import LEARNING_DISCLAIMER, LearningService, LearningStore
        from .services.quiz_generator import QUESTION_KINDS

        learning = LearningService(
            service.bundle.catalog,
            store=LearningStore(tmp_path / "learning.db"),
            content_version=service.content_version,
        )
        questions = learning.questions()
        assert {q.kind for q in questions} == {kind for kind, _ in QUESTION_KINDS}
        assert len(learning.relation_stats().self_zong_keys) == 8
        assert learning.relation_stats().cuo_pairs == 32
        key = service.bundle.catalog.by_number(1).key
        learning.toggle_bookmark(key)
        learning.add_note(key, "自检笔记")
        assert LEARNING_DISCLAIMER in learning.render_notes("html")
    report["checks"].append("快照往返 + SQLite 历史 + MD/HTML/JSON 导出")
    report["checks"].append("学习题库 + 卦象关系统计 + 书签笔记导出")


def _check_online_defaults_and_icon(report: dict[str, Any]) -> None:
    """自检在线增强的默认离线安全边界与随包 ICO 图标，不发起任何网络请求。"""
    from .services.online import OnlineConfig, OnlineEnhancer
    from .services.secrets_store import SecretStore, UnavailableSecretBackend

    insecure = OnlineConfig(enabled=True, endpoint="http://api.example.com/v1", model="m")
    try:
        insecure.validate()
    except ValueError:
        pass
    else:
        raise AssertionError("非本机 http 端点未被拒绝")

    enhancer = OnlineEnhancer(
        OnlineConfig(enabled=False),
        SecretStore(backend=UnavailableSecretBackend()),
    )
    reading = AppService().cast(CastRequest(seed_text="42"))
    outcome = enhancer.enhance(reading)
    assert outcome.ok is False and outcome.error_code == "disabled"

    with resources.as_file(resources.files("iching.ui").joinpath("resources", "iching.ico")) as ico:
        assert ico.is_file() and ico.read_bytes()[:4] == b"\x00\x00\x01\x00"
    report["checks"].append("在线增强默认关闭 + 端点安全校验 + 多尺寸 ICO 资源")


def run_self_test(report_path: Path | None = None) -> int:
    started = time.monotonic()
    report: dict[str, Any] = {
        "ok": False,
        "app_version": APP_VERSION,
        "checks": [],
        "errors": [],
    }
    try:
        _check_content_and_engine(report)
        _check_persistence(report)
        _check_online_defaults_and_icon(report)
        report["ok"] = True
    except Exception as exc:  # noqa: BLE001 - 自检需把任何异常回报为失败
        report["errors"].append(f"{type(exc).__name__}: {exc}")
    report["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)

    payload = json.dumps(report, ensure_ascii=False, indent=2)
    target = report_path or Path(tempfile.gettempdir()) / "iching_self_test_report.json"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload, encoding="utf-8")
    except OSError:
        pass
    if sys.stdout is not None:
        try:
            sys.stdout.write(payload + "\n")
            sys.stdout.flush()
        except (OSError, ValueError):
            pass
    return 0 if report["ok"] else 1
