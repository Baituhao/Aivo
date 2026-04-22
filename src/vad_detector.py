import webrtcvad
import numpy as np
from loguru import logger


class VADDetector:
    def __init__(self, aggressiveness: int = 2, frame_duration: int = 30,
                 silence_duration: float = 2.0, min_speech_duration: float = 0.3,
                 sample_rate: int = 16000, energy_threshold: float = 200.0):
        self.vad = webrtcvad.Vad(aggressiveness)
        self.frame_duration = frame_duration
        self.sample_rate = sample_rate
        self.frame_size = int(sample_rate * frame_duration / 1000)
        self.energy_threshold = energy_threshold  # RMS 低于此值直接视为静音

        self.silence_frames = int(silence_duration * 1000 / frame_duration)
        self.min_speech_frames = int(min_speech_duration * 1000 / frame_duration)

        self.is_speaking = False
        self.speech_frames = []
        self.silence_counter = 0
        self.speech_counter = 0

        logger.info(f"VAD检测器初始化: aggressiveness={aggressiveness}, energy_threshold={energy_threshold}")

    def process_frame(self, frame: bytes) -> tuple[bool, bytes | None]:
        # 能量门限：RMS 过低直接当静音，不送给 webrtcvad 避免误检
        arr = np.frombuffer(frame, dtype=np.int16).astype(np.float32)
        rms = np.sqrt(np.mean(arr ** 2))
        if rms < self.energy_threshold:
            is_speech = False
        else:
            is_speech = self.vad.is_speech(frame, self.sample_rate)

        if is_speech:
            self.speech_counter += 1
            self.silence_counter = 0

            if not self.is_speaking and self.speech_counter >= self.min_speech_frames:
                self.is_speaking = True
                logger.info(f"检测到语音活动 (RMS={rms:.0f})")

            if self.is_speaking:
                self.speech_frames.append(frame)

        else:
            if self.is_speaking:
                self.speech_frames.append(frame)
                self.silence_counter += 1

                if self.silence_counter >= self.silence_frames:
                    logger.info("语音结束")
                    audio_data = b''.join(self.speech_frames)
                    self.reset()
                    return True, audio_data

            else:
                self.speech_counter = 0

        return False, None

    def reset(self):
        self.is_speaking = False
        self.speech_frames = []
        self.silence_counter = 0
        self.speech_counter = 0
