# -*- coding: utf-8 -*-
"""声明式取用规则引擎：从 JSON 规则档案解释执行，并产出可追溯决策链。

规则档案不写死在代码中，可切换、可版本化；核心引擎只识别有限的选择器词汇：
  hex: primary | changed
  part: judgment | line | use
  which: moving | still | all（仅 part=line 有意义）
  primary: all | highest | lowest | middle | [索引列表]
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Sequence

from .models import Casting, FocusText, Hexagram, TraceStep

VALID_HEX_ROLES = frozenset({"primary", "changed"})
VALID_PARTS = frozenset({"judgment", "line", "use"})
VALID_WHICH = frozenset({"moving", "still", "all"})
VALID_PRIMARY_MODES = frozenset({"all", "highest", "lowest", "middle"})


class RuleConfigError(ValueError):
    """规则档案格式错误或版本不兼容。"""


@dataclass(frozen=True)
class Selector:
    hex_role: str
    part: str
    which: str = "all"
    value: Optional[int] = None  # 仅 part=line：按爻值 6/7/8/9 过滤（如南怀瑾「取阴爻」）

    def targets(self, casting: Casting, role_hex: Hexagram) -> tuple[Optional[int], ...]:
        """返回要取的行号（1..6）；非 line 部分返回 (None,)。"""
        if self.part != "line":
            return (None,)
        if self.which == "moving":
            positions = casting.moving_positions
        elif self.which == "still":
            positions = tuple(p for p in range(1, 7) if p not in casting.moving_positions)
        else:
            positions = tuple(range(1, 7))
        if self.value is not None:
            positions = tuple(p for p in positions if int(casting.lines[p - 1]) == self.value)
        return positions


@dataclass(frozen=True)
class RuleSpec:
    selectors: tuple[Selector, ...]
    primary: Any  # "all" | "highest" | "lowest" | "middle" | list[int]
    text: str
    special: dict[str, tuple[Selector, ...]]
    fallback_selectors: tuple[Selector, ...] = ()
    fallback_note: str = ""


@dataclass(frozen=True)
class RuleProfile:
    id: str
    name: str
    version: str
    citation: str
    rules: dict[int, RuleSpec]

    def specification_for(self, moving_count: int) -> RuleSpec:
        if moving_count not in self.rules:
            raise RuleConfigError(f"规则档案 {self.id} 未覆盖 {moving_count} 动爻")
        return self.rules[moving_count]


def _parse_selector(raw: dict[str, Any], context: str) -> Selector:
    if not isinstance(raw, dict):
        raise RuleConfigError(f"{context}: selector 必须为对象")
    hex_role = raw.get("hex")
    part = raw.get("part")
    which = raw.get("which", "all")
    if hex_role not in VALID_HEX_ROLES:
        raise RuleConfigError(f"{context}: 非法 hex={hex_role!r}")
    if part not in VALID_PARTS:
        raise RuleConfigError(f"{context}: 非法 part={part!r}")
    if which not in VALID_WHICH:
        raise RuleConfigError(f"{context}: 非法 which={which!r}")
    value = raw.get("value")
    if value is not None and (part != "line" or value not in (6, 7, 8, 9)):
        raise RuleConfigError(f"{context}: 非法 value={value!r}（仅 line 可用 6/7/8/9）")
    return Selector(hex_role=hex_role, part=part, which=which, value=value)


def parse_rule_profile(data: dict[str, Any]) -> RuleProfile:
    """校验并解析规则档案 JSON。"""
    for key in ("id", "name", "version", "citation", "rules"):
        if not data.get(key):
            raise RuleConfigError(f"规则档案缺少必填字段: {key}")
    raw_rules = data["rules"]
    if not isinstance(raw_rules, dict) or set(raw_rules.keys()) != {str(i) for i in range(7)}:
        raise RuleConfigError("规则档案必须覆盖 0..6 共 7 种动爻数")

    rules: dict[int, RuleSpec] = {}
    for count in range(7):
        spec = raw_rules[str(count)]
        if not isinstance(spec, dict):
            raise RuleConfigError(f"规则 {count} 变格式错误")
        selectors = tuple(_parse_selector(s, f"规则{count}变") for s in spec.get("select", []))
        if not selectors:
            raise RuleConfigError(f"规则 {count} 变缺少 select")
        primary = spec.get("primary", "all")
        if isinstance(primary, str):
            if primary not in VALID_PRIMARY_MODES:
                raise RuleConfigError(f"规则 {count} 变非法 primary={primary!r}")
        elif isinstance(primary, list):
            if not all(isinstance(i, int) and 0 <= i < len(selectors) for i in primary):
                raise RuleConfigError(f"规则 {count} 变 primary 索引越界")
        else:
            raise RuleConfigError(f"规则 {count} 变非法 primary={primary!r}")
        special: dict[str, tuple[Selector, ...]] = {}
        for special_key, raw_special in spec.get("special", {}).items():
            items = raw_special if isinstance(raw_special, list) else [raw_special]
            special[special_key] = tuple(
                _parse_selector(s, f"规则{count}变 special[{special_key}]") for s in items
            )
        fallback = tuple(
            _parse_selector(s, f"规则{count}变 fallback") for s in spec.get("fallback_select", [])
        )
        rules[count] = RuleSpec(
            selectors=selectors,
            primary=primary,
            text=str(spec.get("text", "")),
            special=special,
            fallback_selectors=fallback,
            fallback_note=str(spec.get("fallback_note", "")),
        )
    return RuleProfile(
        id=str(data["id"]),
        name=str(data["name"]),
        version=str(data["version"]),
        citation=str(data["citation"]),
        rules=rules,
    )


def _primary_flags(items: Sequence[FocusText], primary: Any) -> list[bool]:
    """按规则计算每条文本是否为主取用，返回布尔序列。"""
    flags = [False] * len(items)
    if not items:
        return flags
    if primary == "all":
        return [True] * len(items)
    if isinstance(primary, list):
        for idx in primary:
            flags[idx] = True
        return flags
    if primary in ("highest", "lowest", "middle"):
        line_items = [i for i, item in enumerate(items) if item.line_no is not None]
        pool = line_items if line_items else list(range(len(items)))
        if primary == "highest":
            chosen = max(pool, key=lambda i: (items[i].line_no or 0, i))
        elif primary == "lowest":
            chosen = min(pool, key=lambda i: (items[i].line_no or 0, -i))
        else:
            ordered = sorted(pool, key=lambda i: items[i].line_no or 0)
            chosen = ordered[len(ordered) // 2]
        flags[chosen] = True
    return flags


def _resolve_items(
    selectors: Sequence[Selector],
    casting: Casting,
    primary: Hexagram,
    changed: Optional[Hexagram],
) -> list[FocusText]:
    """按选择器列表展开为取用文本项。"""
    role_map = {"primary": primary, "changed": changed}
    role_cn = {"primary": "本卦", "changed": "之卦"}
    items: list[FocusText] = []
    for selector in selectors:
        target = role_map[selector.hex_role]
        if target is None:
            raise RuleConfigError(f"规则引用了不存在的之卦")
        if selector.part == "judgment":
            items.append(FocusText(
                hexagram_role=selector.hex_role,
                part="judgment",
                line_no=None,
                text=f"{target.short_name}：{target.judgment}",
                primary=False,
                label=f"{role_cn[selector.hex_role]}卦辞",
            ))
        elif selector.part == "use":
            if not target.use:
                raise RuleConfigError(f"{target.name} 不存在用九/用六辞，规则无法执行")
            items.append(FocusText(
                hexagram_role=selector.hex_role,
                part="use",
                line_no=None,
                text=target.use,
                primary=False,
                label=f"{target.short_name}·{Hexagram.line_label(target.use)}",
            ))
        else:  # part == "line"
            for line_no in selector.targets(casting, target):
                line_text = target.line_text(line_no)
                items.append(FocusText(
                    hexagram_role=selector.hex_role,
                    part="line",
                    line_no=line_no,
                    text=line_text,
                    primary=False,
                    label=f"{role_cn[selector.hex_role]}·{Hexagram.line_label(line_text)}",
                ))
    return items


def evaluate_rules(
    profile: RuleProfile,
    casting: Casting,
    primary: Hexagram,
    changed: Optional[Hexagram],
) -> tuple[tuple[FocusText, ...], tuple[TraceStep, ...]]:
    """按规则档案计算取用文本与决策追溯。"""
    count = len(casting.moving_positions)
    spec = profile.specification_for(count)
    selectors = spec.selectors
    if count == 6 and primary.short_name in spec.special:
        selectors = spec.special[primary.short_name]

    items = _resolve_items(selectors, casting, primary, changed)
    used_fallback = False
    if not items and spec.fallback_selectors:
        items = _resolve_items(spec.fallback_selectors, casting, primary, changed)
        used_fallback = True
    if not items:
        raise RuleConfigError(f"{count} 变规则未选中任何取用文本")

    flags = _primary_flags(items, spec.primary)
    items = [
        FocusText(
            hexagram_role=item.hexagram_role,
            part=item.part,
            line_no=item.line_no,
            text=item.text,
            primary=flags[i],
            label=item.label,
        )
        for i, item in enumerate(items)
    ]
    rule_text = spec.text
    if used_fallback and spec.fallback_note:
        rule_text = f"{rule_text}（{spec.fallback_note}）"
    trace = TraceStep(
        step=count,
        moving_count=count,
        rule_id=profile.id,
        rule_text=rule_text,
        citation=profile.citation,
        selections=tuple(f"{'【主】' if item.primary else ''}{item.label}" for item in items),
    )
    return tuple(items), (trace,)


def list_primary_labels(items: Sequence[FocusText]) -> list[str]:
    return [item.label for item in items if item.primary]
