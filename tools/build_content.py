# -*- coding: utf-8 -*-
"""
从工作区原始资料可复现地生成规范化64卦内容包。

输入（只读，来自只读取证归档目录 archive/原始资料/）：
  - 完整原文及白话解释.md：主数据源（64卦卦象/卦辞/爻辞/用辞/白话）
  - 六十四卦.md：关键词与核心启示（按卦序 1..64 关联）
  - IChing.json：交叉校验（63卦）

输出：
  - src/iching/data/resources/hexagrams.json
  - docs/content-diff.md（数据差异与规范化记录）

用法：python tools/build_content.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "archive" / "原始资料"
RAW_JING = RAW_DIR / "完整原文及白话解释.md"
RAW_SUMMARY = RAW_DIR / "六十四卦.md"
RAW_JSON = RAW_DIR / "IChing.json"
OUT_JSON = ROOT / "src" / "iching" / "data" / "resources" / "hexagrams.json"
OUT_REPORT = ROOT / "docs" / "content-diff.md"

CONTENT_VERSION = "1.0.0"

# 八卦二进制约定：串为「上爻→初爻」，阳=1、阴=0；hex key = 上卦3位 + 下卦3位
TRIGRAM_BIN = {
    "乾": "111", "兑": "011", "离": "101", "震": "001",
    "巽": "110", "坎": "010", "艮": "100", "坤": "000",
}
TRIGRAM_IMAGE = {
    "乾": "天", "兑": "泽", "离": "火", "震": "雷",
    "巽": "风", "坎": "水", "艮": "山", "坤": "地",
}
LINE_PREFIXES = [
    "初九", "九二", "九三", "九四", "九五", "上九",
    "初六", "六二", "六三", "六四", "六五", "上六",
]

# 人工核校补录：主数据源个别爻辞截断，按旧 JSON（通行本）补足，不改经文用字
CANONICAL_OVERRIDES = {
    (24, "line", 5): (
        "上六：迷复，凶，有灾眚。用行师，终有大败，以其国君凶，至于十年不克征。",
        "主数据源第24卦上六爻辞截断，依 IChing.json 补足完整经文",
    ),
}

CN_DIGITS = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def parse_cn_number(text: str) -> int:
    """解析 1..64 的中文数字（第一卦、第十九卦、第六十四卦）。"""
    text = text.strip()
    if text.isdigit():
        return int(text)
    if "十" in text:
        tens, _, ones = text.partition("十")
        ten_val = CN_DIGITS[tens] if tens else 1
        one_val = CN_DIGITS[ones] if ones else 0
        return ten_val * 10 + one_val
    return sum(CN_DIGITS[ch] for ch in text)


def expected_hex_name(upper: str, lower: str, short_name: str) -> str:
    """按传统命名规则由上下卦与卦名推导六十四卦全称，用于校验。"""
    if upper == lower:
        return f"{upper}为{TRIGRAM_IMAGE[upper]}"
    return f"{TRIGRAM_IMAGE[upper]}{TRIGRAM_IMAGE[lower]}{short_name}"


def parse_jing_sections() -> list[dict]:
    """解析《完整原文及白话解释.md》的 64 节。"""
    text = RAW_JING.read_text(encoding="utf-8")
    sections = re.split(r"^### ", text, flags=re.M)[1:]
    records = []
    for raw in sections:
        header = raw.splitlines()[0].strip()
        m_num = re.match(r"第([一二三四五六七八九十]+)卦：(.+?)卦（(.+?)）", header)
        if not m_num:
            raise ValueError(f"无法解析卦节标题: {header}")
        number = parse_cn_number(m_num.group(1))
        short_name = m_num.group(2)
        full_name = m_num.group(3)

        m_tri = re.search(r"\*\*卦象\*\*：([乾坤震巽坎离艮兑])上([乾坤震巽坎离艮兑])下", raw)
        if not m_tri:
            raise ValueError(f"第{number}卦缺少卦象字段")
        upper, lower = m_tri.group(1), m_tri.group(2)
        key = TRIGRAM_BIN[upper] + TRIGRAM_BIN[lower]
        if expected_hex_name(upper, lower, short_name) != full_name:
            raise ValueError(f"第{number}卦卦名与卦象不符: {upper}上{lower}下 vs {full_name}")

        m_judgment = re.search(r"\*\*卦辞\*\*：(.+)", raw)
        if not m_judgment:
            raise ValueError(f"第{number}卦缺少卦辞")
        judgment = m_judgment.group(1).strip()
        # 规范化：去掉重复的卦名前缀，如「乾：元，亨，利，贞。」->「元，亨，利，贞。」
        if judgment.startswith(short_name + "："):
            judgment = judgment[len(short_name) + 1:].strip()

        yao: list[str] = []
        use_text: str | None = None
        yao_re = r"^\+ \*\*(初九|九[二三四五]|上九|初六|六[二三四五]|上六|用九|用六)\*\*：(.+)$"
        for label, body in re.findall(yao_re, raw, flags=re.M):
            entry = f"{label}：{body.strip()}"
            if label in ("用九", "用六"):
                use_text = entry
            else:
                yao.append((label, entry))
        if len(yao) != 6:
            raise ValueError(f"第{number}卦爻辞数为 {len(yao)}，应为 6")

        # 按爻位（初/二/三/四/五/上）排序，并校验九六与阴阳一致
        order = {"初": 1, "二": 2, "三": 3, "四": 4, "五": 5, "上": 6}

        def position_of(label: str) -> str:
            return label[0] if label[0] in ("初", "上") else label[1]

        yao.sort(key=lambda pair: order[position_of(pair[0])])
        bit_bottom_to_top = [int(ch) for ch in reversed(key)]
        for idx, (label, entry) in enumerate(yao):
            expected_polarity = "九" if bit_bottom_to_top[idx] == 1 else "六"
            if expected_polarity not in label:
                raise ValueError(f"第{number}卦第{idx + 1}爻阴阳标记不符: {label} / {key}")
            expect_pos = ["初", "二", "三", "四", "五", "上"][idx]
            if position_of(label) != expect_pos:
                raise ValueError(f"第{number}卦第{idx + 1}爻位序不符: {label}")

        m_trans = re.search(r"\*\*白话解释\*\*：(.+)", raw)
        if not m_trans:
            raise ValueError(f"第{number}卦缺少白话解释")
        translation = m_trans.group(1).strip()
        m_xiang = re.search(r"> \*\*《象》曰\*\*：(.+)", raw)
        xiang = m_xiang.group(1).strip() if m_xiang else None

        records.append({
            "number": number,
            "key": key,
            "name": full_name,
            "short_name": short_name,
            "upper": upper,
            "lower": lower,
            "judgment": judgment,
            "lines": [entry for _, entry in yao],
            "use": use_text,
            "translation": translation,
            "xiang": xiang,
        })
    if len(records) != 64:
        raise ValueError(f"原文文档解析出 {len(records)} 卦，应为 64")
    if sorted(r["number"] for r in records) != list(range(1, 65)):
        raise ValueError("卦序不是 1..64")
    return records


def parse_summary_sections() -> dict[int, dict]:
    """解析《六十四卦.md》，按卦序返回关键词与核心启示。"""
    text = RAW_SUMMARY.read_text(encoding="utf-8")
    parts = re.split(r"\*\*(\d+)\. ", text)[1:]
    result = {}
    for i in range(0, len(parts), 2):
        number = int(parts[i])
        block = parts[i + 1]
        m_tri = re.search(r"卦象：([乾坤震巽坎离艮兑])上([乾坤震巽坎离艮兑])下", block)
        m_kw = re.search(r"关键词：(.+)", block)
        m_ins = re.search(r"核心启示：(.+)", block)
        if not (m_tri and m_kw and m_ins):
            raise ValueError(f"通俗解读第{number}卦字段缺失")
        result[number] = {
            "upper": m_tri.group(1),
            "lower": m_tri.group(2),
            "keywords": [k.strip() for k in m_kw.group(1).strip().split("、") if k.strip()],
            "insight": m_ins.group(1).strip().replace("**", ""),
        }
    if len(result) != 64:
        raise ValueError(f"通俗解读解析出 {len(result)} 卦，应为 64")
    return result


def main() -> None:
    records = parse_jing_sections()
    summaries = parse_summary_sections()
    legacy = json.loads(RAW_JSON.read_text(encoding="utf-8"))

    for rec in records:
        num = rec["number"]
        summary = summaries[num]
        # 两份 md 的上下卦必须一致
        if (summary["upper"], summary["lower"]) != (rec["upper"], rec["lower"]):
            raise ValueError(f"第{num}卦两份文档上下卦不一致")
        rec["keywords"] = summary["keywords"]
        rec["insight"] = summary["insight"]
        for (target_num, field, idx), (text, _) in CANONICAL_OVERRIDES.items():
            if num == target_num and field == "line":
                rec["lines"][idx] = text
        rec["source"] = {
            "jing": "工作区《完整原文及白话解释.md》（通行本《周易》）",
            "keywords_insight": "工作区《六十四卦.md》（现代通俗解读，非经文原义）",
            "crosscheck": "IChing.json",
        }

    # 交叉校验旧 JSON：编号映射、卦名、爻辞九六与阴阳
    diffs = []
    legacy_by_key = set(legacy.keys())
    missing_keys = sorted(set(f"{i:06b}" for i in range(64)) - legacy_by_key)
    for rec in records:
        key = rec["key"]
        if key not in legacy:
            diffs.append(f"- `{key}` {rec['name']}（第{rec['number']}卦）：旧 `IChing.json` 完全缺失，已由主数据源补全。")
            continue
        old = legacy[key]
        if old["name"] != rec["name"]:
            diffs.append(f"- 第{rec['number']}卦 `{key}` 卦名不一致：JSON「{old['name']}」→ 主数据源「{rec['name']}」")
        if old["judgment"] != rec["judgment"]:
            diffs.append(f"- 第{rec['number']}卦 `{rec['name']}` 卦辞标点/文本差异：JSON「{old['judgment']}」→ 主数据源「{rec['judgment']}」")
        for idx, line in enumerate(rec["lines"]):
            if old["lines"][idx] != line:
                diffs.append(f"- 第{rec['number']}卦 `{rec['name']}` 第{idx + 1}爻标点/文本差异：JSON「{old['lines'][idx]}」→ 主数据源「{line}」")

    use_summary = [f"- 第{r['number']}卦 `{r['name']}`：{r['use']}" for r in records if r["use"]]
    if len(use_summary) != 2:
        raise ValueError(f"预期仅乾坤有用辞，实际 {len(use_summary)} 条")

    payload = {
        "schema_version": 1,
        "content_version": CONTENT_VERSION,
        "sources": {
            "primary": "完整原文及白话解释.md",
            "keywords_insight": "六十四卦.md",
            "crosscheck": "IChing.json",
            "canonical_reference": "通行本《周易》，可参考 https://ctext.org/book-of-changes/zhs",
        },
        "encoding_note": "key 为六位二进制串，自左至右为上爻→初爻；阳=1、阴=0；上卦取 key[:3]、下卦取 key[3:]。lines 按初爻→上爻顺序存储。",
        "hexagrams": records,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = [
        "# 内容包规范化与差异报告",
        "",
        f"- 内容版本：`{CONTENT_VERSION}`；生成脚本：`tools/build_content.py`",
        "- 主数据源：`完整原文及白话解释.md`（64/64 卦完整）；交叉校验：`IChing.json`（63 卦）",
        f"- 旧 JSON 缺失卦：{', '.join(missing_keys)}（共 {len(missing_keys)} 卦，已补全）",
        "- 补录用辞（旧 JSON 缺失，已由主数据源补全）：",
        *use_summary,
        "",
        "## 文本差异（以主数据源为准）",
        "",
        f"共 {len(diffs)} 处；仅统一卦辞前缀与标点断句，未改动经文用字：",
        "",
        *diffs,
        "",
        "## 人工核校补录与已知原料瑕疵",
        "",
        *[f"- {note}：{text}" for text, note in CANONICAL_OVERRIDES.values()],
        "- 《完整原文及白话解释.md》第六十四卦（未济）白话段落首句写作「初九，浸湿了尾巴」，按卦象应为「初六」；属原料笔误，本内容包保留白话原文，解卦以经文爻辞为准。",
        "- 各版本《周易》存在异体字/断句差异，内容包以工作区主数据源为准，并在每条记录中标注来源。",
        "",
    ]
    OUT_REPORT.write_text("\n".join(report), encoding="utf-8")
    print(f"OK: 生成 {OUT_JSON}（64 卦），差异 {len(diffs)} 处，报告 {OUT_REPORT}")


if __name__ == "__main__":
    main()
