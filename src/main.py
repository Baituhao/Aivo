import sys
import asyncio
from collections import deque
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QThread, pyqtSignal
from loguru import logger

from config import get_config
from ai_client import AIClient
from stt_engine import STTEngine
from tts_engine import TTSEngine
from vad_detector import VADDetector
from audio_manager import AudioManager
from audio_denoiser import AudioDenoiser
import emotion_analyzer
from history_manager import HistoryManager
from gui.main_window import MainWindow


# ── 语音监听线程（始终监听，不再完全暂停）────────────────────────────────────

class VoiceThread(QThread):
    user_speech_detected = pyqtSignal(str)
    status_changed       = pyqtSignal(str, str)
    audio_frame_ready    = pyqtSignal(bytes, bool)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.running = False
        self.mic_enabled = True   # 硬关麦才停，AI 忙碌时不再暂停
        self.audio_manager = None
        self.vad_detector  = None
        self.stt_engine    = None
        self.denoiser      = None

    def run(self):
        asyncio.run(self._voice_loop())

    async def _voice_loop(self):
        sr = self.config.audio['sample_rate']

        self.audio_manager = AudioManager(
            sample_rate=sr,
            channels=self.config.audio['channels'],
            chunk_size=self.config.audio['chunk_size']
        )
        self.vad_detector = VADDetector(
            aggressiveness=self.config.vad['aggressiveness'],
            frame_duration=self.config.vad['frame_duration'],
            silence_duration=self.config.vad['silence_duration'],
            min_speech_duration=self.config.vad['min_speech_duration'],
            sample_rate=sr,
            energy_threshold=self.config.vad.get('energy_threshold', 200.0)
        )
        self.denoiser   = AudioDenoiser(sample_rate=sr)
        self.stt_engine = STTEngine(
            model=self.config.stt['model'],
            language=self.config.stt['language'],
            device=self.config.stt['device'],
            initial_prompt=self.config.stt.get('initial_prompt', '')
        )

        self.audio_manager.start_recording()
        self.running = True
        self.status_changed.emit("🎤 监听中", "#4CAF50")

        noise_learned = False
        while self.running:
            frame = self.audio_manager.read_frame()
            if not frame:
                await asyncio.sleep(0.01)
                continue

            if not noise_learned:
                noise_learned = self.denoiser.learn_noise(frame)
                continue

            if not self.mic_enabled:
                await asyncio.sleep(0.02)
                continue

            clean = self.denoiser.denoise(frame)
            done, audio_data = self.vad_detector.process_frame(clean)
            self.audio_frame_ready.emit(clean, self.vad_detector.is_speaking)

            if done and audio_data:
                self.status_changed.emit("🔊 识别中", "#2196F3")
                text = await self.stt_engine.transcribe(audio_data, sr)
                if text:
                    self.user_speech_detected.emit(text)
                self.status_changed.emit("🎤 监听中", "#4CAF50")

    def set_mic_enabled(self, enabled: bool):
        self.mic_enabled = enabled
        if not enabled and self.vad_detector:
            self.vad_detector.reset()

    # 向后兼容（旧代码可能调用 set_paused）
    def set_paused(self, paused: bool):
        pass

    def stop(self):
        self.running = False
        if self.audio_manager:
            self.audio_manager.close()


# ── AI 响应线程 ───────────────────────────────────────────────────────────────

class AIResponseThread(QThread):
    chunk_ready    = pyqtSignal(str)
    response_done  = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, ai_client, text):
        super().__init__()
        self.ai_client = ai_client
        self.text = text
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        asyncio.run(self._run())

    async def _run(self):
        try:
            full = ""
            async for chunk in await self.ai_client.chat(self.text, stream=True):
                if self._cancelled:
                    break
                full += chunk
                self.chunk_ready.emit(chunk)
            self.response_done.emit(full)
        except Exception as e:
            self.error_occurred.emit(str(e))


# ── TTS 线程 ──────────────────────────────────────────────────────────────────

class TTSThread(QThread):
    finished      = pyqtSignal()
    volume_update = pyqtSignal(float)

    def __init__(self, tts_engine, text):
        super().__init__()
        self.tts_engine = tts_engine
        self.text = text

    def run(self):
        self.tts_engine.set_volume_callback(lambda v: self.volume_update.emit(v))
        asyncio.run(self.tts_engine.speak(self.text))
        self.finished.emit()


# ── 主应用 ────────────────────────────────────────────────────────────────────

