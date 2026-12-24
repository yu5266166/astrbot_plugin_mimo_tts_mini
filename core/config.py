# -*- coding: utf-8 -*-
"""
Configuration manager for astrbot_plugin_mimo_tts_mini.
Reads _conf_schema.json and manages plugin settings.

Supports nested schema (type: "object" with items) by flattening
into a internal dict for backward-compatible property access.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any, Optional

from astrbot.api import logger

from .constants import SUPPORTED_AUDIO_FORMATS, VOICE_IDS

# ── 唱歌风格库约束（sing-mode-feature.md §8.2 输入卫生） ──
SING_STYLES_MAX = 20
_SING_NAME_MAX = 20
_SING_STYLE_TEXT_MAX = 200
_SING_TAGS_MAX = 5


def normalize_sing_style_tags(raw: Any) -> list[str]:
    """演绎词（纯文本，多个用顿号/逗号/空格分隔，如 "轻笑、气声"）。

    v2.2.4 起仅支持字符串写法（摒弃 ["[轻笑]"] 旧数组写法）。
    """
    if not isinstance(raw, str):
        return []
    parts = [p.strip() for p in re.split(r"[\s,，、]+", raw) if p.strip()]
    return parts[:_SING_TAGS_MAX]


STYLE_EXAMPLES_PRESET = (
    "[\n"
    '  {\n    "name": "温柔甜美",\n    "words": "温柔 甜美",\n    "examples": ['
    '"像融化的棉花糖一样温柔，声音软糯清甜，尾音轻轻上扬，语速放缓",'
    '"像午后阳光里的一杯热牛奶，温柔绵密，每一句都带着甜甜的笑意"\n    ]\n  },\n'
    '  {\n    "name": "磁性低沉",\n    "words": "磁性 深沉",\n    "examples": ['
    '"像午夜电台的主播，磁性沙哑，句句都带停顿与余韵，语速沉缓"\n    ]\n  },\n'
    '  {\n    "name": "活泼俏皮",\n    "words": "活泼 俏皮",\n    "examples": ['
    '"像清晨的第一声鸟鸣，轻快雀跃，尾音总爱往上跳一跳，气息明快"\n    ]\n  },\n'
    '  {\n    "name": "清亮空灵",\n    "words": "清亮 空灵",\n    "examples": ['
    '"像山涧泉水一样清亮通透，尾音带一丝空灵的余韵，气声自然"\n    ]\n  },\n'
    '  {\n    "name": "御姐高冷",\n    "words": "御姐音 高冷",\n    "examples": ['
    '"像职场精英的从容开场，御姐音高冷利落，语气笃定，句尾干脆"\n    ]\n  },\n'
    '  {\n    "name": "慵懒安逸",\n    "words": "慵懒",\n    "examples": ['
    '"像午后窝在沙发里的惬意，慵懒随性，语速不紧不慢，尾音拖得舒展"\n    ]\n  }\n]'
)


def _normalize_style_entry(
    name: str,
    style: Any,
    tags: Any,
    voice: Any,
    speed: Any = None,
    pitch: Any = None,
    style_tags: Any = None,
) -> dict:
    try:
        speed_val = (
            max(0.5, min(2.0, float(speed))) if speed not in (None, "") else None
        )
    except (TypeError, ValueError):
        speed_val = None
    try:
        pitch_val = max(-12, min(12, int(pitch))) if pitch not in (None, "") else None
    except (TypeError, ValueError):
        pitch_val = None
    return {
        "name": str(name).strip()[:_SING_NAME_MAX],
        "style": str(style or "").strip()[:_SING_STYLE_TEXT_MAX],
        "tags": normalize_sing_style_tags(tags),
        # 显式风格标签词（v2.2.14）：注入 assistant 开头 (唱歌 词…) 括号，
        # 支持自定义词；与 tags（演绎词，走 user 通道）职责分离
        "style_tags": normalize_sing_style_tags(style_tags),
        "voice": str(voice or "").strip()[:_SING_NAME_MAX],
        "speed": speed_val,
        "pitch": pitch_val,
    }


def _loads_lenient(text: str):
    """容错 JSON 解析：直接解析 → 全角引号转换重试 → 裸对象序列自动补数组括号。

    覆盖两类高频手误：多个对象逗号并列但缺数组括号；粘贴带入全角引号。
    仍失败返回 None（调用方回退空库）。
    """
    try:
        return json.loads(text)
    except ValueError:
        pass
    repaired = (
        text.replace(chr(8220), chr(34))
        .replace(chr(8221), chr(34))
        .replace(chr(8216), chr(39))
        .replace(chr(8217), chr(39))
    )
    for candidate in (repaired, "[" + repaired + "]", "[" + text + "]"):
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def normalize_sing_styles(raw: Any) -> list[dict]:
    """归一化唱歌风格库 → list[{name,style,tags,voice}]。

    输入为 JSON 字符串（text+editor_mode 配置，配置面板已内置换行预设示例）；
    v2.2.4 起仅支持 JSON 格式（摒弃行式与旧 tags 数组写法）。
    容错：JSON 解析失败/非法项跳过不整体报错；组数上限 SING_STYLES_MAX。
    """
    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict):
        # 单个裸对象（已解析）也视作单组库
        entries = [raw]
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        parsed = _loads_lenient(text)
        if parsed is None:
            return []
        if isinstance(parsed, dict):
            parsed = [parsed]
        if not isinstance(parsed, list):
            return []
        entries = parsed
    else:
        return []
    items: list[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not str(entry.get("name", "")).strip():
            continue
        items.append(
            _normalize_style_entry(
                entry.get("name", ""),
                entry.get("style", ""),
                entry.get("tags", ""),
                entry.get("voice", ""),
                entry.get("speed"),
                entry.get("pitch"),
                entry.get("style_tags"),
            )
        )
    return items[:SING_STYLES_MAX]


def find_sing_style(styles: list[dict], name: str) -> Optional[dict]:
    """在风格库中查找：精确匹配 → 包含匹配。未命中返回 None。"""
    name = str(name or "").strip()
    if not name:
        return None
    for s in styles:
        if s["name"] == name:
            return s
    for s in styles:
        if name in s["name"] or s["name"] in name:
            return s
    return None


def resolve_sing_style(
    styles: list[dict],
    named: str,
    prompt_override: str,
    bracket_styles: list[str],
) -> tuple[str, list[str], str, Optional[dict]]:
    """解析唱歌风格优先级链，返回 (风格文本, 静态标签, 来源, 命中的组或 None)。

    优先级（v2.2.1 起，无全局兜底——(唱歌) 标签由 /sing 自动注入）：
      1. -p 一次性提示词 / 括号风格词（同级叠加，覆盖组内 style 文本）
      2. -s 一次性组名 / 会话 sing_style（命名组）
      3. 都无 → 仅 (唱歌) 标签
    组的静态 tags 与 voice 和 style 文本正交：style 被 -p 覆盖时 tags/voice 仍生效。
    """
    named = str(named or "").strip()
    group = find_sing_style(styles, named) if named else None
    group_tags = list(group["tags"]) if group else []
    group_style = str(group["style"]).strip() if group else ""

    free_parts: list[str] = []
    po = str(prompt_override or "").strip()
    if po:
        free_parts.append(po[:_SING_STYLE_TEXT_MAX])
    free_parts.extend(w for w in bracket_styles if w)

    if free_parts:
        return "，".join(free_parts), group_tags, "free", group
    if group_style:
        return group_style, group_tags, f"group:{group['name']}", group
    return "", [], "none", group


SCHEMA = json.loads(
    (Path(__file__).resolve().parents[1] / "_conf_schema.json").read_text(
        encoding="utf-8"
    )
)
FIELDS = {
    key: (group, spec)
    for group, section in SCHEMA.items()
    for key, spec in section["items"].items()
}
_EXAMPLES = json.loads(STYLE_EXAMPLES_PRESET)
for _entry in _EXAMPLES:
    _entry["words"] = _entry["words"].split()


class ConfigManager:
    """Plugin configuration manager.

    AstrBot stores plugin config as nested dicts when schema uses
    ``type: "object"``.  This class flattens the nested structure so
    that all existing property accessors (``self.config.api_key`` etc.)
    continue to work unchanged.
    """

    def __init__(self, config: dict):
        raw_cfg: dict = config if isinstance(config, dict) else {}
        # AstrBotConfig: AstrBot 注入的配置对象，带 save_config() 才能落盘
        self._raw = raw_cfg
        self._save_fn = getattr(raw_cfg, "save_config", None)
        if not callable(self._save_fn):
            self._save_fn = None
        self.refresh()

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value by flat key."""
        return self._flat.get(key, default)

    def set(self, key: str, value: Any, *, persist: bool = True) -> None:
        """Set a config value and persist it.

        `_flat` 与嵌套 `_cfg` 同步更新；默认立即 `save_config()`，让
        WebUI / 命令写入与 Dashboard 保存在同一份磁盘配置上（重启不丢）。
        """
        self.bulk_update({key: value}, persist=persist)

    def bulk_update(self, values: dict, *, persist: bool = True) -> bool:
        before = copy.deepcopy(dict(self._raw))
        for key, value in values.items():
            group, _ = FIELDS[key]
            if key in self._raw and group not in self._raw:
                self._raw[key] = value
            else:
                self._raw.setdefault(group, {})[key] = value
        saved = not persist or self.save()
        if not saved:
            self._raw.clear()
            self._raw.update(before)
        self.refresh()
        return saved

    def save(self) -> bool:
        """Persist the live AstrBotConfig; no-op when unavailable (unit tests)."""
        if self._save_fn is None:
            return False
        try:
            self._save_fn()
            return True
        except Exception:
            logger.warning(
                "MiMO TTS（简化版）: failed to persist plugin config to disk",
                exc_info=True,
            )
            return False

    def refresh(self) -> None:
        """Re-flatten from the live config object.

        Dashboard 保存会先写盘再热重载插件；同进程内读取前刷新可保证
        WebUI 拿到的一定是最新已落盘值。
        """
        self._flat = {}
        for key, (group, spec) in FIELDS.items():
            section = self._raw.get(group, {})
            if not isinstance(section, dict):
                section = {}
            self._flat[key] = section.get(
                key, self._raw.get(key, copy.deepcopy(spec["default"]))
            )
        if str(self._flat["default_voice"]) not in VOICE_IDS:
            self._flat["default_voice"] = "mimo_default"
        if self._flat["model"] not in FIELDS["model"][1]["options"]:
            self._flat["model"] = FIELDS["model"][1]["default"]

    @property
    def style_examples(self) -> list[dict]:
        return _EXAMPLES

    # ── Typed property accessors ──

    @property
    def api_key(self) -> str:
        # 常见粘贴带空格/换行，直接用于鉴权会 401
        return str(self._flat.get("api_key", "") or "").strip()

    @property
    def api_base_url(self) -> str:
        return str(self._flat.get("api_base_url", "") or "").strip()

    @property
    def model(self) -> str:
        return str(self._flat.get("model", "mimo-v2.5-tts"))

    @property
    def default_voice(self) -> str:
        return str(self._flat.get("default_voice", "mimo_default"))

    @property
    def sing_voice(self) -> str:
        return str(self._flat.get("sing_voice", ""))

    @property
    def sing_styles(self) -> list[dict]:
        """归一化后的唱歌风格库（JSON 字符串/行式/list 双格式，见 normalize_sing_styles）。"""
        return normalize_sing_styles(self._flat.get("sing_styles", "[]"))

    def find_sing_style_by_name(self, name: str) -> Optional[dict]:
        return find_sing_style(self.sing_styles, name)

    @property
    def sing_lyrics_polish(self) -> bool:
        return bool(self._flat.get("sing_lyrics_polish", False))

    @property
    def sing_polish_llm_provider(self) -> str:
        """唱歌润色专用 Provider：留空回退通用润色 Provider，再留空用当前对话模型。"""
        return str(self._flat.get("sing_polish_llm_provider", "") or "")

    @property
    def sing_style_source(self) -> str:
        """唱歌风格注入源：prompt=user 自然语言描述（默认，官方唱歌风格通道，实测稳定）；
        tag=assistant 括号风格标签（实验：实测 (唱歌 词…) 多风格组合会朗读，供未来模型/格式验证）；
        off=关闭风格注入。"""
        return str(self._flat.get("sing_style_source", "prompt") or "prompt")

    @property
    def sing_polish_timeout(self) -> int:
        """润色 LLM 超时（秒，0=不限制）。"""
        try:
            value = int(self._flat.get("sing_polish_timeout", 20) or 0)
        except (ValueError, TypeError):
            value = 20
        return max(0, value)

    @property
    def sing_polish_cache_ttl(self) -> int:
        """润色结果缓存 TTL（秒，0=关闭）。"""
        try:
            value = int(self._flat.get("sing_polish_cache_ttl", 600) or 0)
        except (ValueError, TypeError):
            value = 600
        return max(0, value)

    @property
    def sing_tag_prompt(self) -> str:
        """标签筛选 LLM 模板（第 3 层兜底；留空用内置 SING_TAG_PROMPT）。"""
        return str(self._flat.get("sing_tag_prompt", "") or "")

    @property
    def sing_direct_prompt(self) -> str:
        return str(self._flat.get("sing_direct_prompt", "") or "")

    @property
    def nl_sing_enabled(self) -> bool:
        return bool(self._flat.get("nl_sing_enabled", False))

    @property
    def nl_sing_tool(self) -> bool:
        """NL 唱歌 LLM 工具兜底开关（需与 nl_sing_enabled 同时开启）。"""
        return bool(self._flat.get("nl_sing_tool", False))

    @property
    def nl_sing_cooldown(self) -> int:
        try:
            value = int(self._flat.get("nl_sing_cooldown", 30))
        except (ValueError, TypeError):
            value = 30
        return max(0, min(3600, value))

    @property
    def probability(self) -> float:
        try:
            value = float(self._flat.get("probability", 0.8))
        except (ValueError, TypeError):
            value = 0.8
        return max(0.0, min(1.0, value))

    @property
    def smart_auto_tts_mode(self) -> bool:
        """Issue #11：智能自适应自动 TTS（on=不掷骰，按 triggers）。"""
        return bool(self._flat.get("smart_auto_tts_mode", False))

    @property
    def adaptive_triggers(self) -> list:
        """智能触发条件（list+checkbox；兼容旧字符串）。"""
        raw = self._flat.get("adaptive_triggers", ["voice_input"])
        if isinstance(raw, (list, tuple)):
            return [str(x) for x in raw]
        return [p.strip() for p in re.split(r"[\s,，、]+", str(raw or "")) if p.strip()]

    @property
    def default_speed(self) -> float:
        try:
            value = float(self._flat.get("default_speed", 1.0))
        except (ValueError, TypeError):
            value = 1.0
        return max(0.5, min(2.0, value))

    @property
    def send_text_with_tts(self) -> bool:
        return bool(self._flat.get("send_text_with_tts", True))

    @property
    def send_text_async(self) -> bool:
        return bool(self._flat.get("send_text_async", False))

    @property
    def default_pitch(self) -> int:
        try:
            value = int(self._flat.get("default_pitch", 0))
        except (ValueError, TypeError):
            value = 0
        return max(-12, min(12, value))

    @property
    def emotion_override(self) -> str:
        return str(self._flat.get("emotion_override", ""))

    @property
    def style_hint(self) -> str:
        return str(self._flat.get("style_hint", ""))

    @property
    def breath_enabled(self) -> bool:
        return bool(self._flat.get("breath_enabled", False))

    @property
    def stress_enabled(self) -> bool:
        return bool(self._flat.get("stress_enabled", False))

    @property
    def laughter_enabled(self) -> bool:
        return bool(self._flat.get("laughter_enabled", False))

    @property
    def pause_enabled(self) -> bool:
        return bool(self._flat.get("pause_enabled", False))

    @property
    def tts_example_inject(self) -> bool:
        """普通 TTS 风格示例注入开关（§14.9 P2，默认关）。"""
        return bool(self._flat.get("tts_example_inject", False))

    @property
    def audio_format(self) -> str:
        value = str(self._flat.get("audio_format", "wav") or "").lower().strip()
        return value if value in SUPPORTED_AUDIO_FORMATS else "wav"

    @property
    def min_text_length(self) -> int:
        try:
            value = int(self._flat.get("min_text_length", 5))
        except (ValueError, TypeError):
            value = 5
        return max(0, value)

    @property
    def max_text_length(self) -> int:
        try:
            value = int(self._flat.get("max_text_length", 500))
        except (ValueError, TypeError):
            value = 500
        # min > max 会让 should_skip 永久命中：至少保留 1 字余量
        return max(self.min_text_length + 1, value)

    @property
    def timeout(self) -> int:
        try:
            value = int(self._flat.get("timeout", 60))
        except (ValueError, TypeError):
            value = 60
        return max(1, value)

    @property
    def max_retries(self) -> int:
        try:
            value = int(self._flat.get("max_retries", 2))
        except (ValueError, TypeError):
            value = 2
        return max(0, value)

    @property
    def enable_plugin_log(self) -> bool:
        return bool(self._flat.get("enable_plugin_log", False))

    # ── Voice polish (LLM) ──

    @property
    def enable_voice_polish(self) -> bool:
        return bool(self._flat.get("enable_voice_polish", False))

    @property
    def display_polished_text(self) -> bool:
        """展示文字使用润色后文本，与语音内容一致（兜底小模型改写原文）。"""
        return bool(self._flat.get("display_polished_text", False))

    @property
    def stream_llm_tts_compat(self) -> bool:
        """AstrBot LLM 流式输出开启时，是否仍自动出语音（P1）。"""
        return bool(self._flat.get("stream_llm_tts_compat", True))

    @property
    def tts_stream_synthesis(self) -> bool:
        """P3：default 模型是否尝试 MiMO API 流式合成（默认关）。"""
        return bool(self._flat.get("tts_stream_synthesis", False))

    @property
    def stream_tts_timeout(self) -> int:
        try:
            value = int(self._flat.get("stream_tts_timeout", 60))
        except (ValueError, TypeError):
            value = 60
        return max(5, value)

    @property
    def polish_llm_provider(self) -> str:
        return str(self._flat.get("polish_llm_provider", "") or "")

    @property
    def polish_prompt(self) -> str:
        return str(self._flat.get("polish_prompt", "") or "")

    # ── Model hyperparameters ──

    @property
    def temperature(self) -> float:
        """采样温度。较高值使输出更随机，较低值使输出更确定。TTS 默认 0.6。"""
        try:
            value = float(self._flat.get("temperature", 0.6))
        except (ValueError, TypeError):
            value = 0.6
        return max(0.0, min(1.5, value))

    @property
    def top_p(self) -> float:
        """核采样概率阈值。值越高生成多样性越高。默认 0.95。"""
        try:
            value = float(self._flat.get("top_p", 0.95))
        except (ValueError, TypeError):
            value = 0.95
        return max(0.01, min(1.0, value))
