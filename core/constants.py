# -*- coding: utf-8 -*-
"""astrbot_plugin_mimo_tts_mini - Constants."""

# Audio constants
AUDIO_CLEANUP_TTL_SECONDS: int = 2 * 3600

# Supported emotions (20种)
SUPPORTED_EMOTIONS: tuple[str, ...] = (
    "happy",
    "sad",
    "angry",
    "neutral",
    "whisper",
    "surprised",
    "excited",
    "gentle",
    "serious",
    "romantic",
    "fearful",
    "disgusted",
    "sarcastic",
    "nostalgic",
    "playful",
    "calm",
    "anxious",
    "proud",
    "tender",
    "lazy",
)

# Supported audio formats
SUPPORTED_AUDIO_FORMATS: tuple[str, ...] = ("mp3", "wav", "ogg", "pcm")

# System message skip patterns (regex)
SKIP_PATTERNS: list[str] = [
    r"^\[系统\]",
    r"^\[命令\]",
    r"^\[System\]",
    r"^\[Command\]",
]

# MiMO built-in voice list
MIMO_VOICE_LIST: list[dict[str, str]] = [
    {
        "id": "mimo_default",
        "name": "MiMo-默认",
        "gender": "因集群而异",
        "style": "中国集群默认冰糖，其他集群默认 Mia",
    },
    {"id": "冰糖", "name": "冰糖", "gender": "女", "style": "中文"},
    {"id": "茉莉", "name": "茉莉", "gender": "女", "style": "中文"},
    {"id": "苏打", "name": "苏打", "gender": "男", "style": "中文"},
    {"id": "白桦", "name": "白桦", "gender": "男", "style": "中文"},
    {"id": "Mia", "name": "Mia", "gender": "女", "style": "英文"},
    {"id": "Chloe", "name": "Chloe", "gender": "女", "style": "英文"},
    {"id": "Milo", "name": "Milo", "gender": "男", "style": "英文"},
    {"id": "Dean", "name": "Dean", "gender": "男", "style": "英文"},
]

VOICE_IDS = frozenset(voice["id"] for voice in MIMO_VOICE_LIST)
PLUGIN_ID = "astrbot_plugin_mimo_tts_mini"
