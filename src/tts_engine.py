import edge_tts
import pygame
import asyncio
import tempfile
import os
import re
import numpy as np
from loguru import logger

class TTSEngine:
    def __init__(self, voice: str = "zh-CN-XiaoxiaoNeural", rate: str = "+0%", volume: str = "+0%"):
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.is_playing = False
        self.should_stop = False
        self.volume_callback = None  # 音量回调，用于口型同步

        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
        logger.info(f"TTS引擎初始化: {voice}")

    def set_volume_callback(self, callback):
        """设置音量回调函数，用于实时口型同步"""
        self.volume_callback = callback

    @staticmethod
    def remove_emojis(text: str) -> str:
        """移除文本中的emoji表情，保留中英文和标点"""
        # 只过滤真正的emoji，不要过滤标点符号
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # 表情符号
            "\U0001F300-\U0001F5FF"  # 符号和象形文字
            "\U0001F680-\U0001F6FF"  # 交通和地图符号
            "\U0001F1E0-\U0001F1FF"  # 旗帜
            "\U0001F900-\U0001F9FF"  # 补充符号和象形文字
            "\U0001FA00-\U0001FA6F"  # 扩展A
            "\U0001FA70-\U0001FAFF"  # 扩展B
            "\U00002600-\U000027BF"  # 杂项符号和装饰符号
            "]+",
            flags=re.UNICODE
        )
        cleaned = emoji_pattern.sub(' ', text)  # 用空格替换，避免词语粘连
        # 清理多余空格
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned

    async def synthesize(self, text: str) -> bytes:
        try:
            communicate = edge_tts.Communicate(text, self.voice, rate=self.rate, volume=self.volume)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data
        except Exception as e:
            logger.error(f"语音合成失败: {e}")
            return b""

    async def speak(self, text: str):
        if not text:
            return

        # 移除emoji表情
        clean_text = self.remove_emojis(text)
        if not clean_text:
            logger.warning("文本过滤后为空，跳过语音合成")
            return

        logger.info(f"开始语音合成: {clean_text[:50]}...")
        audio_data = await self.synthesize(clean_text)

        if not audio_data:
            return

        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
            f.write(audio_data)
            temp_file = f.name

        try:
            self.is_playing = True
            self.should_stop = False

            pygame.mixer.music.load(temp_file)
            pygame.mixer.music.play()

            # 实时音量监测（用于口型同步）
            while pygame.mixer.music.get_busy() and not self.should_stop:
                if self.volume_callback:
                    # 获取当前播放位置的音量（简化版：基于播放状态）
                    # 真实音量需要音频分析，这里用正弦波模拟
                    import time
                    t = time.time()
                    volume = abs(np.sin(t * 8)) * 0.8 + 0.2  # 模拟说话音量
                    self.volume_callback(volume)
                await asyncio.sleep(0.05)

            if self.volume_callback:
                self.volume_callback(0.0)  # 停止时闭嘴

            pygame.mixer.music.stop()
            self.is_playing = False

        finally:
            try:
                os.unlink(temp_file)
            except:
                pass

    def stop(self):
        if self.is_playing:
            self.should_stop = True
            pygame.mixer.music.stop()
            self.is_playing = False
            logger.info("语音播放已停止")