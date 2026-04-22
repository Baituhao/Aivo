import pyaudio
import asyncio
from loguru import logger

class AudioManager:
    def __init__(self, sample_rate: int = 16000, channels: int = 1, chunk_size: int = 480):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.is_recording = False

        logger.info(f"音频管理器初始化: {sample_rate}Hz, {channels}ch")

    def start_recording(self):
        if self.stream is None:
            self.stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size
            )
            self.is_recording = True
            logger.info("开始录音")

    def read_frame(self) -> bytes:
        if self.stream and self.is_recording:
            return self.stream.read(self.chunk_size, exception_on_overflow=False)
        return b""

    def stop_recording(self):
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
            self.is_recording = False
            logger.info("停止录音")

    def close(self):
        self.stop_recording()
        self.audio.terminate()
        logger.info("音频管理器已关闭")