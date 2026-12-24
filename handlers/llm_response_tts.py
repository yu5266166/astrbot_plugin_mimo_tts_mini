# -*- coding: utf-8 -*-
"""流式 LLM 完成后的自动 TTS：on_llm_response 入口（仅流式）。

v2.4.5 路由：
- **仅当** result 为 STREAMING_*（流式）时本钩子出声。
- **非流式**：立即 return，交回 main 的 on_decorating_result 全文路径。
- 流式：claim + 短窗去重；文字由平台直播（text_already_sent 语义）。
- 流式 postwork 后台化：claim 后立即返回，不阻塞流生成器收尾帧
  （QQ C2C 实测阻塞会拖迟 state=10 收尾 → 协议超时回滚 → 文字残缺）。
"""

from __future__ import annotations

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain
from astrbot.api.message_components import Record

from ..core.adaptive_tts import log_trigger
from ..core.stream_compat import (
    claim_voice_send,
    extract_text_from_llm_response,
    has_voice_sent,
    is_streaming_result,
    resolve_tts_active,
    voice_dedup,
)
from ..core.text_utils import looks_like_hidden_prompt_or_reasoning
from .auto_tts import _detect_emotion


async def _send_voice(
    plugin,
    event: AstrMessageEvent,
    uid: str,
    tts_text: str,
    uset: dict,
    polished: bool,
) -> bool:
    emo_override = _detect_emotion(uset, tts_text)
    audio_path = await plugin._do_tts(tts_text, uid, emotion_override=emo_override)
    if not audio_path:
        return False
    chain = MessageChain()
    chain.chain.append(Record.fromFileSystem(str(audio_path)))
    await event.send(chain)
    logger.info(
        "MiMO TTS（简化版）: voice sent via=event.send llm_stream=on "
        "uid=%s chars=%d path=%s polish=%s",
        uid,
        len(tts_text or ""),
        getattr(audio_path, "name", audio_path),
        polished,
    )
    return True


async def handle_llm_response_tts(plugin, event: AstrMessageEvent, resp) -> None:
    """AstrBot on_llm_response：仅流式路径自动 TTS；非流式交给 main decorate。"""
    if not getattr(plugin.config, "stream_llm_tts_compat", True):
        if is_streaming_result(event.get_result()):
            log_trigger(plugin, "流式兼容已关闭，跳过流式补音")
        return

    plain = extract_text_from_llm_response(resp)
    if not plain or plain.startswith("/"):
        return

    uid, uset = plugin._get_event_settings(event)
    result = event.get_result()

    # 非流式 / 尚未形成流式结果：保持 main 的 decorate 语义，本钩子不出声
    if result is None or not is_streaming_result(result):
        logger.info(
            "MiMO TTS（简化版）: skip llm_response TTS (non-stream; decorate owns voice) uid=%s",
            uid,
        )
        return

    if not resolve_tts_active(plugin, event, uid):
        return

    dedup = voice_dedup(plugin)
    if has_voice_sent(event):
        log_trigger(plugin, "跳过重复回复：本事件已安排或发送语音")
        return
    if dedup.seen(uid, plain):
        log_trigger(plugin, "跳过流式补音：短时间内重复回复")
        return

    chain = list(getattr(result, "chain", None) or [])
    if any(isinstance(c, Record) for c in chain):
        dedup.mark(uid, plain)
        logger.info(
            "MiMO TTS（简化版）: skip llm_response TTS (chain already has Record) uid=%s",
            uid,
        )
        return

    if plugin._should_skip(plain):
        return
    if looks_like_hidden_prompt_or_reasoning(plain):
        logger.warning("MiMO TTS（简化版）: skip llm_response TTS (hidden prompt/reasoning)")
        return

    polish_enabled = plugin._voice_polish_enabled(uid)
    if plugin.config.display_polished_text and polish_enabled:
        logger.warning(
            "MiMO TTS（简化版）: display_polished_text degraded under streaming; "
            "chat text stays stream original"
        )

    if not claim_voice_send(event):
        logger.info("MiMO TTS（简化版）: skip llm_response TTS (claim failed) uid=%s", uid)
        return

    async def _stream_postwork() -> None:
        """流式补音后台任务：润色 + 合成 + 发送（单 task 内串行保序）。

        必须后台执行：本钩子运行期间 respond 仍在消费流生成器，内联慢操作
        会推迟平台收尾帧——QQ C2C 实测被拖 26s，触发协议超时回滚导致
        文字残缺（语音走普通消息不受影响）。串行约束保留在本 task 内部。
        """
        try:
            tts_text = plain
            if polish_enabled:
                logger.info(
                    "MiMO TTS（简化版）: voice polish in llm_response, calling LLM..."
                )
                plugin.plog.info("Polish", f"LLM 润色触发 uid={uid} (stream)")
                tts_text = await plugin._polish_text_with_llm(plain, uid)

            if not await _send_voice(
                plugin, event, uid, tts_text, uset, polished=polish_enabled
            ):
                return
            dedup.mark(uid, plain)
            if tts_text != plain:
                dedup.mark(uid, tts_text)
        except Exception as e:
            logger.warning("[MiMO TTS] 流式合成或发送失败：%s", type(e).__name__)
            plugin.plog.error("TTS", f"流式合成或发送失败: {type(e).__name__}")

    plugin.start_background(_stream_postwork())
    logger.info(
        "MiMO TTS（简化版）: stream postwork backgrounded uid=%s polish=%s "
        "mode=full_text",
        uid,
        polish_enabled,
    )
