"""AstrBot 插件页接口。所有请求均通过宿主的插件桥接层。"""

import base64
import json
from functools import partial
from urllib.parse import urlsplit

from astrbot.api.web import error_response, json_response, request

from .core.config import FIELDS, SCHEMA, SING_STYLES_MAX, normalize_sing_styles
from .core.constants import MIMO_VOICE_LIST, PLUGIN_ID, SUPPORTED_EMOTIONS
from .emotion.emotion_detector import detect_emotion


class InvalidInput(ValueError):
    pass


def validate_field(key, value):
    if key not in FIELDS:
        raise InvalidInput("未知配置项")
    spec = FIELDS[key][1]
    kind = spec["type"]
    types = {"int": (int,), "float": (int, float), "bool": (bool,), "list": (list,)}
    valid = type(value) in types.get(kind, (str,))
    if valid and "slider" in spec:
        bounds = spec["slider"]
        valid = bounds["min"] <= value <= bounds["max"]
    if valid and "options" in spec:
        valid = all(
            v in spec["options"] for v in (value if kind == "list" else [value])
        )
    if not valid:
        raise InvalidInput(f"{spec['description']}：取值无效")


def validate_update(config, changes):
    for k, v in changes.items():
        validate_field(k, v)
    if "api_key" in changes:
        changes["api_key"] = changes["api_key"].strip()
        if not changes["api_key"]:
            changes.pop("api_key")
    if "api_base_url" in changes:
        url = changes["api_base_url"].strip().rstrip("/")
        try:
            parsed = urlsplit(url)
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or parsed.username is not None
                or parsed.query
                or parsed.fragment
                or any(c.isspace() for c in url)
                or parsed.port == 0
            ):
                raise ValueError
        except ValueError:
            raise InvalidInput(
                "接口地址无效，请填写完整的 HTTP 或 HTTPS 地址"
            ) from None
        if (
            config.api_key
            and url != config.api_base_url.rstrip("/")
            and not changes.get("api_key")
        ):
            raise InvalidInput("更换接口地址时请重新输入对应的 API Key")
        changes["api_base_url"] = url
    if changes.get("min_text_length", config.min_text_length) >= changes.get(
        "max_text_length", config.max_text_length
    ):
        raise InvalidInput("最大文本长度必须大于最小文本长度")
    if "sing_styles" in changes:
        try:
            styles = json.loads(changes["sing_styles"] or "[]")
        except ValueError:
            raise InvalidInput("唱歌风格库需要有效的 JSON 数组") from None
        if (
            not isinstance(styles, list)
            or len(styles) > SING_STYLES_MAX
            or len(normalize_sing_styles(styles)) != len(styles)
        ):
            raise InvalidInput("请填写最多 20 组包含名称的风格")
        for style in styles:
            for key in ("speed", "pitch", "voice"):
                if style.get(key) not in ("", None):
                    validate_field("default_" + key, style[key])


def validate_settings(values):
    for key, value in values.items():
        if key in ("speed", "pitch", "voice"):
            validate_field("default_" + key, value)
        elif key in (
            "breath",
            "stress",
            "pause",
            "laughter",
            "tts_enabled",
            "sing",
            "polish",
        ) and isinstance(value, bool):
            continue
        elif key in ("text_enabled", "text_async", "enable_voice_polish") and (
            value is None or isinstance(value, bool)
        ):
            continue
        elif key == "emotion" and value in ("", "auto", "off", *SUPPORTED_EMOTIONS):
            continue
        elif (
            key in ("volume", "dialect", "sing_style")
            and isinstance(value, str)
            and len(value) <= 20
        ):
            continue
        else:
            raise InvalidInput("语音参数无效")


async def synthesize(plugin, body):
    text = body.pop("text", None)
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 5000:
        raise InvalidInput("请输入 1 至 5000 字的文本")
    if not plugin.config.api_key:
        raise InvalidInput("请在插件设置中填写 API Key")
    validate_settings(body)
    settings = {**plugin.user_state.defaults(), **body}
    text = text.strip()
    if settings["sing"]:
        if "voice" in body:
            settings["sing_voice_override"] = body["voice"]
    elif settings.get("polish", plugin.config.enable_voice_polish):
        text = await plugin._polish_text_with_llm(text, "webui")
    emotion = settings["emotion"]
    if emotion in ("", "auto"):
        emotion = "" if settings["sing"] else detect_emotion(text) or ""
    settings["emotion"] = "" if emotion == "off" else emotion
    path = await plugin._do_tts(text, "webui", settings_override=settings)
    if not path:
        raise RuntimeError("无音频结果")
    return {
        "audio": base64.b64encode(path.read_bytes()).decode("ascii"),
        "format": path.suffix[1:],
    }


