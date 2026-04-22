# Aivo — 智能语音交互数字虚拟助手

> 数字机器人课程作业  
> 基于 Python 构建的全链路语音对话系统，集成语音识别、大语言模型、语音合成与 Live2D 情感表达。

---

## 项目简介

Aivo 是一个运行在本地的智能虚拟助手桌面应用。用户可以通过麦克风直接与虚拟角色对话，系统自动完成语音识别 → AI 对话 → 语音合成的完整闭环，并根据 AI 回复的情绪驱动 Live2D 角色切换对应的面部表情，实现有温度的数字人交互体验。

---

## 功能特性

| 模块 | 功能描述 |
|------|----------|
| 语音识别（STT） | 使用 OpenAI Whisper 模型进行本地离线中文语音识别，含幻觉过滤与上下文连贯优化 |
| 语音活动检测（VAD） | 基于 WebRTC VAD + RMS 能量双重门限，精准截取有效语音片段，避免背景噪声误触发 |
| 实时降噪 | 启动时采集环境噪声建立噪声谱，运行时通过频谱减法 + 带通滤波持续降噪 |
| AI 对话（LLM） | 兼容 OpenAI 接口的流式对话，支持通义千问、DeepSeek、智谱 GLM、Kimi 等主流国产模型 |
| 情感标签解析 | LLM 回复携带结构化情感标签 `[EMOTION:xxx]`，流式解析后驱动 Live2D 表情，并以关键词启发式分析兜底 |
| 语音合成（TTS） | 使用 Microsoft Edge TTS（晓晓女声）进行在线合成，播放时实时回调音量用于口型同步 |
| Live2D 情感联动 | Shizuku 角色支持四种表情（中性 / 高兴害羞 / 难过 / 担心烦恼），随 AI 情绪自动切换 |
| 波形可视化 | 实时显示麦克风音频波形，说话时高亮绿色，静音时灰色 |
| 聊天历史管理 | 每次会话自动持久化为 JSON 文件，支持查看、加载、删除历史记录 |
| 打断机制 | 用户说话时可随时中断当前 TTS 播放，新输入优先入队处理，响应更自然 |

---

## 系统架构

```
用户语音输入
    │
    ▼
AudioManager（麦克风采集，PyAudio）
    │
    ▼
AudioDenoiser（噪声学习 + 频谱减法降噪）
    │
    ▼
VADDetector（WebRTC VAD + RMS 能量双重检测）
    │  检测到完整语句
    ▼
STTEngine / Whisper（本地离线语音转文字）
    │
    ▼
AIClient / LLM（流式对话生成）
    │  解析 [EMOTION:xxx] 标签
    ├──────────────────────► EmotionAnalyzer → Live2DWidget（表情切换）
    │
    ▼
TTSEngine / Edge-TTS（在线语音合成 + 播放）
    │  播放时音量回调
    └──────────────────────► Live2DWidget（口型同步）
```

**GUI 层（PyQt6）**

```
MainWindow
├── Live2DWidget       左侧，Live2D 角色渲染（PyQt6-WebEngine + JS）
└── 右侧面板
    ├── 状态工具栏     监听中 / 识别中 / 思考中 / 说话中
    ├── WaveformWidget 实时音频波形可视化
    └── ChatWidget     聊天气泡（流式渲染）+ 文字输入框
```

---

## 目录结构

```
Aivo/
├── src/
│   ├── main.py              # 程序入口，线程调度与信号连接
│   ├── config.py            # 配置加载（YAML + .env 环境变量）
│   ├── ai_client.py         # LLM 流式对话 + 情感标签流式解析
│   ├── stt_engine.py        # Whisper 语音识别 + 幻觉过滤
│   ├── tts_engine.py        # Edge-TTS 语音合成 + 音量回调
│   ├── vad_detector.py      # WebRTC VAD + 能量门限双重检测
│   ├── audio_manager.py     # PyAudio 麦克风采集
│   ├── audio_denoiser.py    # 噪声学习 + 频谱减法降噪
│   ├── emotion_analyzer.py  # 情感标签解析 + 启发式关键词分析兜底
│   ├── history_manager.py   # 聊天记录 JSON 持久化
│   └── gui/
│       ├── main_window.py   # 主窗口布局 + 历史记录弹窗
│       ├── chat_widget.py   # 聊天气泡组件（流式渲染）
│       ├── live2d_widget.py # Live2D WebEngine 渲染器
│       └── waveform_widget.py # 实时音频波形绘制
├── web/
│   ├── index.html           # Live2D 前端页面
│   └── live2d.js            # Live2D Cubism SDK 封装
├── config.yaml              # 所有模块参数配置
├── .env.example             # API 密钥配置模板
├── requirements.txt         # Python 依赖列表
└── setup.py
```

---

## 环境要求

- Python 3.10
- Windows 10 / 11（PyAudio 麦克风采集在 Windows 下测试通过）
- 麦克风设备
- 网络连接（Edge-TTS 和 LLM API 需要联网）

---

## 安装与运行

### 1. 克隆项目

```bash
git clone <仓库地址>
cd Aivo
```

### 2. 创建并激活 conda 虚拟环境

```bash
conda create -n aivo python=3.10
conda activate aivo
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

> 若安装 `webrtcvad` 失败，可尝试：
> ```bash
> pip install webrtcvad-wheels
> ```
>
> 若安装 `pyaudio` 失败（Windows）：
> ```bash
> pip install pipwin
> pipwin install pyaudio
> ```

### 4. 配置 API 密钥

复制 `.env.example` 为 `.env`，填写你的 AI 模型 API 信息：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
AI_API_KEY=your_api_key_here
AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
AI_MODEL=qwen-plus
```

