# -*- coding: utf-8 -*-
"""只读资源加载：兼容源码运行与 PyInstaller 打包（importlib.resources）。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from typing import Any

from iching.core.hexagrams import HexagramCatalog
from iching.core.rule_engine import RuleProfile, parse_rule_profile
from iching.core.templates import TemplateRepository
from .validators import ContentValidationError, hexagram_from_record, validate_content_pack

RULE_IDS = ("zhuxi", "nanjinhui")
DEFAULT_RULE_PROFILE = "zhuxi"


@dataclass(frozen=True)
class ContentBundle:
    catalog: HexagramCatalog
    profiles: dict[str, RuleProfile]
    templates: TemplateRepository
    content_version: str
    default_rule_profile: str = DEFAULT_RULE_PROFILE


def _read_json(relative: str) -> dict[str, Any]:
    path = resources.files("iching.data").joinpath("resources", relative)
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_content_pack() -> dict[str, Any]:
    data = _read_json("hexagrams.json")
    validate_content_pack(data)
    return data


def load_rule_profiles() -> dict[str, RuleProfile]:
    profiles: dict[str, RuleProfile] = {}
    for rule_id in RULE_IDS:
        raw = _read_json(f"rules/{rule_id}.json")
        profile = parse_rule_profile(raw)
        if profile.id != rule_id:
            raise ContentValidationError(f"规则文件 id 与文件名不一致: {rule_id} vs {profile.id}")
        profiles[rule_id] = profile
    return profiles


def load_templates() -> TemplateRepository:
    return TemplateRepository(_read_json("templates.json"))


def load_bundle() -> ContentBundle:
    """加载并校验全部只读内容；任一项失败立即抛错。"""
    pack = load_content_pack()
    hexagrams = tuple(hexagram_from_record(rec) for rec in pack["hexagrams"])
    return ContentBundle(
        catalog=HexagramCatalog(hexagrams),
        profiles=load_rule_profiles(),
        templates=load_templates(),
        content_version=str(pack["content_version"]),
    )
