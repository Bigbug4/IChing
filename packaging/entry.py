# -*- coding: utf-8 -*-
"""PyInstaller 打包入口：先处理 --self-test，再启动图形界面。"""

from __future__ import annotations

import sys
from pathlib import Path


def _self_test(argv: list[str]) -> int | None:
    if "--self-test" not in argv:
        return None
    from iching.selftest import run_self_test

    report: Path | None = None
    if "--self-test-report" in argv:
        idx = argv.index("--self-test-report")
        if idx + 1 < len(argv):
            report = Path(argv[idx + 1])
    return run_self_test(report)


if __name__ == "__main__":
    exit_code = _self_test(sys.argv)
    if exit_code is not None:
        raise SystemExit(exit_code)
    from iching.__main__ import main

    raise SystemExit(main())
