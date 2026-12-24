# -*- coding: utf-8 -*-
"""自适应自动 TTS 决策（Issue #11）。

优先级（高 → 低）：
1. ``/sing`` · NL 唱歌（各自钩子 stop_event，不进本决策）
2. NL 语音朗读（``adaptive_triggers`` 含 ``nl_voice``，不进自动钩子）
3. 智能模式 adaptive 触发（``smart_auto_tts_mode`` + ``voice_input``）
4. 经典概率掷骰（``smart_auto_tts_mode=false`` 时）

判定必须同时覆盖 decorate 与 llm_response 两入口：
- 非流式：``handle_auto_tts`` → ``plugin._should_auto_tts(event, uid)``
- 流式：``resolve_tts_active`` → 同一函数（事件级缓存一次）
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping
from typing import Any, Iterable

from astrbot.api import logger
from astrbot.api.message_components import Record

from .stream_compat import _event_extra, _set_event_extra

EXTRA_VOICE_INPUT = "_mimo_tts_mini_voice_input"
_QQ_AUDIO_EXTS = (".mp3", ".wav", ".ogg", ".m4a", ".amr", ".silk")

# 统一「智能触发条件」多选项（Dashboard checkbox）
ADAPTIVE_TRIGGER_CHOICES = ("voice_input", "nl_voice")
# 配置存储：list[str]（兼容旧逗号分隔字符串）
_ADAPTIVE_SPLIT_RE = re.compile(r"[\s,，、]+")

# NL 语音朗读白名单（严格句首匹配，避免「我想念你」类误触）
NL_VOICE_COMMAND_RE = re.compile(
    r"^(?:请|麻烦|帮忙)?"
    r"(?:"
    r"用语音(?:来)?(?:说|朗读|念)(?:一下)?|"
    r"语音(?:说|朗读|念)(?:一下)?|"
    r"用声音(?:说|朗读|念)(?:一下)?|"
    r"朗读(?:一下)?|"
    r"念一下"
    r")"
    r"(?P<content>.+)$",
    re.IGNORECASE,
)
_NL_CONTENT_MAX = 500
_NL_CONTENT_MIN = 2


def parse_adaptive_triggers(raw: Any) -> frozenset[str]:
    """归一化 adaptive_triggers → 仅含合法触发词的 frozenset。"""
    if raw is None:
        return frozenset()
    if isinstance(raw, (list, tuple, set, frozenset)):
        items: Iterable[Any] = raw
    else:
        items = _ADAPTIVE_SPLIT_RE.split(str(raw))
    allowed = set(ADAPTIVE_TRIGGER_CHOICES)
    out: set[str] = set()
    for item in items:
        token = str(item or "").strip().lower()
        if token and token in allowed:
            out.add(token)
    return frozenset(out)


def message_has_record(segments: Any) -> bool:
    """只检查本条消息的顶层组件，不展开引用和转发。"""
    return any(isinstance(seg, Record) for seg in segments or ())


def remember_voice_input(event: Any) -> None:
    """只记录肯定信号；没有 Record 时仍允许适配器原始结构兜底。"""
    try:
        if message_has_record(event.get_messages()):
            _set_event_extra(event, EXTRA_VOICE_INPUT, True)
    except Exception:
        # 唤醒阶段的过滤器不能因异常阻断宿主处理消息。
        logger.debug("[MiMO TTS] 无法读取转写前的消息链，稍后尝试兜底识别")


def _field(obj: Any, key: str) -> Any:
    return obj.get(key) if isinstance(obj, Mapping) else getattr(obj, key, None)


def _raw_voice_source(event: Any, raw: Any) -> str | None:
    platform = event.get_platform_name()
    if platform == "aiocqhttp":
        segments = _field(raw, "message")
        if isinstance(segments, (list, tuple)) and any(
            _field(seg, "type") == "record" for seg in segments
        ):
            return "OneBot 原始消息"
    elif platform in ("qq_official", "qq_official_webhook"):
        attachments = _field(raw, "attachments")
        if not isinstance(attachments, (list, tuple)):
            return None
        for item in attachments:
            kind = str(_field(item, "content_type") or _field(item, "contentType") or "").lower()
            name = str(_field(item, "filename") or _field(item, "name") or "").lower()
            if kind.startswith(("image", "video")):
                continue
            if kind.startswith("voice") or name.endswith(_QQ_AUDIO_EXTS):
                return "QQ 官方语音附件"
    return None


def voice_input_source(event: Any) -> str | None:
    if _event_extra(event, EXTRA_VOICE_INPUT) is True:
        return "STT 前事件标记"
    try:
        msg = getattr(event, "message_obj", None)
        if message_has_record(getattr(msg, "message", None)):
            return "当前消息链"
        raw = getattr(msg, "raw_message", None)
        if raw is not None:
            return _raw_voice_source(event, raw)
    except Exception:
        logger.debug("[MiMO TTS] 无法识别平台消息结构，按文字处理")
    return None


def is_voice_input(event: Any) -> bool:
    return voice_input_source(event) is not None


def log_trigger(plugin, message: str) -> None:
    logger.info("[MiMO TTS] %s", message)
    plugin.plog.info("AutoTTS", message)


def match_nl_voice_command(text: Any) -> str | None:
    """命中 NL 语音朗读白名单时返回待朗读正文，否则 None。"""
    raw = str(text or "").strip()
    if not raw or raw.startswith("/"):
        return None
    m = NL_VOICE_COMMAND_RE.match(raw)
    if not m:
        return None
    content = m.group("content").strip().strip("\"'“”‘’ 　")
    if len(content) < _NL_CONTENT_MIN:
        return None
    return content[:_NL_CONTENT_MAX]


def _session_gates_ok(plugin, uid: str) -> bool:
    """全局 auto_tts + 会话 tts_enabled（与经典路径一致）。"""
    if not plugin.config.get("auto_tts", True):
        log_trigger(plugin, "跳过自动语音：未开启自动朗读")
        return False
    settings = plugin._get_user_settings(uid)
    if not settings.get("tts_enabled", True):
        log_trigger(plugin, "跳过自动语音：当前会话语音已关闭")
        return False
    return True


def nl_voice_enabled(plugin) -> bool:
    """自然语言朗读是否启用（adaptive_triggers 含 nl_voice）。

    与 smart_auto_tts_mode 正交：勾了就生效，不必先开智能模式。
    """
    return "nl_voice" in parse_adaptive_triggers(
        getattr(plugin.config, "adaptive_triggers", None)
    )


def should_auto_tts(plugin, event: Any, uid: str) -> bool:
    """统一自动 TTS 决策：decorate / llm_response 共用。"""
    if not _session_gates_ok(plugin, uid):
        return False

    smart = bool(plugin.config.smart_auto_tts_mode)
    if smart:
        triggers = parse_adaptive_triggers(plugin.config.adaptive_triggers)
        # 仅 voice_input 影响自动出音；nl_voice 走独立监听器
        if "voice_input" not in triggers:
            log_trigger(plugin, "智能模式：未勾选语音输入，跳过自动语音")
            return False
        source = voice_input_source(event)
        if source:
            log_trigger(plugin, f"输入类型：语音；识别来源：{source}；智能模式：命中语音输入")
            return True
        log_trigger(plugin, "输入类型：文字；智能模式：跳过自动语音，保留文字")
        return False

    # 经典路径：概率掷骰
    probability = plugin.config.probability
    if probability <= 0:
        return False
    if probability >= 1:
        return True
    return random.random() < probability
