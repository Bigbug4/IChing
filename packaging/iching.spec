# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller one-dir 打包配置（v0.3.0）。

将 `iching/data/resources/` 下全部只读 JSON 内容包与 UI 图标显式纳入产物，
保证脱离源码目录后 importlib.resources 仍可读取。
"""

from pathlib import Path

ROOT = Path(SPECPATH).parent
SRC = ROOT / "src"
DATA_ROOT = SRC / "iching" / "data"
RES_ROOT = DATA_ROOT / "resources"
ICON = SRC / "iching" / "ui" / "resources" / "iching.ico"
AUDIO_ROOT = SRC / "iching" / "ui" / "resources" / "audio"

datas = []
for file_path in sorted(RES_ROOT.rglob("*")):
    if file_path.is_file():
        rel = file_path.relative_to(DATA_ROOT)
        datas.append((str(file_path), str(Path("iching/data") / rel.parent)))
datas.append((str(ICON), "iching/ui/resources"))
for file_path in sorted(AUDIO_ROOT.glob("*.wav")):
    datas.append((str(file_path), "iching/ui/resources/audio"))

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "iching.core.casting",
        "iching.core.hexagrams",
        "iching.core.models",
        "iching.core.reading",
        "iching.core.rule_engine",
        "iching.core.templates",
        "iching.data.loader",
        "iching.data.validators",
        "iching.selftest",
        "iching.services.app_service",
        "iching.services.export",
        "iching.services.history",
        "iching.services.learning",
        "iching.services.online",
        "iching.services.quiz_generator",
        "iching.services.secrets_store",
        "iching.services.settings",
        "iching.services.snapshot",
        "iching.services.speech_script",
        "iching.ui.audio.audio_manager",
        "iching.ui.main_window",
        "iching.ui.theme",
        "iching.ui.pages.cast_page",
        "iching.ui.pages.result_page",
        "iching.ui.pages.history_page",
        "iching.ui.pages.settings_page",
        "iching.ui.pages.learning",
        "iching.ui.pages.learning.basics_view",
        "iching.ui.pages.learning.learning_page",
        "iching.ui.pages.learning.quiz_view",
        "iching.ui.pages.learning.reader_view",
        "iching.ui.pages.learning.relations_view",
        "iching.ui.widgets.hexagram_view",
        "iching.ui.widgets.online_worker",
        "iching.ui.widgets.casting_animation",
        "PySide6.QtMultimedia",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="IChing",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(ROOT / "packaging" / "version_info.txt"),
    icon=str(ICON),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="IChing",
)
