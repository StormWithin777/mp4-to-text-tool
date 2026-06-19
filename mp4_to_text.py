# -*- coding: utf-8 -*-
"""
MP4 语音转文字工具
- 选择 MP4 文件
- 自动提取音频 → 语音识别（FunASR Paraformer）
- 输出带标点、时间戳、说话人区分的 TXT 文件
- 保存到 MP4 同目录
"""

import os
import sys
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import timedelta


def _ensure_ffmpeg_in_path():
    """确保 ffmpeg 可被 FunASR 内部的 pydub/torchaudio 找到"""
    # 尝试常见路径
    candidates = [
        os.path.expanduser("~") + r"\AppData\Local\Microsoft\WinGet\Links",
        os.path.expanduser("~") + r"\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin",
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
    ]
    for d in candidates:
        exe = os.path.join(d, "ffmpeg.exe")
        if os.path.exists(exe):
            os.environ["PATH"] = d + ";" + os.environ.get("PATH", "")
            return exe
    return None


# 在导入 FunASR 之前就确保 ffmpeg 在 PATH 中
_FFMPEG_EXE = _ensure_ffmpeg_in_path()


def format_timestamp(ms):
    """将毫秒转为 HH:MM:SS 格式"""
    total_seconds = int(ms) / 1000
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = int(total_seconds % 60)
    return f"[{hours:02d}:{minutes:02d}:{seconds:02d}]"


