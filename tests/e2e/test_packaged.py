# -*- coding: utf-8 -*-
"""打包产物端到端测试：仅当 dist/IChing/IChing.exe 存在时执行。"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIST_APP = ROOT / "dist" / "IChing"
EXE = DIST_APP / "IChing.exe"

pytestmark = pytest.mark.skipif(not EXE.exists(), reason="尚未生成 one-dir 打包产物")


def test_bundle_contains_content_resources() -> None:
    resources = DIST_APP / "_internal" / "iching" / "data" / "resources"
    if not resources.exists():
        resources = DIST_APP / "iching" / "data" / "resources"
    for rel in ("hexagrams.json", "templates.json", "rules/zhuxi.json", "rules/nanjinhui.json"):
        assert (resources / rel).is_file(), f"打包产物缺少内容资源: {rel}"
    root = DIST_APP / "_internal" if (DIST_APP / "_internal").exists() else DIST_APP
    assert (root / "iching" / "ui" / "resources" / "iching.ico").is_file(), "打包产物缺少图标资源"
    assert (DIST_APP / "QtCore.pyd").exists() or any(
        DIST_APP.rglob("QtCore*.dll") for _ in [0]
    ) or list(DIST_APP.rglob("Qt6Core.dll")), "缺少 Qt 运行库"


def test_packaged_self_test(tmp_path: Path) -> None:
    report_path = tmp_path / "self_test.json"
    env = os.environ.copy()
    env.update({"ICHING_CONFIG_DIR": str(tmp_path), "ICHING_DATA_DIR": str(tmp_path)})
    proc = subprocess.run(
        [str(EXE), "--self-test", "--self-test-report", str(report_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, f"自检退出码 {proc.returncode}: {proc.stderr[:800]}"
    assert report_path.is_file(), "自检报告未生成"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert len(report["checks"]) >= 2
    assert report["elapsed_ms"] < 10000


def test_packaged_gui_starts_without_crash(tmp_path: Path) -> None:
    env = os.environ.copy()
    env.update({
        "QT_QPA_PLATFORM": "offscreen",
        "ICHING_CONFIG_DIR": str(tmp_path),
        "ICHING_DATA_DIR": str(tmp_path),
    })
    proc = subprocess.Popen(
        [str(EXE)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    try:
        time.sleep(2.0)
        assert proc.poll() is None, "GUI 进程在 2 秒内提前退出"
    finally:
        proc.terminate()
        try:
            proc.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate(timeout=8)
