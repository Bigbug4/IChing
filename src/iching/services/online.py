# -*- coding: utf-8 -*-
"""可选在线 AI 拓展解读（阶段 7）：OpenAI 兼容协议、离线优先、可失败可取消。

硬约束：
- 仅当用户显式开启、配置端点/模型并保存密钥后才发起网络请求；任何失败都不改变离线结果。
- 连接 3s / 读取 15s / 总预算 20s（可配置），仅网络错误与 5xx 最多重试 1 次。
- 返回内容显著标注「AI 生成，仅供拓展思路」，只追加不替换本地经文与模板解读。
- 密钥仅在内存中用于 Authorization 头，任何异常文案都会剥离密钥片段。
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Sequence

from ..core.models import Reading
from .app_service import APP_VERSION, DISCLAIMER_TEXT, FOOTER_TEXT
from .secrets_store import DEFAULT_KEY_REF, SecretStore, SecretStoreError

ONLINE_NOTICE = "AI 生成，仅供拓展思路 · 不替代离线经文与模板解读"
PRIVACY_NOTICE = (
    "开启后，你填写的关注问题与本卦取用文本将发送至你配置的服务端点；"
    "未开启或未保存密钥时完全不联网。请勿在此填写个人隐私或敏感信息。"
)

MAX_OUTPUT_CHARS = 2000
MAX_PROMPT_CHARS = 4500
SYSTEM_PROMPT = (
    "你是《易经》传统文化的文字拓展助手，只根据用户提供的离线解读材料做温和、克制的表达拓展。"
    "禁止对现实结果下结论、禁止断言性判断、禁止给出医疗/投资/法律/心理治疗建议、禁止虚构或改写经文。"
    "用简体中文写 150–300 字，可分为「文化意象」与「自省提示」两段，语气平和。"
    "结尾必须原样附一句：本内容由 AI 生成，仅供拓展思路，不构成决策依据。"
)

Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes]]


@dataclass(frozen=True)
class OnlineConfig:
    """在线配置；密钥不在其中，仅保存凭据引用名。"""

    enabled: bool = False
    endpoint: str = ""
    model: str = ""
    api_key_ref: str = DEFAULT_KEY_REF
    connect_timeout: float = 3.0
    read_timeout: float = 15.0
    total_timeout: float = 20.0
    max_retries: int = 1
    temperature: float = 0.7
    max_tokens: int = 600

    def normalized_url(self) -> str:
        """允许填写完整 chat/completions URL 或 /v1 基地址；非本机 http 明文被拒绝。"""
        url = self.endpoint.strip().rstrip("/")
        if not url:
            raise ValueError("请先填写服务端点")
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("https", "http"):
            raise ValueError("服务端点必须为 https://（本机测试可用 http://）")
        host = (parsed.hostname or "").lower()
        if parsed.scheme == "http" and host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("为保护密钥安全，非本机端点必须使用 https://")
        if not host:
            raise ValueError("服务端点缺少主机名")
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        return url

    def validate(self) -> None:
        self.normalized_url()
        if not self.model.strip():
            raise ValueError("请先填写模型名称")
        if not (0.1 <= self.total_timeout <= 120):
            raise ValueError("总超时需在 0.1–120 秒之间")
        if self.connect_timeout <= 0 or self.read_timeout <= 0:
            raise ValueError("超时参数必须大于 0")


@dataclass(frozen=True)
class EnhanceOutcome:
    """在线请求结果；失败时 text 为空并带可展示的 code/message。"""

    ok: bool
    text: str = ""
    model: str = ""
    error_code: str = ""
    error_message: str = ""
    elapsed_ms: float = 0.0
    notice: str = ONLINE_NOTICE

    def render_block(self) -> str:
        """结果页展示块：显著标注 AI 生成与非决策依据。"""
        return f"{self.notice}\n\n{self.text}\n\n{FOOTER_TEXT} · {DISCLAIMER_TEXT}"


ERROR_MESSAGES = {
    "disabled": "在线增强未开启，已保留离线解读",
    "invalid_config": "在线配置不完整或端点不安全，已保留离线解读",
    "no_key": "尚未保存 API 密钥，已保留离线解读",
    "secret_store": "系统凭据存储不可用，已保留离线解读",
    "timeout": "在线服务超时，已保留离线解读",
    "network": "无法连接在线服务，已保留离线解读",
    "http_401": "在线服务鉴权失败（401），请检查密钥，已保留离线解读",
    "http_403": "在线服务拒绝访问（403），已保留离线解读",
    "http_429": "在线服务限流（429），请稍后再试，已保留离线解读",
    "http_5xx": "在线服务暂时不可用（5xx），已保留离线解读",
    "http_error": "在线服务返回错误，已保留离线解读",
    "invalid_json": "在线服务返回格式异常，已保留离线解读",
    "empty": "在线服务返回空内容，已保留离线解读",
    "cancelled": "已取消在线增强，离线解读不受影响",
}


def sanitize_error(text: str, secret: Optional[str] = None) -> str:
    """剥离密钥并限制长度，防止密钥随提示或日志泄露。"""
    cleaned = " ".join(str(text).split())
    if secret:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned[:180]


def _default_transport(url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status), response.read()
    except urllib.error.HTTPError as exc:
        # urlopen 对 4xx/5xx 抛 HTTPError；转为统一 (status, body) 供上层分类处理。
        try:
            return int(exc.code), exc.read()
        finally:
            exc.close()


def build_prompt(reading: Reading) -> str:
    """从 Reading 白名单字段构造确定性 prompt，不携带历史、设置或密钥。"""
    c = reading.casting
    step = reading.trace[0]
    parts = [
        f"关注问题：{c.question or '（未填写）'}",
        f"关注领域：{c.category}",
        f"本卦：第{reading.primary.number}卦 {reading.primary.name}（{reading.primary.key}，"
        f"{reading.primary.upper}上{reading.primary.lower}下）",
        f"之卦：{reading.changed.name if reading.changed else '无'}",
        "动爻：" + ("、".join(str(p) for p in c.moving_positions) if c.moving_positions else "无（静卦）"),
        f"取用规则：{reading.rule_profile_id} v{reading.rule_profile_version} · {step.rule_text}",
        "取用经文：" + "；".join(f"{item.label} {item.text}" for item in reading.focus_texts),
        f"白话：{reading.primary.translation}",
        "关键词：" + "、".join(reading.primary.keywords),
        f"核心启示：{reading.primary.insight}",
    ]
    analysis = reading.analysis or {}
    questions = analysis.get("reflection_questions") or []
    if questions:
        parts.append("反思问题：" + "；".join(str(q) for q in questions))  # type: ignore[union-attr]
    prompt = "\n".join(parts)
    return prompt[:MAX_PROMPT_CHARS]


def _extract_content(payload: Any) -> str:
    """解析 OpenAI 兼容响应；拒绝非法结构或空文本。"""
    if not isinstance(payload, dict):
        return ""
    choices = payload.get("choices")
    if not isinstance(choices, Sequence) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""
    message = first.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            str(chunk.get("text", "")) for chunk in content if isinstance(chunk, dict)
        )
    if not isinstance(content, str):
        return ""
    cleaned = "".join(ch if (ch >= " " or ch in "\n\t") else "" for ch in content).strip()
    return cleaned[:MAX_OUTPUT_CHARS]


def _failure(code: str, secret: Optional[str], detail: str = "", elapsed_ms: float = 0.0) -> EnhanceOutcome:
    base = ERROR_MESSAGES.get(code, ERROR_MESSAGES["http_error"])
    extra = sanitize_error(detail, secret) if detail else ""
    msg = f"{base}（{extra}）" if extra and extra not in base else base
    return EnhanceOutcome(ok=False, error_code=code, error_message=msg, elapsed_ms=elapsed_ms)


class OnlineEnhancer:
    """执行在线拓展请求；可被注入 transport 以便在测试中完全离线验证。"""

    def __init__(
        self,
        config: OnlineConfig,
        secrets: SecretStore,
        *,
        transport: Optional[Transport] = None,
    ) -> None:
        self.config = config
        self.secrets = secrets
        self._transport = transport or _default_transport
        self._last_request_key: Optional[str] = None

    def with_config(self, config: OnlineConfig) -> OnlineEnhancer:
        """沿用同一密钥存储与传输实现（含测试注入），仅更新配置。"""
        return OnlineEnhancer(config, self.secrets, transport=self._transport)

    def _error_class(self, status: int) -> str:
        if status == 401:
            return "http_401"
        if status == 403:
            return "http_403"
        if status == 429:
            return "http_429"
        if 500 <= status < 600:
            return "http_5xx"
        return "http_error"

    def _call_once(
        self,
        url: str,
        headers: dict[str, str],
        body: bytes,
        timeout: float,
        secret: str,
        started: float,
    ) -> tuple[Optional[str], Optional[EnhanceOutcome], bool]:
        """返回 (文本, 失败结果, 是否可重试)。"""
        try:
            status, raw = self._transport(url, headers, body, timeout)
        except urllib.error.HTTPError as exc:
            try:
                status, raw = int(exc.code), exc.read()
            finally:
                exc.close()
        except (TimeoutError, OSError) as exc:
            is_timeout = isinstance(exc, TimeoutError) or "timed out" in str(exc).lower()
            return None, _failure(
                "timeout" if is_timeout else "network", secret, str(exc),
                round((time.monotonic() - started) * 1000, 1),
            ), True
        except Exception as exc:  # noqa: BLE001 - 任何传输异常都须安全降级
            return None, _failure(
                "network", secret, str(exc),
                round((time.monotonic() - started) * 1000, 1),
            ), True

        if status >= 400:
            code = self._error_class(status)
            detail = ""
            try:
                err = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(err, dict) and isinstance(err.get("error"), dict):
                    detail = str(err["error"].get("message", ""))
            except ValueError:
                pass
            return None, _failure(
                code, secret, detail,
                round((time.monotonic() - started) * 1000, 1),
            ), code == "http_5xx"

        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            return None, _failure(
                "invalid_json", secret, str(exc),
                round((time.monotonic() - started) * 1000, 1),
            ), False

        text = _extract_content(payload)
        if not text:
            return None, _failure(
                "empty", secret, elapsed_ms=round((time.monotonic() - started) * 1000, 1)
            ), False
        model = ""
        if isinstance(payload, dict) and isinstance(payload.get("model"), str):
            model = payload["model"]
        return text, None, False

    def _request(
        self,
        prompt: str,
        *,
        max_tokens: int,
        cancel_event: Optional[threading.Event] = None,
    ) -> EnhanceOutcome:
        started = time.monotonic()
        deadline = started + self.config.total_timeout

        if cancel_event and cancel_event.is_set():
            return _failure("cancelled", None, elapsed_ms=0.0)
        if not self.config.enabled:
            return _failure("disabled", None)
        try:
            self.config.validate()
            url = self.config.normalized_url()
        except ValueError as exc:
            return _failure("invalid_config", None, str(exc))

        try:
            secret = self.secrets.get(self.config.api_key_ref)
        except SecretStoreError as exc:
            return _failure("secret_store", None, str(exc))
        if not secret:
            return _failure("no_key", None)
        # 仅在内存中保存密钥用于错误文案脱敏；请求结束后清除引用
        self._last_request_key = secret

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {secret}",
            "User-Agent": f"IChingDesktop/{APP_VERSION}",
        }
        body = json.dumps(
            {
                "model": self.config.model.strip(),
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": self.config.temperature,
                "max_tokens": max_tokens,
                "stream": False,
            },
            ensure_ascii=False,
        ).encode("utf-8")

        attempts = 0
        max_attempts = 1 + max(0, min(self.config.max_retries, 2))
        try:
            while attempts < max_attempts:
                if cancel_event and cancel_event.is_set():
                    return _failure("cancelled", secret, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return _failure("timeout", secret, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
                timeout = max(0.05, min(self.config.read_timeout, remaining))
                text, failure, retryable = self._call_once(
                    url, headers, body, timeout, secret, started
                )
                if text is not None:
                    return EnhanceOutcome(
                        ok=True,
                        text=text,
                        model=self.config.model.strip(),
                        elapsed_ms=round((time.monotonic() - started) * 1000, 1),
                    )
                assert failure is not None
                if not retryable or attempts + 1 >= max_attempts:
                    return failure
                if cancel_event and cancel_event.wait(0.15):
                    return _failure("cancelled", secret, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
                attempts += 1
            return _failure("network", secret, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
        finally:
            self._last_request_key = None

    def enhance(self, reading: Reading, *, cancel_event: Optional[threading.Event] = None) -> EnhanceOutcome:
        """为离线 Reading 追加 AI 拓展文本；失败时返回带原因的失败结果。"""
        return self._request(build_prompt(reading), max_tokens=self.config.max_tokens, cancel_event=cancel_event)

    def test_connection(self, *, cancel_event: Optional[threading.Event] = None) -> EnhanceOutcome:
        """设置页测试连接：极短请求，同样校验端点、密钥与响应结构。"""
        return self._request("请仅回复：通", max_tokens=8, cancel_event=cancel_event)
