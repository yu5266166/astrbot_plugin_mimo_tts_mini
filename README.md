<div align="center">

# MiMO TTS（简化版）

**为 AstrBot 提供轻量、易用的 MiMO 语音合成、自动朗读与唱歌能力。**

作者：[**unsuited_**](https://github.com/SteveBaka) · [**黎漫漫**](https://github.com/yu5266166)

[![Version](https://img.shields.io/badge/version-v1.0.4-e96856?style=flat-square)](CHANGELOG.md) [![AstrBot](https://img.shields.io/badge/AstrBot-%3E%3D4.26.0-52646f?style=flat-square)](https://github.com/AstrBotDevs/AstrBot) [![QQ Group](https://img.shields.io/badge/QQ%E4%BA%A4%E6%B5%81%E7%BE%A4-1098066657-1b9b82?style=flat-square)](#交流与反馈)

[快速开始](#快速开始) · [音色与情感](#音色与情感) · [指令速查](#指令速查) · [设置与会话](#设置与会话) · [支持平台](#支持平台) · [更新日志](CHANGELOG.md)

</div>

## 快速开始

需要 **AstrBot 4.26.0 或更高版本**及有权使用 `mimo-v2.5-tts` 的 [MiMo 开放平台](https://mimo.mi.com/platform) API Key。工作台使用插件自带的 Vue 资源，但合成需要联网，可能产生接口费用。

1. 若正在使用[原版 MiMO TTS](https://github.com/SteveBaka/astrbot_plugin_mimo_tts)，请先停用，避免重复响应。简化版使用独立的配置和数据目录，不自动迁移原版数据。
2. 在 AstrBot 插件管理中上传本地 ZIP，或将文件解压到 `data/plugins/astrbot_plugin_mimo_tts_mini/`，确认 `main.py` 和 `metadata.yaml` 直接位于该目录下，再加载插件。
3. 打开插件配置，或进入「语音工作台 → 插件设置 → 接口接入」，填写密钥并保存。默认接口地址为 `https://api.xiaomimimo.com/v1`。工作台不回显密钥，留空保留已有密钥；更换已配置的接口地址时需重新输入对应密钥。
4. 在工作台选择音色，输入一句话试听，或在聊天中发送 `/mimo_say 你好，今天过得怎么样？`。只想手动使用时，请关闭「自动朗读回复」。

> 工作台可试听、下载音频，也可管理会话和查看插件日志。试听使用页面上的参数，不会改写聊天会话。若试听成功而聊天收不到语音，请检查适配器及音频格式。

## 音色与情感

[MiMo V2.5 语音合成文档](https://mimo.mi.com/platform/docs/zh-CN/usage-guide/speech-synthesis-v2.5)中的 **9 个选项**由一个集群默认项和 8 个命名音色组成，并非 9 个独立音色。

| 选择 | 音色 ID | 说明 |
| --- | --- | --- |
| 跟随集群 | `mimo_default` | 中国集群默认冰糖，其他集群默认 Mia |
| 中文 | `冰糖`、`茉莉`、`苏打`、`白桦` | 前两项女声，后两项男声 |
| 英文 | `Mia`、`Chloe`、`Milo`、`Dean` | 前两项女声，后两项男声 |

设置页以中文显示 20 种情感，指令仍使用英文标识。自动朗读和工作台普通试听可按文本识别情感；手动朗读要显式识别时可加 `-emotion auto`。选「关闭」跳过情感识别与指定，不会关闭语速、音高、风格提示等其他控制。情感和语音参数通过提示引导模型，实际听感可能有差异。

| 情感 | 标识 | 情感 | 标识 |
| --- | --- | --- | --- |
| 开心 | `happy` | 害怕 | `fearful` |
| 悲伤 | `sad` | 厌恶 | `disgusted` |
| 生气 | `angry` | 讽刺 | `sarcastic` |
| 中性 | `neutral` | 怀旧 | `nostalgic` |
| 耳语 | `whisper` | 俏皮 | `playful` |
| 惊讶 | `surprised` | 平静 | `calm` |
| 兴奋 | `excited` | 焦虑 | `anxious` |
| 温柔 | `gentle` | 自豪 | `proud` |
| 严肃 | `serious` | 柔情 | `tender` |
| 浪漫 | `romantic` | 慵懒 | `lazy` |

## 指令速查

下例使用 `/` 作为指令前缀，请按 AstrBot 实际配置调整。以下三条指令默认不要求管理员权限：

| 指令 | 用途 |
| --- | --- |
| `/mimo_say <文本>` | 即时朗读。可临时指定 `-voice`、`-emotion`、`-speed`、`-pitch`、`-breath`、`-stress`、`-dialect`、`-volume` |
| `/sing <歌词>` | 单次演唱。可在歌词前写 `-冰糖` 等音色、`-s 组名`、`-p "风格描述"` 或 `(风格)` |
| `/ttsinfo` | 查看版本和功能摘要 |

```text
/mimo_say 晚上好，记得早点休息。 -voice 茉莉 -emotion gentle -speed 0.9
/sing -s 小雪 -p "轻快地唱" <你的歌词>
```

**管理员指令**（会话设置只针对当前对话）：

| 指令 | 用途 |
| --- | --- |
| `/voices`、`/voice [音色ID]` | 列出、查看或切换音色，`/voice mimo_default` 改为跟随集群 |
| `/emotions`、`/emotion <英文标识或 auto 或 off>` | 列出或指定情感；`auto` 自动识别，`off` 关闭 |
| `/speed <0.5~2.0>`、`/pitch <-12~12>` | 调整语速和音高，音高取整数 |
| `/breath`、`/stress`、`/laughter`、`/pause` | 分别控制呼吸、重音、笑声、停顿；参数为 `on` 或 `off` |
| `/dialect <方言名>`、`/volume <轻声或正常或大声>` | 指定方言或音量，传 `off` 清除对应提示 |
| `/tts_on`、`/tts_off`、`/text <on或off>` | 开关本会话的自动朗读，或设置是否保留文字 |
| `/ttsformat <格式>` | 设置 `wav`、`mp3` 或 `ogg`。指令还接受 `pcm`，设置页不提供此选项；收到裸 PCM 时会封装为 WAV，不保证输出裸 PCM |
| `/singstyle show`、`/singstyle list` | 查看当前风格或列出风格库 |
| `/singstyle set <组名>`、`/singstyle reset` | 选择或重置本会话唱歌风格 |
| `/ttsraw <文本>` | 直接合成，仍沿用会话参数。仅本次不指定情感可用 `/mimo_say 文本 -emotion off` |
| `/ttsconfig`、`/tts_restore`、`/tts_help` | 查看配置、恢复当前会话的默认设置、查看帮助 |

## 设置与会话

| 分组 | 使用建议 |
| --- | --- |
| 01 · 接口接入 | 填写密钥；仅在确认服务地址可信时修改 Base URL |
| 02 · 默认音色 | 设置新会话的起始音色。已保存的会话可单独编辑，或用 `/tts_restore` 重置全部会话设置 |
| 03 · 情感与语音参数 | 默认自动识别、语速 1.0、音高 0；风格示例、呼吸、重音、笑声、停顿默认关闭 |
| 04 · 自动朗读与输出 | 默认启用经典模式，触发概率 80%，保留文字，输出 `wav`。自动朗读默认范围为 5 至 500 字，超出范围保留文字，不分段合成 |
| 05 · 朗读润色 | 默认关闭。开启后调用语言模型添加语气标签。模型留空使用当前对话模型，提示词保留 `{text}` |
| 06 · 唱歌与风格 | 风格库为 JSON 数组，最多 20 组。演唱润色和自然语言唱歌默认关闭。演唱模板保留 `{style}` 和 `{text}` |
| 07 · 高级设置与日志 | 请求默认超时 60 秒，失败重试 2 次。工作台日志默认关闭，开启后按 7 天滚动清理 |

### 如何语音回语音、文字回文字？

在「04 · 自动朗读与输出」开启「自动朗读回复」和「智能模式」，在触发条件中勾选「语音输入」。保持 AstrBot 的语音转文字（STT）开启。若只想收到语音，请关闭「保留回复文字」，并使用非流式对话。

插件在 STT 转写前为当前事件记录语音标记，不保存输入音频或转写文本。标记缺失时检查当前消息链，再尝试识别 OneBot（含 NapCat）或 QQ 官方适配器的原始消息。语音与文字混发按语音处理；仅引用或转发语音不算。普通文字中出现“语音”二字也不会触发自动朗读。

### 为什么没有自动朗读？

- 先检查全局 `auto_tts` 和会话 `/tts_on`，再检查回复长度、触发概率及消息中是否已有语音。`min_text_length` 和 `max_text_length` 不限制手动指令；工作台单次输入上限为 5000 字。
- **智能模式**忽略概率。回复过短、过长或合成失败时保留文字。可在 AstrBot 日志中查找 `[MiMO TTS]`，或开启插件日志后在工作台查看 `AutoTTS` 的识别来源和跳过原因。
- **自然语言朗读**是独立入口，不要求开启智能模式。勾选后，唤醒消息匹配朗读句式时会直接合成指定内容。自然语言唱歌另有开关，默认冷却 30 秒，工具兜底需对话模型支持工具调用。

### 文字、流式和润色如何配合？

非流式回复默认等合成完成后一起发送。保留文字并开启「先发文字，后补语音」可先看到回复；若还要显示润色后的文字，则需先等润色完成。流式回复兼容用于给已输出的文字补发语音，不能撤回已送出的文字。另一个「流式请求 MiMO」开关仅影响普通朗读的音频请求，默认关闭，失败时尝试非流式请求。

朗读和演唱润色可能增加调用、费用及等待时间。演唱润色生成指导描述，不直接改写歌词；模型留空时依次尝试朗读润色模型和当前对话模型。风格组可覆盖本次语速和音高，显式指定的音色优先于组内音色。「仅收集标签」不会把风格标签写入歌词；关闭标签收集也不会关闭风格描述或演唱润色。

## 支持平台

插件元数据声明 **媒体（`media`）** 分类和下列 10 个平台标识。能否投递语音、支持哪些格式取决于适配器与平台限制，未逐个平台实机验证。

| 平台 | 适配器标识 |
| --- | --- |
| QQ / OneBot、QQ 官方机器人及 Webhook | `aiocqhttp`、`qq_official`、`qq_official_webhook` |
| Telegram | `telegram` |
| 企业微信、企业微信智能机器人 | `wecom`、`wecom_ai_bot` |
| 微信 | `weixin_oc` |
| 飞书、钉钉、KOOK | `lark`、`dingtalk`、`kook` |

## 交流与反馈

QQ 交流群：**1098066657** · [反馈问题](https://github.com/yu5266166/astrbot_plugin_mimo_tts_mini/issues) · [更新日志](CHANGELOG.md)

本插件基于 unsuited_ 的 [MiMO TTS v2.4.7](https://github.com/SteveBaka/astrbot_plugin_mimo_tts) 简化，保留朗读、情感控制、自动回复、润色与唱歌，重新设计了工作台。简化版不提供分段、导演模式、声音克隆或声音设计。感谢原作者，项目沿用 [MIT 协议](LICENSE)。
