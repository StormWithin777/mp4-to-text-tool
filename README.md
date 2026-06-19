# MP4 视频转文字工具

> 一个基于 FunASR 的本地视频转文字小工具，可以从 MP4 等视频文件中提取音频，并生成带时间戳、标点和说话人区分的 TXT 逐字稿。

工具界面截图：

![image-20260619195510835](README.assets/image-20260619195510835.png)

## 项目简介

这个项目主要用于**视频转文字**。工具会先从视频文件中提取音频，再调用本地语音识别模型完成转写，最后在视频所在目录生成同名 `.txt` 文件。

它也可以间接处理音频内容，因为视频转写的第一步就是提取音轨；但当前图形界面的主要入口和文件选择逻辑是围绕视频文件设计的，尤其适合把面试录屏、会议录像、课程录制等内容整理成文本。

## 功能特点

- 图形化界面，双击批处理文件即可启动
- 支持选择 MP4、AVI、MOV、MKV 等视频文件
- 自动使用 FFmpeg 提取 16 kHz 单声道 WAV 音频
- 基于 FunASR Paraformer 中文语音识别模型本地转写
- 集成 VAD、中文标点恢复和说话人区分
- 输出带时间戳的 TXT 文本
- 长视频按 3 分钟分段处理，降低内存占用
- 模型启动后后台预加载，减少点击转写后的等待时间

## 文件说明

```text
.
+-- mp4_to_text.py      # 主程序：图形界面 + 视频转文字流程
+-- start_tool.bat      # Windows 启动脚本，双击即可运行主程序
+-- extract_pdf.py      # 独立的 PDF 文本提取辅助脚本，不参与视频转文字主流程
+-- requirements.txt    # Python 依赖列表
+-- LICENSE             # MIT 开源许可证
+-- README.md           # 项目说明文档
+-- README.assets/      # README 截图资源
```

## 环境要求

- Windows 系统
- Python 3.8 或更高版本
- FFmpeg
- Python 依赖：
  - funasr
  - torch
  - soundfile
  - numpy
  - tkinter，通常随 Python 自带

如果需要使用 `extract_pdf.py`，还需要安装：

- PyMuPDF

## 安装依赖

建议先创建虚拟环境：

```bash
python -m venv .venv
.venv\Scripts\activate
```

安装主要依赖：

```bash
pip install -r requirements.txt
```

安装 FFmpeg：

```bash
winget install ffmpeg
```

安装完成后，可以在命令行检查 FFmpeg 是否可用：

```bash
ffmpeg -version
```

## 使用方法

### 方式一：双击启动

在 Windows 中直接双击：

```text
start_tool.bat
```

然后在界面中选择视频文件，等待模型加载完成后点击开始转写。

### 方式二：命令行启动

```bash
python mp4_to_text.py
```

启动后按界面提示选择视频文件。

## 输出结果

假设输入文件为：

```text
interview.mp4
```

工具会在同一目录下生成：

```text
interview.txt
```

输出文本格式示例：

```text
[00:00:03] [说话人0] 大家好，我们今天开始面试。
[00:00:08] [说话人1] 好的，我先简单介绍一下自己。
```

## 工作原理

整体流程如下：

1. 用户通过 Tkinter 图形界面选择视频文件。
2. 程序检查本机是否可以调用 FFmpeg。
3. 使用 FFmpeg 从视频中提取音频，并转换为 16 kHz、单声道、PCM WAV 格式。
4. 加载 FunASR Paraformer 中文语音识别模型，同时启用：
   - `fsmn-vad`：语音活动检测，用于切分有效语音片段
   - `ct-punc-c`：中文标点恢复
   - `cam++`：说话人区分
5. 对较长音频按 3 分钟切分，逐段调用模型识别，避免一次性处理导致内存占用过高。
6. 合并各段识别结果，修正时间偏移，格式化为带时间戳和说话人编号的 TXT 文件。
7. 删除临时 WAV 文件，只保留最终转写结果。

## 注意事项

- 第一次运行时，FunASR 可能需要下载模型文件，请保持网络可用。
- 转写速度取决于视频时长、CPU/GPU 性能和模型加载情况。
- 当前默认按中文语音识别配置，其他语言效果可能不稳定。
- 生成的说话人编号是模型自动判断结果，复杂场景下可能存在误分。
- `extract_pdf.py` 是一个独立的小脚本，用来从指定 PDF 中提取文本，和视频转文字主功能没有直接关系。

## 常见问题

### 模型下载失败或 `paraformer-zh is not registered`

如果启动时看到类似下面的报错：

```text
Download ... failed
Unable to connect to proxy
SSLEOFError
paraformer-zh is not registered
```

通常不是视频文件的问题，而是 FunASR 第一次运行时需要从 ModelScope 下载模型，但当前网络、代理或证书连接失败。可以尝试：

