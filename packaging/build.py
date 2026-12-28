# -*- coding: utf-8 -*-
"""可复现构建脚本：生成 one-dir 产物并运行打包后自检。

用法：
    python packaging/build.py                 # 构建 + 自检
    python packaging/build.py --self-test-only  # 仅对现有产物跑自检
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_APP = ROOT / "dist" / "IChing"
EXE = DIST_APP / "IChing.exe"
REPORT = ROOT / "dist" / "iching_self_test_report.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_self_test() -> int:
    if not EXE.exists():
        print(f"[FAIL] 未找到打包产物: {EXE}", file=sys.stderr)
        return 1
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    if REPORT.exists():
        REPORT.unlink()
    proc = subprocess.run(
        [str(EXE), "--self-test", "--self-test-report", str(REPORT)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if not REPORT.exists():
        print(f"[FAIL] 自检未生成报告，exit={proc.returncode}", file=sys.stderr)
        if proc.stderr:
            print(proc.stderr[:2000], file=sys.stderr)
        return 1
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    if proc.returncode != 0 or not report.get("ok"):
        print(f"[FAIL] 自检失败: {report}", file=sys.stderr)
        return 1
    print(f"[OK] 打包后自检通过 ({report['elapsed_ms']} ms)")
    for name in report["checks"]:
        print(f"     - {name}")
    print(f"[OK] 报告: {REPORT}")
    return 0


def build() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("[FAIL] 请先安装 pyinstaller>=6.3", file=sys.stderr)
        return 1

    # 不做批量目录删除：旧产物重命名为备份，PyInstaller 生成全新的 dist/IChing，
    # 既避免触发安全删除拦截，又保留上一版可供回滚。
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    if DIST_APP.exists():
        from datetime import datetime

        backup = DIST_APP.with_name(f"IChing_prev_{datetime.now():%Y%m%d_%H%M%S}")
        DIST_APP.rename(backup)
        print(f"[OK] 旧产物已备份: {backup}")

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        str(ROOT / "packaging" / "iching.spec"),
    ]
    print("[BUILD]", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if proc.returncode != 0:
        return proc.returncode
    if not EXE.exists():
        print(f"[FAIL] 构建未产出 {EXE}", file=sys.stderr)
        return 1

    size_mb = sum(p.stat().st_size for p in DIST_APP.rglob("*") if p.is_file()) / (1024 * 1024)
    print(f"[OK] one-dir 产物: {DIST_APP} ({size_mb:.1f} MB)")
    print(f"[OK] exe SHA-256: {sha256(EXE)}")
    return run_self_test()


def main() -> int:
    parser = argparse.ArgumentParser(description="构建易经占卜 one-dir 产物并自检")
    parser.add_argument("--self-test-only", action="store_true", help="仅对现有产物运行自检")
    args = parser.parse_args()
    return run_self_test() if args.self_test_only else build()


if __name__ == "__main__":
    raise SystemExit(main())
