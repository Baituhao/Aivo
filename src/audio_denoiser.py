import numpy as np
from loguru import logger

try:
    from scipy import signal as _scipy_signal
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False
    logger.warning("scipy 未安装，将使用纯 numpy 滤波（去噪效果略弱）")


def _numpy_highpass(data: np.ndarray, cutoff: float, fs: float) -> np.ndarray:
    """简单的一阶差分高通滤波，不依赖 scipy。"""
    alpha = 1.0 - (2 * np.pi * cutoff / fs)
    alpha = max(0.0, min(1.0, alpha))
    out = np.zeros_like(data)
    out[0] = data[0]
    for i in range(1, len(data)):
        out[i] = alpha * (out[i - 1] + data[i] - data[i - 1])
    return out


class AudioDenoiser:
    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.noise_profile = None
        self.noise_frames  = []
        self.noise_learning_frames = 30
        self.highpass_cutoff = 80
        self.lowpass_cutoff  = 7999

        if _HAS_SCIPY:
            self.sos_high = _scipy_signal.butter(
                4, self.highpass_cutoff, 'hp', fs=sample_rate, output='sos')
            self.sos_low  = _scipy_signal.butter(
                4, self.lowpass_cutoff,  'lp', fs=sample_rate, output='sos')

        logger.info(f"音频去噪器初始化完成 (scipy={'yes' if _HAS_SCIPY else 'no'})")

    def learn_noise(self, audio_frame: bytes) -> bool:
        arr = np.frombuffer(audio_frame, dtype=np.int16).astype(np.float32)
        self.noise_frames.append(arr)
        if len(self.noise_frames) >= self.noise_learning_frames:
            noise_data = np.concatenate(self.noise_frames)
            self.noise_profile = np.abs(np.fft.rfft(noise_data)).mean()
            logger.info("噪音特征学习完成")
            return True
        return False

    def denoise(self, audio_frame: bytes) -> bytes:
        arr = np.frombuffer(audio_frame, dtype=np.int16).astype(np.float32)

        # 音量归一化：只对超过阈值的音频归一化，避免放大底噪
        rms = np.sqrt(np.mean(arr ** 2))
        rms_threshold = 500.0   # 低于此值视为底噪，不归一化
        if rms > rms_threshold:
            target_rms = 3000.0   # 目标 RMS（经验值，16bit 音频）
            arr = arr * (target_rms / rms)

        if _HAS_SCIPY:
            filtered = _scipy_signal.sosfilt(self.sos_high, arr)
            filtered = _scipy_signal.sosfilt(self.sos_low,  filtered)
        else:
            filtered = _numpy_highpass(arr, self.highpass_cutoff, self.sample_rate)

        if self.noise_profile is not None:
            fft     = np.fft.rfft(filtered)
            mag     = np.abs(fft)
            phase   = np.angle(fft)
            mag     = np.maximum(mag - self.noise_profile * 0.5, 0)
            filtered = np.fft.irfft(mag * np.exp(1j * phase), n=len(filtered))

        filtered = np.clip(filtered, -32768, 32767)
        return filtered.astype(np.int16).tobytes()