class AivoApp:
    def __init__(self):
        self.config = get_config()
        self.app    = QApplication(sys.argv)

        self.ai_client = AIClient(
            api_key=self.config.ai['api_key'],
            base_url=self.config.ai['base_url'],
            model=self.config.ai['model'],
            temperature=self.config.ai['temperature'],
            max_tokens=self.config.ai['max_tokens'],
            system_prompt=self.config.ai['system_prompt']
        )
        self.tts_engine = TTSEngine(
            voice=self.config.tts['voice'],
            rate=self.config.tts['rate'],
            volume=self.config.tts['volume']
        )

        self.window       = MainWindow(self.config)
        self.voice_thread = VoiceThread(self.config)

        self.history = HistoryManager(self.config.data_dir)
        self.window.set_history_manager(self.history)

        latest = self.history.load_latest_session()
        if latest:
            _sid, msgs = latest
            self.window.chat_widget.load_messages(msgs)
            logger.info(f"已恢复上次会话，共 {len(msgs)} 条消息")

        # 输入队列：AI 忙碌时缓存用户输入
        self._input_queue: deque[str] = deque()
        self._is_busy = False   # True = AI思考中 或 TTS播放中

        self._ai_thread  = None
        self._tts_thread = None

        # 信号连接
        self.voice_thread.user_speech_detected.connect(self.on_user_input)
        self.voice_thread.status_changed.connect(self.window.set_status)
        self.voice_thread.audio_frame_ready.connect(
            self.window.waveform_widget.update_audio_with_speaking
        )
        self.window.text_submitted.connect(self.on_user_input)
        self.window.clear_chat_signal.connect(self.on_clear_chat)
        self.window.mic_toggled.connect(self.on_mic_toggle)
        self.window.history_load_signal.connect(self._on_history_load)

    # ── 统一输入入口 ──────────────────────────────────────────────────────────

    def on_user_input(self, text: str):
        text = text.strip()
        if not text:
            return

        if self._is_busy:
            # AI 忙碌：打断当前 TTS，把新输入推入队列优先处理
            logger.info(f"打断当前回复，新输入入队: {text}")
            self._interrupt()
            self._input_queue.appendleft(text)  # 优先插到队首
            # 打断后 _on_tts_done 会被触发，进而消费队列
        else:
            self._process_input(text)

    def _interrupt(self):
        """停止 TTS 和正在进行的 AI 流式输出。"""
        if self._tts_thread and self._tts_thread.isRunning():
            self.tts_engine.stop()

        if self._ai_thread and self._ai_thread.isRunning():
            self._ai_thread.cancel()

        # 关闭当前 AI 消息气泡（如果还开着）
        self.window.chat_widget.end_ai_message()
        self.window.live2d_widget.stop_speaking()

    def _process_input(self, text: str):
        """真正开始处理一条用户输入。"""
        logger.info(f"用户: {text}")
        self.history.append("user", text)
        self._is_busy = True

        self.window.set_status("🤔 思考中", "#FFC107")
        self.window.chat_widget.add_user_message(text)
        self.window.chat_widget.begin_ai_message()

        self._ai_thread = AIResponseThread(self.ai_client, text)
        self._ai_thread.chunk_ready.connect(self.window.chat_widget.append_ai_chunk)
        self._ai_thread.response_done.connect(self._on_ai_done)
        self._ai_thread.error_occurred.connect(self._on_ai_error)
        self._ai_thread.start()

    # ── AI / TTS 回调 ─────────────────────────────────────────────────────────

    def _on_ai_done(self, full_text: str):
        self.window.chat_widget.end_ai_message()

        if not full_text.strip():
            # 被打断导致 full_text 为空，直接进入下一条
            self._on_tts_done()
            return

        logger.info(f"AI: {full_text[:80]}...")
        self.history.append("assistant", full_text)

        emotion_key = self.ai_client.last_emotion
        if emotion_key:
            expression = emotion_analyzer.LIVE2D_EXPRESSIONS.get(emotion_key)
        else:
            expression = emotion_analyzer.heuristic_emotion(full_text)
            expression = emotion_analyzer.LIVE2D_EXPRESSIONS.get(expression or '')

        if expression:
            logger.info(f"检测到情感表情: {expression} (来源: {'LLM标签' if emotion_key else '启发式'})")
            self.window.live2d_widget.set_expression(expression)

        self.window.set_status("💬 说话中", "#9C27B0")
        self.window.live2d_widget.start_speaking()

        self._tts_thread = TTSThread(self.tts_engine, full_text)
        self._tts_thread.finished.connect(self._on_tts_done)
        self._tts_thread.volume_update.connect(self.window.live2d_widget.set_mouth_open)
        self._tts_thread.start()

    def _on_tts_done(self):
        self.window.live2d_widget.stop_speaking()
        self.window.set_status("🎤 监听中", "#4CAF50")

        # 消费队列中缓存的下一条输入
        if self._input_queue:
            next_text = self._input_queue.popleft()
            logger.info(f"消费队列输入: {next_text}")
            self._process_input(next_text)
        else:
            self._is_busy = False

    def _on_ai_error(self, err: str):
        self.window.chat_widget.end_ai_message()
        logger.error(f"AI 错误: {err}")
        self.window.set_status("❌ 错误", "#F44336")
        self._is_busy = False

    # ── 其他 ──────────────────────────────────────────────────────────────────

    def on_clear_chat(self):
        self._input_queue.clear()
        self._interrupt()
        self._is_busy = False
        self.ai_client.clear_history()
        self.history.clear_session()
        logger.info("对话已清空")

    def _on_history_load(self, session_id: str):
        msgs = self.history.load_session(session_id)
        if not msgs:
            return
        self.window.chat_widget.load_messages(msgs)
        self.ai_client.clear_history()
        for m in msgs:
            role = "user" if m["role"] == "user" else "assistant"
            self.ai_client.add_message(role, m["text"])
        logger.info(f"已加载历史会话 {session_id}，共 {len(msgs)} 条消息")

    def on_mic_toggle(self, enabled: bool):
        self.voice_thread.set_mic_enabled(enabled)
        if not enabled:
            self.window.waveform_widget.clear()
        logger.info(f"麦克风{'开启' if enabled else '关闭'}")

    def run(self):
        self.window.show()
        self.voice_thread.start()
        try:
            sys.exit(self.app.exec())
        finally:
            self.voice_thread.stop()
            self.voice_thread.wait()


def main():
    logger.info("Aivo 启动")
    AivoApp().run()


if __name__ == "__main__":
    main()
