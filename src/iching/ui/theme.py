# -*- coding: utf-8 -*-
"""统一视觉主题：宣纸底色、墨色正文、朱砂强调。"""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QIcon

APP_FONT_FAMILY = "Microsoft YaHei UI, Microsoft YaHei, PingFang SC, sans-serif"

WINDOWS_CJK_FONTS = (
    "C:/Windows/Fonts/msyh.ttc",   # 微软雅黑
    "C:/Windows/Fonts/simhei.ttf",  # 黑体
)


def ensure_chinese_font() -> None:
    """Qt 6.12 起不再随包分发字体；离屏或字体库为空时显式加载系统中文字体。"""
    if QFontDatabase.families():
        return
    for candidate in WINDOWS_CJK_FONTS:
        if Path(candidate).is_file():
            QFontDatabase.addApplicationFont(candidate)
            return


def app_icon() -> QIcon:
    """加载随包分发的多尺寸 ICO 图标（源码运行与 one-dir 打包均可用）。"""
    try:
        with resources.as_file(
            resources.files("iching.ui").joinpath("resources", "iching.ico")
        ) as path:
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    except (OSError, ModuleNotFoundError, ValueError):
        pass
    fallback = Path(__file__).parent / "resources" / "iching.ico"
    return QIcon(str(fallback)) if fallback.is_file() else QIcon()

COLORS = {
    "bg": "#F6F2E9",
    "surface": "#FFFDF8",
    "surface_alt": "#F1EBDD",
    "border": "#DCD2BE",
    "text": "#2B2823",
    "muted": "#6C6558",
    "accent": "#B23A2B",
    "accent_hover": "#932F22",
    "ink": "#2F5D62",
}

STYLESHEET = f"""
QWidget {{
    background-color: {COLORS['bg']};
    color: {COLORS['text']};
    font-family: {APP_FONT_FAMILY};
    font-size: 13px;
}}
QMainWindow, QDialog {{ background-color: {COLORS['bg']}; }}
QFrame#Card, QGroupBox {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
}}
QGroupBox {{
    margin-top: 14px;
    padding: 14px 12px 10px 12px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {COLORS['ink']};
}}
QLabel#Title {{
    font-size: 21px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QLabel#Subtitle {{
    font-size: 12px;
    color: {COLORS['muted']};
}}
QLabel#HexSymbol {{
    font-size: 58px;
    color: {COLORS['text']};
}}
QLabel#FooterDisclaimer {{
    font-size: 11px;
    color: {COLORS['muted']};
    padding: 4px 8px;
}}
QLabel#PrimaryBadge {{
    color: {COLORS['accent']};
    font-weight: 700;
}}
QLineEdit, QPlainTextEdit, QComboBox {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 5px;
    padding: 6px 8px;
    selection-background-color: {COLORS['ink']};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 1px solid {COLORS['ink']};
}}
QPushButton {{
    background-color: {COLORS['surface_alt']};
    color: {COLORS['text']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 7px 14px;
}}
QPushButton:hover {{ background-color: #E7DEC9; }}
QPushButton#PrimaryButton {{
    background-color: {COLORS['accent']};
    color: #FFFFFF;
    border: 1px solid {COLORS['accent']};
    font-size: 14px;
    font-weight: 600;
    padding: 10px 22px;
}}
QPushButton#PrimaryButton:hover {{ background-color: {COLORS['accent_hover']}; }}
QPushButton:disabled {{ color: #A79F90; background-color: #EFEAE0; }}
QFrame#NavBar {{
    background: {COLORS['surface_alt']};
    border-bottom: 1px solid {COLORS['border']};
}}
QPushButton#NavButton {{
    background: transparent;
    border: none;
    border-bottom: 3px solid transparent;
    border-radius: 0;
    padding: 10px 22px;
    color: {COLORS['muted']};
}}
QPushButton#NavButton:hover {{ background: #E7DEC9; }}
QPushButton#NavButton:checked {{
    color: {COLORS['accent']};
    font-weight: 700;
    border-bottom: 3px solid {COLORS['accent']};
}}
QScrollArea {{ border: none; background: transparent; }}
"""
