import whisper
import numpy as np
from loguru import logger


class STTEngine:
    def __init__(self, model: str = "base", language: str = "zh",
                 device: str = "cpu", initial_prompt: str = ""):
        logger.info(f"正在加载Whisper模型: {model}")
        self.model = whisper.load_model(model, device=device)
        self.language = language
        self.initial_prompt = initial_prompt
        self.previous_text = ""   # 保留上一次识别结果，提升上下文连贯性
        logger.info("Whisper模型加载完成")

    async def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> str:
        try:
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

            # 构建上下文提示：initial_prompt + 上一句话的末尾
            prompt = self.initial_prompt
            if self.previous_text:
                prompt = f"{prompt} {self.previous_text[-60:]}"   # 取最后60字作为上下文

            result = self.model.transcribe(
                audio_array,
                language=self.language,
                fp16=False,
                initial_prompt=prompt if prompt else None,
                condition_on_previous_text=True,   # 利用前文提升准确度
                temperature=0.0,                   # 贪心解码，更稳定
                compression_ratio_threshold=2.4,   # 过滤重复输出
                logprob_threshold=-1.0,            # 过滤低置信度片段
                no_speech_threshold=0.6,           # 提高静音检测阈值
            )

            # Whisper 自身对"无人声"的置信度，超过0.5直接丢弃
            segments = result.get("segments", [])
            no_speech_prob = segments[0].get("no_speech_prob", 0.0) if segments else 0.0
            if no_speech_prob > 0.5:
                logger.debug(f"Whisper 判断无人声 (no_speech_prob={no_speech_prob:.2f})，丢弃")
                return ""

            text = result["text"].strip()

            # 过滤明显的幻觉输出（Whisper 常见问题）
            if text and not _is_hallucination(text):
                self.previous_text = text
                logger.info(f"识别结果: {text}")
                return text
            else:
                logger.warning(f"过滤疑似幻觉输出: {text}")
                return ""

        except Exception as e:
            logger.error(f"语音识别失败: {e}")
            return ""


def _is_hallucination(text: str) -> bool:
    """检测 Whisper 常见的幻觉输出模式。"""
    # 过短或过长
    if len(text) < 2 or len(text) > 500:
        return True
    # 重复字符过多（如 "谢谢谢谢谢谢"）
    if any(text.count(c * 3) > 0 for c in set(text)):
        return True
    # Whisper 中文常见幻觉短语
    hallucination_phrases = [
        "字幕由", "amara.org", "社区提供", "请不吝点赞",
        "谢谢观看", "请订阅", "下期再见"
    ]
    return any(phrase in text for phrase in hallucination_phrases)