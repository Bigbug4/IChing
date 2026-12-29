# -*- coding: utf-8 -*-
"""应用服务：起卦与解卦编排（阶段 2，仅依赖核心引擎与只读内容包）。

本模块刻意不 import PySide6 / sqlite3 / 网络库；历史、导出、在线增强在后续阶段
以独立服务加入，GUI 只通过本服务提供的 DTO 与 Reading 获取展示数据。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..core.casting import DEFAULT_METHODS, perform_casting
from ..core.models import Reading
from ..core.reading import ReadingBuilder
from ..data.loader import ContentBundle, load_bundle

APP_VERSION = "0.5.0"

DISCLAIMER_TEXT = (
    "本软件是《易经》文化学习与自我反思工具，推演内容属文化学习与娱乐参考，"
    "不构成科学判断或决策依据，也不构成医疗、法律、投资、心理健康等专业建议；"
    "重大决策请咨询具备资质的专业人士。"
)

FOOTER_TEXT = "娱乐与文化参考 · 非科学决策依据"

CATEGORY_ORDER: tuple[tuple[str, str], ...] = (
    ("general", "综合"),
    ("career", "事业"),
    ("love", "情感"),
    ("wealth", "财运"),
    ("health", "健康"),
    ("study", "学业"),
    ("decision", "决策"),
)

RULE_ORDER: tuple[tuple[str, str], ...] = (
    ("zhuxi", "朱熹《易学启蒙》变爻取用"),
    ("nanjinhui", "南怀瑾说（备选）"),
)

MAX_QUESTION_LENGTH = 200


@dataclass(frozen=True)
class CastRequest:
    """起卦表单输入；由 GUI 构造，通过服务层校验与转换。"""

    question: str = ""
    category: str = "general"
    method: str = "coins3"
    rule_profile_id: str = "zhuxi"
    seed_text: str = ""

    @property
    def clean_question(self) -> Optional[str]:
        text = self.question.strip()
        return text or None


class AppService:
    """提供起卦、解卦与定向分析的唯一服务入口（阶段 2 无持久化）。"""

    def __init__(self, bundle: Optional[ContentBundle] = None) -> None:
        self.bundle = bundle if bundle is not None else load_bundle()
        self.builder = ReadingBuilder(
            catalog=self.bundle.catalog,
            profiles=self.bundle.profiles,
            templates=self.bundle.templates,
            content_version=self.bundle.content_version,
        )

    @staticmethod
    def parse_seed(text: str) -> Optional[int]:
        """把 seed 输入框文本解析为非负整数；空串表示使用系统真随机源。"""
        value = text.strip()
        if not value:
            return None
        if not value.isdigit():
            raise ValueError("复现 seed 必须为非负整数，留空即使用系统随机源")
        return int(value)

    def validate_request(self, request: CastRequest) -> None:
        if len(request.question) > MAX_QUESTION_LENGTH:
            raise ValueError(f"关注问题不超过 {MAX_QUESTION_LENGTH} 字")
        if request.method not in DEFAULT_METHODS:
            raise ValueError(f"未知推演方式: {request.method}")
        if request.rule_profile_id not in self.bundle.profiles:
            raise ValueError(f"未知规则档案: {request.rule_profile_id}")
        self.parse_seed(request.seed_text)

    def cast(self, request: CastRequest) -> Reading:
        """执行起卦并返回带定向分析的完整解读；输入非法时抛 ValueError。"""
        self.validate_request(request)
        casting = perform_casting(
            method=request.method,
            seed=self.parse_seed(request.seed_text),
            question=request.clean_question,
            category=request.category,
        )
        reading = self.builder.build(casting, rule_profile_id=request.rule_profile_id)
        return self.builder.with_analysis(reading, request.category)

    def with_category(self, reading: Reading, category: str) -> Reading:
        """切换定向分析分类（确定性，不改变起卦与取用文本）。"""
        return self.builder.with_analysis(reading, category)

    @property
    def content_version(self) -> str:
        return self.bundle.content_version

    @property
    def general_disclaimer(self) -> str:
        return self.bundle.templates.general_disclaimer or DISCLAIMER_TEXT