class TranscribeTool:
    def __init__(self, root):
        self.root = root
        self.root.title("MP4 语音转文字工具")
        self.root.geometry("700x480")
        self.root.resizable(False, False)

        # 居中
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() - 700) // 2
        y = (self.root.winfo_screenheight() - 480) // 2
        self.root.geometry(f"700x480+{x}+{y}")

        self.model = None
        self.is_running = False
        self._model_ready = False   # 预加载是否完成
        self._ffmpeg_path = "ffmpeg"

        self._build_ui()

        # 界面渲染完成后，立即在后台预加载模型
        self.root.after(500, self._preload_model_async)

    def _build_ui(self):
        # 标题
        title_frame = tk.Frame(self.root, bg="#1a73e8", height=60)
        title_frame.pack(fill="x")
        title_frame.pack_propagate(False)
        tk.Label(
            title_frame, text="🎙️  MP4 语音转文字工具",
            bg="#1a73e8", fg="white", font=("Microsoft YaHei", 16, "bold")
        ).pack(expand=True)

        # 说明
        info_frame = tk.Frame(self.root, padx=20, pady=15)
        info_frame.pack(fill="x")
        tk.Label(
            info_frame,
            text="选择 MP4 文件，自动转录为带标点、时间戳、说话人区分的 TXT 文件\n"
                 "基于 FunASR Paraformer（阿里达摩院），本地运行，无需 API Key",
            font=("Microsoft YaHei", 10), fg="#555555", justify="left"
        ).pack(anchor="w")

        # 文件选择
        file_frame = tk.Frame(self.root, padx=20)
        file_frame.pack(fill="x")

        tk.Label(file_frame, text="选择文件：", font=("Microsoft YaHei", 10)).pack(side="left")
        self.file_var = tk.StringVar(value="未选择文件")
        self.file_label = tk.Label(
            file_frame, textvariable=self.file_var,
            font=("Microsoft YaHei", 10), fg="#333333",
            anchor="w", relief="sunken", padx=10, width=50
        )
        self.file_label.pack(side="left", padx=(5, 10), fill="x", expand=True)

        tk.Button(
            file_frame, text="浏览...", command=self._select_file,
            font=("Microsoft YaHei", 9), width=8
        ).pack(side="left")

        # 分步骤进度区
        progress_frame = tk.Frame(self.root, padx=20, pady=15)
        progress_frame.pack(fill="x")

        # 步骤定义：(标签, 目标百分比)
        self.steps = [
            ("1. 检查环境", 10),
            ("2. 提取音频", 30),
            ("3. 加载模型", 50),
            ("4. 语音转录", 90),
            ("5. 保存结果", 100),
        ]
        self.current_step = -1  # -1 表示未开始

        # 步骤标签行（水平排列）
        step_labels_frame = tk.Frame(progress_frame)
        step_labels_frame.pack(fill="x")

        self.step_label_vars = []
        for label_text, pct in self.steps:
            var = tk.StringVar(value=label_text)
            self.step_label_vars.append(var)
            lbl = tk.Label(
                step_labels_frame, textvariable=var,
                font=("Microsoft YaHei", 9), fg="#999999", width=14, anchor="w"
            )
            lbl.pack(side="left")

        # 状态变量（用于显示每步的子状态）
        self.step_status_var = tk.StringVar(value="")
        tk.Label(
            progress_frame, textvariable=self.step_status_var,
            font=("Microsoft YaHei", 9), fg="#666666", anchor="w"
        ).pack(fill="x", pady=(5, 3))

        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        style = ttk.Style()
        style.theme_use("default")
        style.configure("blue.Horizontal.TProgressbar",
                        troughcolor="#e0e0e0", background="#1a73e8", thickness=22)
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var,
            maximum=100, mode="determinate", length=640,
            style="blue.Horizontal.TProgressbar"
        )
        self.progress_bar.pack(fill="x")

        # 百分比标签
        self.pct_var = tk.StringVar(value="")
        tk.Label(
            progress_frame, textvariable=self.pct_var,
            font=("Consolas", 10, "bold"), fg="#1a73e8", anchor="e"
        ).pack(fill="x", pady=(2, 0))

        # 日志区
        log_frame = tk.Frame(self.root, padx=20)
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(
            log_frame, height=6, font=("Consolas", 9),
            state="disabled", wrap="word", relief="sunken", bd=1
        )
        scrollbar = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True)

        # 底部按钮区
        btn_frame = tk.Frame(self.root, padx=20, pady=8)
        btn_frame.pack(fill="x")

        # 模型加载状态提示（左边）
        self.model_status_var = tk.StringVar(value="⏳ 模型加载中，请稍候...")
        self.model_status_lbl = tk.Label(
            btn_frame, textvariable=self.model_status_var,
            font=("Microsoft YaHei", 9), fg="#e65100"
        )
        self.model_status_lbl.pack(side="left")

        self.start_btn = tk.Button(
            btn_frame, text="🚀 开始转录", command=self._start_transcribe,
            font=("Microsoft YaHei", 11, "bold"), bg="#1a73e8", fg="white",
            activebackground="#1557b0", width=15, height=1, state="disabled"
        )
        self.start_btn.pack(side="right")

    def _preload_model_async(self):
        """窗口启动后立即在后台加载模型，加载完成前禁用开始按钮"""
        def _load():
            self._log("🔄 后台预加载模型中（窗口已可操作）...")
            try:
                self._load_model()
                self._model_ready = True
                def _done():
                    self.model_status_var.set("✅ 模型就绪，选择文件即可开始")
                    self.model_status_lbl.config(fg="#2e7d32")
                    # 如果用户已经选好了文件，立刻激活按钮
                    if self.file_var.get() and self.file_var.get() != "未选择文件":
                        self.start_btn.config(state="normal")
                self._ui(_done)
                self._log("✅ 模型预加载完成，随时可以开始转录")
            except Exception as e:
                self._model_ready = False
                def _err():
                    self.model_status_var.set(f"❌ 模型加载失败：{str(e)[:40]}")
                    self.model_status_lbl.config(fg="#c62828")
                self._ui(_err)
                self._log(f"❌ 模型预加载失败：{e}")

        threading.Thread(target=_load, daemon=True).start()

    def _ui(self, fn):
        """在主线程执行 UI 更新（子线程安全）"""
        self.root.after(0, fn)

    def _log(self, msg):
        """线程安全的日志写入"""
        def _do():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self._ui(_do)

    def _update_step(self, step_index, status_text=None):
        """线程安全的步骤进度更新"""
        def _do():
            self.current_step = step_index
            _, pct = self.steps[step_index]
            self.progress_var.set(pct)
            self.pct_var.set(f"{pct}%")

            if status_text:
                self.step_status_var.set(status_text)

            for i, var in enumerate(self.step_label_vars):
                label_text, _ = self.steps[i]
                if i < step_index:
                    var.set(f"✓ {label_text}")
                elif i == step_index:
                    var.set(f"▶ {label_text}")
                else:
                    var.set(f"  {label_text}")
        self._ui(_do)

    def _update_progress(self, pct, status_text):
        """线程安全的进度条细粒度更新（用于分段转录内部）"""
        def _do():
            self.progress_var.set(pct)
            self.pct_var.set(f"{pct}%")
            self.step_status_var.set(status_text)
        self._ui(_do)

    def _reset_steps(self):
        """重置所有步骤到初始状态"""
        def _do():
            self.current_step = -1
            self.progress_var.set(0)
            self.pct_var.set("")
            self.step_status_var.set("")
            for i, var in enumerate(self.step_label_vars):
                label_text, _ = self.steps[i]
                var.set(f"  {label_text}")
        self._ui(_do)

    def _select_file(self):
        filepath = filedialog.askopenfilename(
            title="选择 MP4 文件",
            filetypes=[("MP4 文件", "*.mp4"), ("视频文件", "*.mp4 *.avi *.mov *.mkv"), ("所有文件", "*.*")]
        )
        if filepath:
            self.file_var.set(filepath)
            self._log(f"已选择：{os.path.basename(filepath)}")
            # 只有模型已就绪才激活按钮，否则等预加载完成后自动激活
            if self._model_ready:
                self.start_btn.config(state="normal")

    def _check_ffmpeg(self):
        """检查 ffmpeg 是否可用"""
        if _FFMPEG_EXE and os.path.exists(_FFMPEG_EXE):
            self._ffmpeg_path = _FFMPEG_EXE
            return True
        # 回退：检查 PATH 中是否有
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"], capture_output=True, timeout=5
            )
            if result.returncode == 0:
                self._ffmpeg_path = "ffmpeg"
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
        return False

    def _extract_audio(self, mp4_path, wav_path):
        """用 ffmpeg 从 mp4 提取 16kHz 单声道 wav"""
        cmd = [
            self._ffmpeg_path, "-i", mp4_path,
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            wav_path, "-y"
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=600)
        if result.returncode != 0:
            stderr_text = result.stderr.decode("utf-8", errors="ignore")[-1000:]
            raise RuntimeError(f"ffmpeg 提取音频失败：\n{stderr_text}")
        # 确认输出文件存在且非空
        if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 1000:
            raise RuntimeError(f"ffmpeg 输出文件异常（太小或不存在）")
        return wav_path

    def _load_model(self):
        """加载 FunASR 模型（延迟加载）"""
        self._log("加载 FunASR Paraformer 模型...")

        from funasr import AutoModel

        self.model = AutoModel(
            model="iic/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
            vad_model="iic/speech_fsmn_vad_zh-cn-16k-common-pytorch",
            punc_model="iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch",
            spk_model="iic/speech_campplus_sv_zh-cn_16k-common",
            disable_update=True,
        )
        self._log("模型加载完成！")
        return self.model

    def _transcribe(self, model, wav_path):
        """分段转录：每次处理 CHUNK_MINUTES 分钟，避免内存溢出，同时实时更新进度"""
        import soundfile as sf
        import numpy as np
        import gc
        import torch

        CHUNK_MINUTES = 3           # 每段长度（分钟）——3分钟约60MB，内存友好
        SAMPLE_RATE   = 16000
        CHUNK_SAMPLES = CHUNK_MINUTES * 60 * SAMPLE_RATE

        def _free_memory():
            """彻底释放 Python + PyTorch 占用的内存"""
            gc.collect()
            gc.collect()   # 两次确保循环引用也被清理
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
            # CPU 版：强制释放 PyTorch 内存池（>= 2.1 支持）
            try:
                torch._C._free_weak_ref_dead_obj_list()
            except Exception:
                pass

        # 先整体读取再逐段切片，避免 soundfile 多次 seek 引发问题
        speech, sample_rate = sf.read(wav_path, dtype="float32")

        # 单声道
        if len(speech.shape) == 2:
            speech = speech.mean(axis=1)

        # 重采样到 16000
        if sample_rate != SAMPLE_RATE:
            num_samples = int(len(speech) * SAMPLE_RATE / sample_rate)
            speech = np.interp(
                np.linspace(0, 1, num_samples),
                np.linspace(0, 1, len(speech)),
                speech
            )

        total_samples  = len(speech)
        total_duration = total_samples / SAMPLE_RATE
        num_chunks     = max(1, int(np.ceil(total_samples / CHUNK_SAMPLES)))

        self._log(f"总时长 {total_duration/60:.1f} 分钟，分 {num_chunks} 段处理（每段 {CHUNK_MINUTES} 分钟）")

        all_sentence_info = []
        chunk_offset_ms   = 0

        for i in range(num_chunks):
            start  = i * CHUNK_SAMPLES
            end    = min((i + 1) * CHUNK_SAMPLES, total_samples)
            chunk  = np.array(speech[start:end], dtype=np.float32)  # 强制新分配，不共享内存
            chunk_duration_s = (end - start) / SAMPLE_RATE

            # 更新进度条（线程安全）
            transcribe_progress = 50 + int((i / num_chunks) * 40)
            status = (
                f"正在转录第 {i+1}/{num_chunks} 段 "
                f"（{start/SAMPLE_RATE/60:.1f}~{end/SAMPLE_RATE/60:.1f} 分钟）..."
            )
            self._update_progress(transcribe_progress, status)
            self._log(f"  转录第 {i+1}/{num_chunks} 段 ({start/SAMPLE_RATE/60:.1f}-{end/SAMPLE_RATE/60:.1f} min)...")

            res = None
            try:
                res = model.generate(input=chunk, batch_size_s=30, hotword="")
            finally:
                del chunk
                _free_memory()   # 每段结束立即清理 PyTorch 内存池

            if res and len(res) > 0:
                seg_res = res[0]
                if isinstance(seg_res, dict) and "sentence_info" in seg_res:
                    for seg in seg_res["sentence_info"]:
                        adjusted = dict(seg)
                        adjusted["start"] = seg.get("start", 0) + chunk_offset_ms
                        adjusted["end"]   = seg.get("end",   0) + chunk_offset_ms
                        all_sentence_info.append(adjusted)
                elif isinstance(seg_res, dict) and "text" in seg_res:
                    all_sentence_info.append({
                        "text":  seg_res["text"],
                        "start": chunk_offset_ms,
                        "end":   chunk_offset_ms + int(chunk_duration_s * 1000),
                        "spk":   0,
                    })

            chunk_offset_ms += int(chunk_duration_s * 1000)

        # 包装成和原来一致的格式方便 _format_output 使用
        return [{"text": "", "sentence_info": all_sentence_info}]

    def _format_output(self, result, txt_path):
        """格式化输出：带时间戳 + 说话人 + 标点"""
        if not result or len(result) == 0:
            raise RuntimeError("转录结果为空")

        res = result[0]

        # FunASR 返回的结构：
        # res["text"] = 完整文本
        # res["sentence_info"] = [{"spk": 0, "start": 0, "end": 1000, "text": "..."}, ...]
        lines = []

        if "sentence_info" in res and res["sentence_info"]:
            sentence_info = res["sentence_info"]
            for seg in sentence_info:
                start_ms = seg.get("start", 0)
                end_ms = seg.get("end", 0)
                spk = seg.get("spk", 0)
                text = seg.get("text", "").strip()

                if not text:
                    continue

                timestamp = format_timestamp(start_ms)
                lines.append(f"{timestamp} [说话人{spk}] {text}")
        elif "timestamp_word" in res:
            # 备用：按词级别时间戳
            word_info = res["timestamp_word"]
            if isinstance(word_info, list):
                current_line = ""
                last_spk = None
                for word in word_info:
                    text = word.get("word", word.get("text", ""))
                    spk = word.get("spk", 0)
                    start_ms = word.get("start", 0)
                    if current_line == "":
                        current_line = f"{format_timestamp(start_ms)} [说话人{spk}] {text}"
                    else:
                        current_line += text
                if current_line:
                    lines.append(current_line)
        else:
            # 最基础的回退
            text = res.get("text", "")
            lines.append(text)

        output = "\n".join(lines)

        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(output)

        return output

    def _start_transcribe(self):
        if self.is_running:
            return

        mp4_path = self.file_var.get()
        if not mp4_path or mp4_path == "未选择文件":
            messagebox.showwarning("提示", "请先选择一个 MP4 文件")
            return

        self.is_running = True
        self.start_btn.config(state="disabled")

        # 确定输出路径
        base_name = os.path.splitext(os.path.basename(mp4_path))[0]
        output_dir = os.path.dirname(mp4_path)
        wav_path = os.path.join(output_dir, f"{base_name}_temp.wav")
        txt_path = os.path.join(output_dir, f"{base_name}.txt")

        # 在线程中运行
        def worker():
            try:
                # 1. 检查 ffmpeg
                self._update_step(0, "检查 ffmpeg 是否可用...")
                self._log("检查 ffmpeg...")
                if not self._check_ffmpeg():
                    env_path = os.environ.get("PATH", "")
                    new_path = os.path.expanduser("~") + "\\AppData\\Local\\Microsoft\\WinGet\\Links;" + env_path
                    os.environ["PATH"] = new_path
                    if not self._check_ffmpeg():
                        self.root.after(0, lambda: messagebox.showerror(
                            "错误", "未找到 ffmpeg！\n请确保已安装 ffmpeg 并添加到系统 PATH。\n\n安装方式：winget install ffmpeg"))
                        return
                self._log("ffmpeg 就绪 ✓")

                # 2. 提取音频
                self._update_step(1, f"从 {os.path.basename(mp4_path)} 提取音频...")
                self._log(f"提取音频：{mp4_path}")
                self._extract_audio(mp4_path, wav_path)
                self._log("音频提取完成 ✓")

                # 3. 加载模型（预加载时已完成，此处直接跳过）
                self._update_step(2, "模型已就绪（预加载）")
                self._log("模型就绪 ✓")

                # 4. 转录
                import time
                self._update_step(3, "准备开始分段转录...")
                self._log("开始语音识别...")
                t0 = time.time()
                result = self._transcribe(self.model, wav_path)
                elapsed = time.time() - t0
                self._log(f"转录完成，耗时 {elapsed:.0f} 秒 ✓")

                # 5. 格式化输出
                self._update_step(4, "正在保存结果...")
                output = self._format_output(result, txt_path)

                # 清理临时文件
                try:
                    os.remove(wav_path)
                    self._log("已清理临时音频文件")
                except:
                    pass

                self._log(f"✅ 转录完成！")
                self._log(f"输出文件：{txt_path}")

                # 统计信息
                line_count = len(output.split("\n"))
                char_count = len(output)
                self._log(f"共 {line_count} 行，{char_count} 个字符")

                # 最终进度 100%
                self._update_progress(100, "全部完成！")
                # 同时把步骤4标记为完成
                self._ui(lambda: [
                    var.set(f"✓ {self.steps[i][0]}") or None
                    for i, var in enumerate(self.step_label_vars)
                ])

                self.root.after(0, lambda: messagebox.showinfo(
                    "完成", f"转录完成！\n\n输出文件：\n{txt_path}\n\n共 {line_count} 行，{char_count} 个字符\n耗时 {elapsed:.0f} 秒"))

            except Exception as e:
                error_msg = str(e)
                self._log(f"❌ 错误：{error_msg}")
                self._update_progress(
                    self.progress_var.get(),
                    f"出错：{error_msg[:60]}"
                )
                self.root.after(0, lambda: messagebox.showerror("错误", f"转录失败：\n{error_msg}"))

            finally:
                # 清理可能残留的临时文件
                try:
                    if os.path.exists(wav_path):
                        os.remove(wav_path)
                except:
                    pass

                self.is_running = False
                self.start_btn.config(state="normal")

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()


def main():
    # 设置控制台编码
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)

    root = tk.Tk()
    app = TranscribeTool(root)
    root.mainloop()


if __name__ == "__main__":
    main()
