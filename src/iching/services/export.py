# -*- coding: utf-8 -*-
"""离线导出：Markdown / 单文件 HTML / JSON，白名单字段 + 转义 + 原子写入。"""

from __future__ import annotations

import html
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from ..core.models import Reading
from .app_service import DISCLAIMER_TEXT, FOOTER_TEXT
from .snapshot import reading_to_snapshot

SUPPORTED_FORMATS = ("md", "html", "json")
INVALID_FILENAME_CHARS = set('<>:"/\\|?*')


def sanitize_filename(text: str, max_length: int = 60) -> str:
    cleaned = "".join(
        "_" if (ch in INVALID_FILENAME_CHARS or ord(ch) < 32) else ch for ch in text
    ).strip().strip(".")
    return (cleaned or "卦象")[:max_length]


def default_export_dir() -> Path:
    docs = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents"
    return docs / "IChing导出"


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def render_markdown(reading: Reading) -> str:
    c = reading.casting
    p = reading.primary
    lines: list[str] = []
    lines.append(f"# IChing 易学助手 · 推演记录 · {p.name}")
    lines.append("")
    lines.append(f"- 时间：{c.created_at}")
    lines.append(f"- 关注问题：{c.question or '（未填写）'}")
    lines.append(f"- 关注领域：{c.category}")
    lines.append(f"- 推演方式：{c.method}" + (f"（seed={c.seed}，可复现模式）" if c.seed is not None else ""))
    lines.append(f"- 版本：规则 {reading.rule_profile_id} v{reading.rule_profile_version} · 内容 v{reading.content_version}")
    lines.append("")
    lines.append("## 卦象")
    lines.append(f"- 本卦：第{p.number}卦 {p.name}（{p.key}，{p.upper}上{p.lower}下）")
    if reading.changed:
        lines.append(f"- 之卦：第{reading.changed.number}卦 {reading.changed.name}（{reading.changed.key}）")
    lines.append(f"- 错卦：{reading.transforms['cuo'].name} · 综卦：{reading.transforms['zong'].name}"
                 f" · 互卦：{reading.transforms['hu'].name}")
    lines.append("- 动爻：" + ("、".join(str(x) for x in c.moving_positions) if c.moving_positions else "无（静卦）"))
    lines.append("")
    lines.append("## 取用依据")
    step = reading.trace[0]
    lines.append(f"- {step.moving_count} 爻动 → {step.rule_text}")
    lines.append(f"- 出处：{step.citation}")
    lines.append("- 选中文本：" + " / ".join(step.selections))
    for item in reading.focus_texts:
        lines.append(f"- {'【主】' if item.primary else '【辅】'}{item.label}：{item.text}")
    lines.append("")
    lines.append("## 本卦经文与白话")
    lines.append(f"卦辞：{p.judgment}")
    lines.append("")
    lines.append("六爻（自下而上）：")
    for idx, text in enumerate(p.lines, start=1):
        lines.append(f"- {text}" + ("  ← 动" if idx in c.moving_positions else ""))
    if p.use:
        lines.append(f"- {p.use}")
    lines.append("")
    lines.append(f"白话：{p.translation}")
    lines.append(f"关键词：{'、'.join(p.keywords)}")
    lines.append(f"核心启示：{p.insight}")
    lines.append("")
    a = reading.analysis
    if a:
        lines.append(f"## 定向分析 · {a.get('title', '')}")
        lines.append(str(a.get("intro", "")))
        lines.append("")
        lines.append(f"观察视角：{a.get('perspective', '')}")
        questions = a.get("reflection_questions") or []
        if questions:
            lines.append("")
            lines.append("反思问题：")
            lines.extend(f"- {q}" for q in questions)  # type: ignore[union-attr]
        tips = a.get("action_tips") or []
        if tips:
            lines.append("")
            lines.append("行动提示：")
            lines.extend(f"- {t}" for t in tips)  # type: ignore[union-attr]
        lines.append("")
        for text in a.get("disclaimers") or []:  # type: ignore[union-attr]
            lines.append(f"> {text}")
        lines.append("")
    lines.append("---")
    lines.append(f"**{FOOTER_TEXT}**")
    lines.append("")
    lines.append(DISCLAIMER_TEXT)
    return "\n".join(lines) + "\n"