支持的模型服务（任选其一填入 `.env`）：

| 服务商 | BASE_URL | 推荐模型 |
|--------|----------|----------|
| 通义千问（阿里云） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 智谱 GLM | `https://open.bigmodel.cn/api/paas/v4` | `glm-4` |
| 月之暗面（Kimi） | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| 文心一言（百度） | `https://aip.baidubce.com/...` | `ernie-4.0-8k` |

### 5. 启动应用

```bash
cd src
python main.py
```

---

## 使用说明

1. 启动后窗口左侧显示 Live2D 虚拟角色，右侧为对话区域
2. 状态工具栏实时显示系统状态：
   - **监听中**（绿色）— 等待用户说话
   - **识别中**（蓝色）— 语音转文字中
   - **思考中**（黄色）— AI 生成回复中
   - **说话中**（紫色）— 语音播放中
3. 也可在底部输入框直接输入文字进行对话
4. 点击工具栏麦克风图标 🎤 可关闭 / 开启语音输入
5. AI 说话时直接开口可随时打断，系统优先处理新输入
6. 按 `Ctrl+H` 或点击 🕐 查看并加载历史对话
7. 按 `Ctrl+L` 或点击 ✕ 清空当前对话
8. 按 `Ctrl+Q` 退出应用

---

## 配置说明

所有参数均在 `config.yaml` 中调整，无需修改源代码。

```yaml
stt:
  model: "medium"      # Whisper 模型大小：tiny / base / small / medium / large
                       # medium 中文识别显著优于 base，推荐使用
  device: "cpu"        # 有 NVIDIA GPU 可改为 "cuda" 大幅加速

tts:
  voice: "zh-CN-XiaoxiaoNeural"   # 可替换为其他 Edge-TTS 声音（见下方列表）
  rate: "+0%"                      # 语速，如 "+20%" 加快
  volume: "+0%"                    # 音量

vad:
  aggressiveness: 1        # VAD 灵敏度 0-3，越大越严格
  silence_duration: 2.0    # 停顿多少秒后认为语句结束
  energy_threshold: 200.0  # RMS 能量低于此值直接视为静音

gui:
  window_width: 1200
  window_height: 800
```

**可用中文 TTS 声音：**

| voice 参数 | 描述 |
|------------|------|
| `zh-CN-XiaoxiaoNeural` | 晓晓（女声，温柔，默认） |
| `zh-CN-XiaoyiNeural` | 晓伊（女声，活泼） |
| `zh-CN-YunxiNeural` | 云希（男声，沉稳） |
| `zh-CN-YunjianNeural` | 云健（男声，年轻） |

---

## 情感系统说明

LLM 被要求在每条回复开头携带结构化情感标签，格式为：

```
[EMOTION:happy]哈哈，这个问题很有趣！让我来解释一下。
```

系统在流式接收时解析此标签，立即驱动 Live2D 角色切换表情。若 LLM 未输出标签，则自动通过关键词启发式分析兜底（例如检测到"哈哈"→ happy，"担心"→ worried）。

**Live2D Shizuku 角色表情映射：**

| 情感标签 | 表情 ID | 视觉效果 |
|----------|---------|----------|
| `happy` / `excited` / `shy` / `surprised` | f04 | 眼睛发光放大、脸红 |
| `worried` / `angry` / `thinking` | f03 | 眉头皱起 |
| `sad` | f02 | 眼半闭、嘴角向下、暗淡 |
| `neutral` | f01 | 默认状态 |

---

## 技术依赖

| 库 | 版本要求 | 用途 |
|----|----------|------|
| `openai-whisper` | ≥ 20231117 | 本地语音识别模型 |
| `edge-tts` | ≥ 6.1.9 | Microsoft 在线语音合成 |
| `openai` | ≥ 1.12.0 | LLM API 客户端（兼容格式） |
| `webrtcvad` | ≥ 2.0.10 | Google WebRTC 语音活动检测 |
| `pyaudio` | ≥ 0.2.14 | 麦克风音频采集 |
| `PyQt6` | ≥ 6.6.0 | 桌面 GUI 框架 |
| `PyQt6-WebEngine` | ≥ 6.6.0 | Live2D 渲染（内嵌 Chromium） |
| `pygame` | ≥ 2.5.2 | TTS 音频播放 |
| `numpy` | ≥ 1.24.0 | 音频数组处理 |
| `scipy` | ≥ 1.11.0 | 高阶带通滤波降噪（可选） |
| `python-dotenv` | ≥ 1.0.0 | .env 环境变量加载 |
| `PyYAML` | ≥ 6.0.1 | config.yaml 解析 |
| `loguru` | ≥ 0.7.2 | 结构化日志记录 |

---

## 日志

运行日志自动保存在 `logs/` 目录下，按天轮转，保留最近 7 天，文件名格式为 `aivo_<时间戳>.log`。

---

## 已知限制

- Whisper `medium` 模型首次加载约需 10–30 秒（取决于机器性能）
- Edge-TTS 需要网络连接，离线环境下语音合成不可用
- Live2D 表情仅支持 Shizuku 模型的 4 种预设表情（f01–f04）
- 口型同步当前使用正弦波模拟音量变化，非真实音频幅度分析

---

## 致谢

- [OpenAI Whisper](https://github.com/openai/whisper)
- [Edge-TTS](https://github.com/rany2/edge-tts)
- [Live2D Cubism SDK](https://www.live2d.com/)
- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)
- [webrtcvad](https://github.com/wiseman/py-webrtcvad)