1. 检查网络是否能访问 `www.modelscope.cn`。
2. 如果正在使用代理，尝试关闭代理后重新运行，或换一个稳定的网络环境。
3. 重新运行程序，模型下载成功后通常会被缓存，后续启动会更快。
4. 本项目代码已使用完整模型 ID，避免部分 FunASR 版本无法识别 `paraformer-zh` 短别名的问题。

## License

本项目基于 MIT License 开源。你可以自由使用、复制、修改和分发本项目代码，但需要保留原始许可证声明。

---

# MP4 Video Transcription Tool

> A local video-to-text tool powered by FunASR. It extracts audio from video files and generates timestamped TXT transcripts with punctuation and speaker labels.

![image-20260619195613010](README.assets/image-20260619195613010.png)

## Overview

This project is mainly designed for **video transcription**. It extracts the audio track from a video file, runs local automatic speech recognition, and saves a `.txt` transcript next to the original video.

Although the internal pipeline works on audio after extraction, the current UI and workflow are built around video files. It is suitable for interview recordings, meeting videos, lectures, and other recorded video materials.

## Features

- Simple desktop GUI
- One-click Windows startup through `start_tool.bat`
- Supports MP4, AVI, MOV, MKV and similar video formats
- Extracts 16 kHz mono WAV audio with FFmpeg
- Uses the local FunASR Paraformer Chinese ASR model
- Includes VAD, Chinese punctuation restoration, and speaker diarization
- Generates TXT transcripts with timestamps
- Processes long videos in 3-minute chunks to reduce memory usage
- Preloads the ASR model in the background after startup

## Files

```text
.
+-- mp4_to_text.py      # Main GUI application and video transcription pipeline
+-- start_tool.bat      # Windows launcher
+-- extract_pdf.py      # Standalone PDF text extraction helper, not part of the main pipeline
+-- requirements.txt    # Python dependency list
+-- LICENSE             # MIT open-source license
+-- README.md           # Project documentation
+-- README.assets/      # README image assets
```

## Requirements

- Windows
- Python 3.8 or later
- FFmpeg
- Python packages:
  - funasr
  - torch
  - soundfile
  - numpy
  - tkinter, usually bundled with Python

For `extract_pdf.py`, install:

- PyMuPDF

## Installation

Creating a virtual environment is recommended:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install the main dependencies:

```bash
pip install -r requirements.txt
```

Install FFmpeg:

```bash
winget install ffmpeg
```

Check whether FFmpeg is available:

```bash
ffmpeg -version
```

## Usage

### Option 1: Start with the batch file

On Windows, double-click:

```text
start_tool.bat
```

Then select a video file in the GUI and start transcription after the model is ready.

### Option 2: Start from the command line

```bash
python mp4_to_text.py
```

Then follow the GUI prompts to select a video file.

## Output

If the input file is:

```text
interview.mp4
```

The tool will generate:

```text
interview.txt
```

Example output:

```text
[00:00:03] [Speaker0] Hello everyone, let's start the interview.
[00:00:08] [Speaker1] Sure, I will briefly introduce myself first.
```

## How It Works

1. The user selects a video file through the Tkinter GUI.
2. The program checks whether FFmpeg is available.
3. FFmpeg extracts the audio track and converts it to 16 kHz mono PCM WAV.
4. FunASR loads the Paraformer Chinese ASR model with:
   - `fsmn-vad` for voice activity detection
   - `ct-punc-c` for Chinese punctuation restoration
   - `cam++` for speaker diarization
5. Long audio is split into 3-minute chunks to avoid excessive memory usage.
6. Recognition results from all chunks are merged with corrected timestamp offsets.
7. The final transcript is saved as a timestamped TXT file, and the temporary WAV file is removed.

## Notes

- On the first run, FunASR may need to download model files, so network access may be required.
- Transcription speed depends on video length, CPU/GPU performance, and model loading time.
- The default model configuration is optimized for Chinese speech.
- Speaker labels are automatically inferred and may not be perfect in complex audio scenes.
- `extract_pdf.py` is a separate helper script for extracting text from a specific PDF file. It is not required for video transcription.

## Troubleshooting

### Model download fails or `paraformer-zh is not registered`

If you see errors like:

```text
Download ... failed
Unable to connect to proxy
SSLEOFError
paraformer-zh is not registered
```

This is usually not caused by the input video. On the first run, FunASR needs to download model files from ModelScope, and the download may fail because of network, proxy, or SSL issues. You can try:

1. Check whether `www.modelscope.cn` is reachable.
2. If a proxy is enabled, disable it temporarily or switch to a more stable network.
3. Run the program again. Once the models are downloaded, they are usually cached locally.
4. This project uses full ModelScope model IDs to avoid short alias registration issues in some FunASR versions.

## License

This project is released under the MIT License. You are free to use, copy, modify, and distribute the code, as long as the original license notice is preserved.