def render_html(reading: Reading) -> str:
    c = reading.casting
    p = reading.primary
    step = reading.trace[0]
    a = reading.analysis or {}
    focus_html = "\n".join(
        f"<li>{'【主】' if item.primary else '【辅】'}{_esc(item.label)}：{_esc(item.text)}</li>"
        for item in reading.focus_texts
    )
    lines_html = "\n".join(
        f"<li>{_esc(t)}{' ← 动' if idx in c.moving_positions else ''}</li>"
        for idx, t in enumerate(p.lines, start=1)
    )
    questions = "".join(f"<li>{_esc(q)}</li>" for q in (a.get("reflection_questions") or []))  # type: ignore[union-attr]
    tips = "".join(f"<li>{_esc(t)}</li>" for t in (a.get("action_tips") or []))  # type: ignore[union-attr]
    disclaimers = "".join(
        f"<p class='note'>{_esc(t)}</p>" for t in (a.get("disclaimers") or [])  # type: ignore[union-attr]
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(p.name)} · IChing 易学助手推演记录</title>
<style>
body {{ font-family: "Microsoft YaHei", sans-serif; background: #F6F2E9; color: #2B2823; max-width: 820px; margin: 32px auto; padding: 0 20px; line-height: 1.75; }}
h1, h2 {{ color: #2F5D62; }}
.card {{ background: #FFFDF8; border: 1px solid #DCD2BE; border-radius: 8px; padding: 16px 20px; margin: 16px 0; }}
.meta {{ color: #6C6558; font-size: 13px; }}
.note {{ color: #6C6558; font-size: 12px; border-left: 3px solid #B23A2B; padding-left: 10px; }}
footer {{ color: #6C6558; font-size: 12px; border-top: 1px solid #DCD2BE; margin-top: 24px; padding-top: 12px; }}
</style>
</head>
<body>
<h1>{_esc(p.name)} · IChing 易学助手推演记录</h1>
<p class="meta">时间：{_esc(c.created_at)}｜关注问题：{_esc(c.question or '（未填写）')}｜领域：{_esc(c.category)}｜方式：{_esc(c.method)}{f'（seed={c.seed}）' if c.seed is not None else ''}</p>
<div class="card">
<h2>卦象</h2>
<p>本卦：第{p.number}卦 {_esc(p.name)}（{_esc(p.key)}，{_esc(p.upper)}上{_esc(p.lower)}下）</p>
<p>之卦：{_esc(reading.changed.name if reading.changed else '无')}｜错卦：{_esc(reading.transforms['cuo'].name)}｜综卦：{_esc(reading.transforms['zong'].name)}｜互卦：{_esc(reading.transforms['hu'].name)}</p>
<p>动爻：{_esc('、'.join(str(x) for x in c.moving_positions) if c.moving_positions else '无（静卦）')}</p>
</div>
<div class="card">
<h2>取用依据</h2>
<p>{step.moving_count} 爻动 → {_esc(step.rule_text)}</p>
<p class="meta">出处：{_esc(step.citation)}</p>
<ul>{focus_html}</ul>
</div>
<div class="card">
<h2>本卦经文与白话</h2>
<p>卦辞：{_esc(p.judgment)}</p>
<ul>{lines_html}</ul>
{f'<p>{_esc(p.use)}</p>' if p.use else ''}
<p>白话：{_esc(p.translation)}</p>
<p>关键词：{_esc('、'.join(p.keywords))}</p>
<p>核心启示：{_esc(p.insight)}</p>
</div>
{f'''<div class="card"><h2>定向分析 · {_esc(a.get("title", ""))}</h2>
<p>{_esc(a.get("intro", ""))}</p>
<p>观察视角：{_esc(a.get("perspective", ""))}</p>
{f'<p>反思问题：</p><ul>{questions}</ul>' if questions else ''}
{f'<p>行动提示：</p><ul>{tips}</ul>' if tips else ''}
{disclaimers}</div>''' if a else ''}
<footer><strong>{_esc(FOOTER_TEXT)}</strong><p>{_esc(DISCLAIMER_TEXT)}</p></footer>
</body>
</html>
"""


def render_json(reading: Reading) -> str:
    data = reading_to_snapshot(reading)
    data["footer_disclaimer"] = FOOTER_TEXT
    data["disclaimer"] = DISCLAIMER_TEXT
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


class ExportService:
    """负责导出文件命名与原子写入；不读写任何配置或密钥。"""

    def __init__(self, default_dir: Path | None = None) -> None:
        self.default_dir = Path(default_dir) if default_dir is not None else default_export_dir()

    def build_filename(self, reading: Reading, fmt: str) -> str:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = sanitize_filename(f"{reading.primary.name}")
        return f"iching_{stamp}_{name}.{fmt}"

    def export(
        self,
        reading: Reading,
        fmt: str,
        output_dir: Path | None = None,
        filename: str | None = None,
    ) -> Path:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"不支持的导出格式: {fmt}")
        target_dir = Path(output_dir) if output_dir is not None else self.default_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        name = filename or self.build_filename(reading, fmt)
        target = target_dir / sanitize_filename(name, 120)
        content = {"md": render_markdown, "html": render_html, "json": render_json}[fmt](reading)
        tmp = target.with_name(target.name + ".tmp")
        try:
            tmp.write_text(content, encoding="utf-8")
            os.replace(tmp, target)
        except OSError as exc:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            raise OSError(f"导出失败: {exc}") from exc
        return target
