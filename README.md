<div align="center">

# MiMO TTS（简化版）

**为 AstrBot 提供轻量、易用的 MiMO 语音合成、自动朗读与唱歌能力。**

作者：[**unsuited_**](https://github.com/SteveBaka) · [**黎漫漫**](https://github.com/yu5266166)

[![Version](https://img.shields.io/badge/version-v1.0.1-e96856?style=flat-square)](CHANGELOG.md) [![AstrBot](https://img.shields.io/badge/AstrBot-%3E%3D4.26.0-52646f?style=flat-square)](https://github.com/AstrBotDevs/AstrBot) [![QQ Group](https://img.shields.io/badge/QQ%E4%BA%A4%E6%B5%81%E7%BE%A4-1098066657-1b9b82?style=flat-square)](#交流与反馈)

[功能亮点](#功能亮点) · [安装与配置](#安装与配置) · [常用指令](#常用指令) · [Web 管理界面](#web-管理界面) · [更新日志](CHANGELOG.md) · [交流与反馈](#交流与反馈)

</div>

> 本插件基于原作者 unsuited_ 开发的 **MiMO TTS** 插件进行简化处理。为了方便日常使用，精简了部分功能与配置，并对管理界面进行了重新设计。感谢原作者的开发与贡献。
>
> 原版仓库：[unsuited_ 的 MiMO TTS](https://github.com/SteveBaka/astrbot_plugin_mimo_tts)

## 插件简介

MiMO TTS（简化版）是一个 AstrBot 语音合成插件，保留日常朗读所需的核心能力：内置音色、情感控制、自动语音回复、LLM 语音润色、流式回复兼容以及唱歌模式。插件 ID 为 `astrbot_plugin_mimo_tts_mini`，版本为 `v1.0.1`。

## 功能亮点

1. MiMO 普通语音合成，提供 9 个内置音色。
2. 支持 20 种情感、自动情感识别、语速、音高、方言、音量、呼吸、重音、笑声和停顿控制。
3. 支持自动朗读、文字同步或异步发送、流式回复兼容及失败回退。
4. 支持普通语音润色和唱歌歌词润色，可配置风格库与自然语言触发。
5. 提供本地 Vue 语音工作台，包含合成、设置、会话、日志和关于五个页面。

## 安装与配置

1. 将 `astrbot_plugin_mimo_tts_mini` 目录放入 AstrBot 的 `data/plugins` 目录，或通过插件管理器安装。
2. 在 AstrBot 插件配置中填写 MiMO API Key、接口地址和模型。
3. 也可以打开插件的 Web 管理界面，在「插件设置」页面完成配置。
4. 简化版使用独立的配置和数据目录，不会修改或迁移原版 MiMO TTS 的数据。
5. 简化版与原版默认使用相近的指令和自动回复入口。使用前请先停用原版，避免指令或自动朗读重复触发。

## 常用指令

`/mimo_say`、`/sing`、`/ttsinfo` 默认可直接使用。其余下列指令需要 AstrBot 管理员权限。

| 指令 | 说明 |
| --- | --- |
| `/mimo_say <文本>` | 立即合成一条语音 |
| `/sing <歌词>` | 以唱歌模式合成歌词 |
| `/ttsinfo` | 查看插件信息 |
| `/ttsraw <文本>` | 无情感提示的基础合成 |
| `/singstyle list`、`/singstyle set <组名>` | 查看或切换唱歌风格组 |
| `/voice [音色ID]` | 查看或切换当前会话音色 |
| `/voices` | 查看内置音色 |
| `/emotion <情感名\|auto\|off>` | 设置情感或自动识别 |
| `/speed <0.5~2.0>` | 设置语速 |
| `/pitch <-12~+12>` | 设置音高 |
| `/tts_on`、`/tts_off` | 开启或关闭当前会话自动朗读 |
| `/text <on\|off>` | 设置是否同步发送文字 |
| `/ttsformat <mp3\|wav\|ogg>` | 设置输出音频格式 |
| `/ttsconfig` | 查看当前会话配置 |
| `/tts_restore` | 恢复当前会话的插件默认设置 |
| `/tts_help` | 查看帮助 |

## Web 管理界面

插件页默认进入「语音合成」，支持文本编辑、音色选择、普通朗读和唱歌切换、情感与语音参数调整、试听和下载。其他页面用于管理插件配置、会话覆盖、运行日志和项目信息。页面使用本地 Vue 资源，不额外引入大型前端框架，并适配桌面、平板和手机屏幕。

## 使用说明与注意事项

- `min_text_length` 和 `max_text_length` 只控制自动朗读；超过上限时保留文字并跳过自动合成。
- API Key 不会回显到 Web 页面。设置页留空保存时，不会覆盖已有密钥。
- 每条回复最多自动合成一条语音。已有会话可用 `/tts_restore` 恢复为当前默认参数。
- 真实语音合成依赖有效的 MiMO API 授权环境；本地开发验证使用模拟服务，不消耗 API 额度。

## 常见问题

### 为什么工作台提示 API Key 未配置？

请在 AstrBot 插件配置或工作台「插件设置」中填写 API Key。更换接口地址时需要同时确认对应的密钥。

### 为什么自动朗读没有发送语音？

检查全局 `auto_tts`、当前会话的 `/tts_on` 状态、触发概率和文本长度限制。流式回复会由兼容钩子统一处理，避免重复合成。

### 简化版可以和原版同时启用吗？

不建议。两个插件可能同时注册指令和自动朗读钩子，请先停用原版 MiMO TTS。

## 交流与反馈

QQ 交流群：**1098066657**

- 简化版仓库：[astrbot_plugin_mimo_tts_mini](https://github.com/yu5266166/astrbot_plugin_mimo_tts_mini)
- 原版仓库：[MiMO TTS](https://github.com/SteveBaka/astrbot_plugin_mimo_tts)

## 更新日志

**v1.0.1** 是简化版的起始版本，基于原版 v2.4.7 精简配置并重做语音工作台。详见 [CHANGELOG.md](CHANGELOG.md)。

## 开源协议

本项目保留 MIT 协议及原作者版权声明，详见 [LICENSE](LICENSE)。
