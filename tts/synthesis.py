# -*- coding: utf-8 -*-
"""TTS synthesis orchestration for MiMO TTS plugin.

Handles voice resolution, prompt building, and actual synthesis.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from uuid import uuid4

from astrbot.api import logger

from ..core.constants import MIMO_VOICE_LIST, VOICE_IDS
from ..core.style_lib import (
    EMOTION_TO_TAG,
    match_style_examples,
)
from ..core.text_utils import strip_markdown_symbols
from ..tts.mimo_provider import MiMOProvider
from ..tts.prompt_builder import build_control_prompt
from .sing import prepare_sing


def merge_prompt_parts(*parts: Optional[str]) -> str:
    """Merge multiple prompt parts with Chinese comma separator."""
    merged: list[str] = []
    for part in parts:
        text = str(part or "").strip().strip("，,")
        if text:
            merged.append(text)
    return "，".join(merged)


class TTSSynthesizer:
    """Orchestrates TTS synthesis: voice resolution, prompt building."""

    def __init__(self, config, data_dir: Path):
        self._config = config
        self._data_dir = data_dir
        self._provider: Optional[MiMOProvider] = None
        # 歌词润色回调（main.py 注入 _polish_lyrics_with_llm）：
        # None 或配置开关关闭时零影响（sing-mode-feature.md §4.3）
        self.lyrics_polisher = None

    @property
    def provider(self) -> Optional[MiMOProvider]:
        return self._provider

    def ensure_provider(self) -> Optional[MiMOProvider]:
        """Get or create the TTS provider."""
        if self._provider is not None:
            return self._provider

        api_key = self._config.api_key
        if not api_key:
            return None

        api_base_url = self._config.api_base_url
        if not api_base_url:
            logger.warning(
                "MiMO TTS（简化版）: api_base_url not configured. "
                "Please set your API Base URL in plugin config. "
                "Different MiMO plan types use different URLs."
            )
            return None

        self._provider = MiMOProvider(
            api_key=api_key,
            base_url=api_base_url,
            model=self._config.model,
            voice=self._config.default_voice,
            audio_format=self._config.get("audio_format", "wav"),
            timeout=self._config.get("timeout", 60),
            max_retries=self._config.get("max_retries"),
        )
        return self._provider

    async def close_provider(self) -> None:
        """Close the TTS provider session."""
        if self._provider is not None:
            try:
                await self._provider.close()
            except Exception:
                pass
            self._provider = None

    def resolve_voice(self, voice_id: str) -> str:
        """Resolve voice ID to a valid voice."""
        return voice_id if voice_id in VOICE_IDS else self._config.default_voice

    def _map_sing_voice_candidate(self, candidate: str) -> str:
        """唱歌音色候选映射：风格库名 → 该组绑定 voice；预置音色/其他值原样返回。"""
        name = str(candidate or "").strip()
        if not name or any(v["id"] == name for v in MIMO_VOICE_LIST):
            return name
        group = self._config.find_sing_style_by_name(name)
        if group and group.get("voice"):
            return str(group["voice"]).strip()
        return name

    def build_prompt(
        self,
        uid: str,
        get_user_settings,
        emotion_override: Optional[str] = None,
        uset: Optional[dict] = None,
    ) -> str:
        """Build the user-role control prompt.

        Args:
            uset: 已合并 settings_override 的设置副本；None 时回读持久化设置。
                  传入合并副本是必须的：否则 /mimo_say、WebUI 的单次参数
                  覆盖不会进入控制提示词（v2.1.2 修复）。
        """
        if uset is None:
            uset = get_user_settings(uid)
        style = self._config.style_hint
        return build_control_prompt(
            emotion=emotion_override
            if emotion_override is not None
            else (uset["emotion"] or None),
            speed=uset["speed"],
            pitch=uset["pitch"],
            breath=uset["breath"],
            sing=False,
            stress=uset["stress"],
            laughter=uset["laughter"],
            pause=uset["pause"],
            dialect=uset["dialect"],
            volume=uset["volume"],
            style_hint=style or None,
        )

    async def do_tts(
        self,
        text: str,
        uid: str,
        get_user_settings,
        get_effective_audio_format,
        format_override: Optional[str] = None,
        emotion_override: Optional[str] = None,
        settings_override: Optional[dict] = None,
    ) -> Optional[Path]:
        """Run TTS and return the audio file path."""
        provider = self.ensure_provider()
        if not provider:
            raise RuntimeError("API Key 未配置。请在配置中设置 api_key。")

        uset = dict(get_user_settings(uid))
        if settings_override:
            uset: dict = {**uset, **settings_override}
        prompt = self.build_prompt(
            uid, get_user_settings, emotion_override=emotion_override, uset=uset
        )
        requested_fmt = format_override or get_effective_audio_format(uid)
        fmt = requested_fmt

        sing_voice_override = uset.get("sing_voice_override")
        if uset["sing"] and sing_voice_override:
            current_voice = self.resolve_voice(
                self._map_sing_voice_candidate(sing_voice_override)
            )
            uset["voice"] = current_voice
        elif uset["sing"]:
            is_custom_voice = uset["voice"] != self._config.default_voice
            if not is_custom_voice:
                sing_voice_cfg = self._config.sing_voice.strip()
                if sing_voice_cfg:
                    current_voice = self.resolve_voice(
                        self._map_sing_voice_candidate(sing_voice_cfg)
                    )
                    uset["voice"] = current_voice
        if uset["sing"]:
            # 唱歌链路编排已模块化至 tts/sing.py
            final_text, prompt = await prepare_sing(
                self, text, uset, uid, get_user_settings, emotion_override, prompt
            )
        else:
            # Markdown 符号清洗（唱歌歌词豁免）：上游 LLM 常输出 **加粗**
            # 等符号，TTS 会原样读出；保留 (风格) 与 [音频标签]
            final_text = strip_markdown_symbols(text)

            if self._config.tts_example_inject:
                # 风格示例池普通 TTS 注入（§14.9 P2，默认关）：按 emotion →
                # 官方词映射匹配示例池，命中即并入 user 控制通道（零 LLM）
                emotion = (
                    str(emotion_override or uset.get("emotion") or "").strip().lower()
                )
                tag = EMOTION_TO_TAG.get(emotion)
                if tag:
                    examples = match_style_examples(tag, self._config.style_examples)
                    if examples:
                        prompt = merge_prompt_parts(
                            prompt, "参考示例：" + "；".join(examples)
                        )
                        logger.info(
                            "MiMO TTS（简化版）: tts style examples matched: %s (emotion=%s)",
                            examples,
                            emotion,
                        )

        voice_id = self.resolve_voice(uset.get("voice"))
        if not final_text.strip():
            raise ValueError("没有可朗读的文本")
        # WebUI/命令可用 settings_override.tts_stream_synthesis 覆盖全局。
        stream_flag = uset.get("tts_stream_synthesis")
        if stream_flag is None:
            stream_flag = self._config.tts_stream_synthesis
        raw = await provider.synthesize(
            text=final_text,
            voice=voice_id or None,
            control_prompt=prompt if prompt else None,
            audio_format=fmt,
            temperature=self._config.temperature,
            top_p=self._config.top_p,
            use_stream=bool(stream_flag and not uset.get("sing")),
            stream_timeout=self._config.stream_tts_timeout,
        )
        if not raw:
            raise RuntimeError(provider.last_error or "MiMO TTS 合成失败，请查看日志。")

        actual_fmt = str(provider.last_output_format or fmt or "mp3").lower()
        if requested_fmt == "wav" and actual_fmt != "wav":
            logger.warning(
                "MiMO TTS（简化版）: 请求 wav 格式但接口返回了 %s，建议通过 /ttsformat 切换到 wav 或检查平台兼容性",
                actual_fmt,
            )
        elif requested_fmt != actual_fmt:
            logger.info(
                "MiMO TTS（简化版）: 请求 %s 格式，实际返回 %s",
                requested_fmt,
                actual_fmt,
            )

        tmp_dir = self._data_dir / "temp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        out = tmp_dir / f"mimo_{uuid4().hex}.{actual_fmt}"
        out.write_bytes(raw)
        return out
