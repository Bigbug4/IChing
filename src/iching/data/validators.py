# -*- coding: utf-8 -*-
"""内容包完整性校验：启动即 fail-fast，绝不带病展示空经文。"""

from __future__ import annotations

from typing import Any

from iching.core.hexagrams import SELF_ZONG_KEYS, cuo_key, zong_key
from iching.core.models import Hexagram


class ContentValidationError(ValueError):
    """内容包校验失败。"""


POSITION_PREFIXES = ("初", "二", "三", "四", "五", "上")


def validate_content_pack(data: dict[str, Any]) -> None:
    """校验内容包顶层结构与 64 卦经文、位序、阴阳、错综不变量。"""
    if data.get("schema_version") != 1:
        raise ContentValidationError("不支持的 schema_version")
    if not data.get("content_version"):
        raise ContentValidationError("缺少 content_version")
    items = data.get("hexagrams")
    if not isinstance(items, list) or len(items) != 64:
        raise ContentValidationError(f"hexagrams 须含 64 条，实际 {len(items) if isinstance(items, list) else '非列表'}")

    keys: set[str] = set()
    numbers: set[int] = set()
    names: set[str] = set()
    for rec in items:
        for field in ("number", "key", "name", "short_name", "upper", "lower",
                      "judgment", "lines", "translation", "keywords", "insight", "source"):
            if field not in rec:
                raise ContentValidationError(f"第{rec.get('number')}卦缺少字段 {field}")
        key = rec["key"]
        num = rec["number"]
        if len(key) != 6 or set(key) - set("01"):
            raise ContentValidationError(f"非法 key: {key!r}")
        if num not in range(1, 65):
            raise ContentValidationError(f"非法卦序: {num}")
        if key in keys or num in numbers or rec["name"] in names:
            raise ContentValidationError(f"重复卦记录: {rec['name']} / {key} / {num}")
        keys.add(key)
        numbers.add(num)
        names.add(rec["name"])
        if not rec["judgment"] or not rec["translation"]:
            raise ContentValidationError(f"第{num}卦卦辞或白话为空")

        lines = rec["lines"]
        if not isinstance(lines, list) or len(lines) != 6:
            raise ContentValidationError(f"第{num}卦爻辞须 6 条")
        bits_bottom_to_top = [int(ch) for ch in reversed(key)]
        for idx, (line_text, bit, pos) in enumerate(
            zip(lines, bits_bottom_to_top, POSITION_PREFIXES), start=1
        ):
            polarity = "九" if bit == 1 else "六"
            prefix = f"{pos}{polarity}" if idx in (1, 6) else f"{polarity}{pos}"
            if not isinstance(line_text, str) or not line_text.startswith(prefix + "："):
                raise ContentValidationError(
                    f"第{num}卦第{idx}爻前缀应为「{prefix}：」，实际「{line_text}」"
                )
        use = rec.get("use")
        if num in (1, 2):
            expected_use = "用九：" if num == 1 else "用六："
            if not use or not use.startswith(expected_use):
                raise ContentValidationError(f"第{num}卦缺少 {expected_use} 辞")
        elif use:
            raise ContentValidationError(f"第{num}卦不应有用九/用六辞")

    if keys != {f"{i:06b}" for i in range(64)} or numbers != set(range(1, 65)):
        raise ContentValidationError("64 卦 key/卦序未完整覆盖")

    # 错综不变量（纯数学层校验，确保与模型约定一致）
    fixed_zong = {k for k in keys if zong_key(k) == k}
    if fixed_zong != set(SELF_ZONG_KEYS):
        raise ContentValidationError(f"自综卦集合异常: {sorted(fixed_zong)}")
    if all(cuo_key(k) in keys and cuo_key(cuo_key(k)) == k for k in keys) is False:
        raise ContentValidationError("错卦不变量校验失败")


def hexagram_from_record(rec: dict[str, Any]) -> Hexagram:
    """将已校验的记录转为不可变领域对象。"""
    return Hexagram(
        number=int(rec["number"]),
        key=str(rec["key"]),
        name=str(rec["name"]),
        short_name=str(rec["short_name"]),
        upper=str(rec["upper"]),
        lower=str(rec["lower"]),
        judgment=str(rec["judgment"]),
        lines=tuple(str(x) for x in rec["lines"]),
        use=rec.get("use"),
        translation=str(rec["translation"]),
        xiang=rec.get("xiang"),
        keywords=tuple(str(k) for k in rec["keywords"]),
        insight=str(rec["insight"]),
        source={str(k): str(v) for k, v in rec["source"].items()},
    )
