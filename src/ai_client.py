from openai import AsyncOpenAI
from typing import AsyncIterator, Tuple, Optional
from loguru import logger
from emotion_analyzer import parse_emotion_tag


class AIClient:
    def __init__(self, api_key: str, base_url: str, model: str,
                 temperature: float = 0.7, max_tokens: int = 2000,
                 system_prompt: str = ""):
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.system_prompt = system_prompt
        self.messages = []

        # 最近一次回复解析出的情感键（供调用方查询）
        self.last_emotion: Optional[str] = None

        if system_prompt:
            self.messages.append({"role": "system", "content": system_prompt})

        logger.info(f"AI客户端初始化完成: {model}")

    def add_message(self, role: str, content: str):
        self.messages.append({"role": role, "content": content})

    def clear_history(self):
        self.messages = []
        if self.system_prompt:
            self.messages.append({"role": "system", "content": self.system_prompt})
        logger.info("对话历史已清空")

    async def chat(self, message: str, stream: bool = True) -> str | AsyncIterator[str]:
        self.add_message("user", message)
        self.last_emotion = None

        try:
            if stream:
                return self._chat_stream()
            else:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=self.messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
                raw = response.choices[0].message.content
                _, clean = parse_emotion_tag(raw)
                self.add_message("assistant", raw)   # 历史保留原始（含标签，供模型学习格式）
                return clean
        except Exception as e:
            logger.error(f"AI请求失败: {e}")
            raise

    async def _chat_stream(self) -> AsyncIterator[str]:
        """
        流式输出。第一个 chunk 可能含 [EMOTION:xxx] 前缀，需要先缓冲再剥离。
        剥离后的纯文本 chunk 继续 yield 给上层，避免 TTS/UI 收到标签字符。
        """
        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=self.messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True
            )

            full_raw = ""
            tag_stripped = False       # 是否已处理过标签
            tag_buf = ""               # 前缀缓冲区（最多积累到第一个 ']' 为止）

            async for chunk in stream:
                if not chunk.choices or chunk.choices[0].delta.content is None:
                    continue
                content = chunk.choices[0].delta.content
                if not content:
                    continue

                full_raw += content

                if tag_stripped:
                    # 标签已剥离，直接输出
                    yield content
                    continue

                # 尚未确认标签是否存在：继续缓冲直到看到 ']' 或确认无标签
                tag_buf += content
                if ']' in tag_buf or len(tag_buf) > 60:
                    # 尝试解析
                    emotion_key, remainder = parse_emotion_tag(tag_buf)
                    if emotion_key is not None:
                        self.last_emotion = emotion_key
                        logger.debug(f"流式解析到情感标签: {emotion_key}")
                    else:
                        remainder = tag_buf   # 无标签，原样输出
                    tag_stripped = True
                    if remainder:
                        yield remainder
                    tag_buf = ""

            # 末尾边界处理：缓冲区未flush（极短回复无 ']'）
            if not tag_stripped and tag_buf:
                emotion_key, remainder = parse_emotion_tag(tag_buf)
                if emotion_key is not None:
                    self.last_emotion = emotion_key
                tag_stripped = True
                if remainder:
                    yield remainder

            self.add_message("assistant", full_raw)

        except Exception as e:
            logger.error(f"AI流式请求失败: {e}")
            raise