def session_action(state, path, body):
    uid = body.get("uid")
    if not isinstance(uid, str) or uid not in state.user_settings:
        raise InvalidInput("会话不存在，请刷新列表")
    if path == "sessions/delete":
        state.restore(uid)
    else:
        if path == "sessions/reset":
            state.user_settings[uid] = state.defaults()
            state.user_format.pop(uid, None)
            state.nl_sing_last.pop(uid, None)
        else:
            values = body.get("settings")
            if not isinstance(values, dict) or {"sing", "polish"} & values.keys():
                raise InvalidInput("请提供有效的会话参数")
            validate_settings(values)
            if "format" in body:
                if body["format"]:
                    validate_field("audio_format", body["format"])
                    state.user_format[uid] = body["format"]
                else:
                    state.user_format.pop(uid, None)
            state.get_settings(uid).update(values)
        state.persist()
    return {"ok": True}


async def dispatch(plugin, path, method):
    config, state = plugin.config, plugin.user_state
    if method == "POST":
        body = await request.json()
        if not isinstance(body, dict):
            raise InvalidInput("请求必须是 JSON 对象")
        if path == "config/update":
            validate_update(config, body)
            if not config.bulk_update(body):
                raise InvalidInput("配置写入失败，请检查文件权限")
            if body.keys() & {
                "api_key",
                "api_base_url",
                "model",
                "default_voice",
                "audio_format",
                "timeout",
                "max_retries",
            }:
                await plugin.synth.close_provider()
            return {"ok": True}
        if path == "tts":
            return await synthesize(plugin, body)
        return session_action(state, path, body)
    if path == "config":
        config.refresh()
        return {
            "schema": SCHEMA,
            "has_api_key": bool(config.api_key),
            "config": {k: config.get(k) for k in FIELDS if k != "api_key"},
            "styles": [s["name"] for s in config.sing_styles],
            "version": plugin.version,
        }
    if path == "sessions":
        return {
            "sessions": [
                {
                    "uid": uid,
                    "umo": state.user_umo.get(uid, ""),
                    "format": state.user_format.get(uid, ""),
                    "settings": {
                        k: v
                        for k, v in values.items()
                        if k not in ("sing", "style_hint")
                    },
                }
                for uid, values in state.user_settings.items()
            ]
        }
    if path == "logs":
        limit = max(1, min(500, request.query.get("limit", 200, type=int)))
        return {
            "enabled": plugin.plog.enabled,
            "logs": plugin.plog.read_logs(limit, request.query.get("level")),
        }
    if path == "logs/stats":
        return plugin.plog.get_stats()
    if path == "health":
        return {"ok": True, "version": plugin.version}
    constants = {
        "voices": MIMO_VOICE_LIST,
        "emotions": list(SUPPORTED_EMOTIONS),
        "formats": FIELDS["audio_format"][1]["options"],
    }
    return constants if path == "constants" else {path: constants[path]}


async def endpoint(plugin, path, method):
    try:
        return json_response(await dispatch(plugin, path, method))
    except InvalidInput as exc:
        return error_response(str(exc))
    except Exception as exc:
        plugin.plog.error("Web", f"{path}: {type(exc).__name__}")
        return error_response("操作失败，请检查接口配置与运行日志", status_code=500)


def register_web_apis(context, plugin):
    routes = {
        "GET": (
            "config",
            "constants",
            "voices",
            "emotions",
            "health",
            "logs",
            "logs/stats",
            "sessions",
        ),
        "POST": (
            "config/update",
            "tts",
            "sessions/update",
            "sessions/reset",
            "sessions/delete",
        ),
    }
    for method, paths in routes.items():
        for path in paths:
            context.register_web_api(
                f"/{PLUGIN_ID}/{path}",
                partial(endpoint, plugin, path, method),
                [method],
                f"MiMO TTS（简化版） {path}",
            )
