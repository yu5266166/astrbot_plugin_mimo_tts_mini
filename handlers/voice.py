# -*- coding: utf-8 -*-

from __future__ import annotations

from astrbot.api.event import AstrMessageEvent, MessageEventResult

from ..core.constants import (
    MIMO_VOICE_LIST,
)


async def handle_voice(plugin, event: AstrMessageEvent):
    """/voice [音色名]"""
    arg = plugin._parse_cmd(event, "/voice")
    uid, _ = plugin._get_event_settings(event)

    if not arg:
        uset = plugin._get_user_settings(uid)
        lines = [f"当前音色: {uset['voice']}", "", "内置音色:"]
        for v in MIMO_VOICE_LIST:
            lines.append(f"  {v['id']:10s} {v['name']}  ({v['gender']}声 {v['style']})")
        lines.append("")
        lines.append("用法: /voice <音色ID>")
        yield MessageEventResult().message("\n".join(lines))
        return

    if not any(v["id"] == arg for v in MIMO_VOICE_LIST):
        yield MessageEventResult().message("未知音色，请用 /voices 查看可用音色。")
        return
    resolved = plugin._resolve_voice(arg)
    plugin._get_user_settings(uid)["voice"] = resolved
    plugin._persist_current_state()
    yield MessageEventResult().message(f"[✓] 音色已切换为: {resolved}")


async def handle_voices(plugin, event: AstrMessageEvent):
    """List all built-in voices."""
    lines = ["MiMO 内置音色:", ""]
    for v in MIMO_VOICE_LIST:
        lines.append(f"  {v['id']:10s} {v['name']}  ({v['gender']}声 · {v['style']})")
    lines.append(f"\n共 {len(MIMO_VOICE_LIST)} 种  |  用法: /voice <音色ID>")
    yield MessageEventResult().message("\n".join(lines))
