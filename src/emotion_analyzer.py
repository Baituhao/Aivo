"""
情感分析器 - 解析LLM结构化情感标签，并以丰富的启发式分析兜底
"""
import re
from typing import Optional, Tuple

# 情感 → Live2D Shizuku 表情ID 映射
# Shizuku 实际只有 f01–f04，参数含义如下：
#   f01: 无参数变化 → 中性/默认
#   f02: DONYORI暗淡+眼半闭+眉头下压+嘴角向下 → 难过/失落
#   f03: 眉头皱起+嘴角向下 → 烦恼/担心/生气
#   f04: 眼睛发光放大+脸红TERE+嘴大张 → 害羞/兴奋/开心
LIVE2D_EXPRESSIONS = {
    'happy':     'f04',   # 眼睛发光+脸红+嘴大张
    'excited':   'f04',   # 同上
    'shy':       'f04',   # TERE脸红正是害羞
    'sad':       'f02',   # DONYORI暗淡+眼半闭+嘴角向下
    'worried':   'f03',   # 眉头皱起+嘴角向下
    'angry':     'f03',   # 眉头皱起（与担心共用，Shizuku无独立生气表情）
    'thinking':  'f03',   # 眉头皱起最接近思考
    'surprised': 'f04',   # 眼睛放大发光
    'neutral':   'f01',   # 无参数变化，默认状态
}

# 启发式关键词，按情感分组（权重靠前的词权重更高）
_HEURISTIC: dict[str, list[str]] = {
    'excited': [
        '太棒了', '超级', '非常棒', '好厉害', '哇塞', '绝了', '牛啊', '强', '好激动',
        '🎉', '🔥', '✨', '🚀',
    ],
    'happy': [
        '哈哈', '嘻嘻', '开心', '高兴', '快乐', '喜欢', '太好了', '棒', '赞', '好的',
        '没问题', '当然', '好呀', '可以', '乐意', '😊', '😄', '😁', '🥰', '😍',
    ],
    'sad': [
        '难过', '伤心', '失望', '遗憾', '可惜', '心疼', '不舍', '哭', '泪',
        '😢', '😭', '😔', '💔', '🥺',
    ],
    'angry': [
        '生气', '愤怒', '讨厌', '烦死', '气死', '无语', '受不了', '烦透了',
        '😠', '😡', '💢', '🤬',
    ],
    'surprised': [
        '哇', '天啊', '不会吧', '真的假的', '震惊', '没想到', '居然', '竟然',
        '😲', '😮', '😯', '🤯', '‼️',
    ],
    'shy': [
        '害羞', '不好意思', '脸红', '羞羞', '嘿嘿',
        '😳', '☺️', '🫣',
    ],
    'worried': [
        '担心', '焦虑', '紧张', '不安', '害怕', '怎么办', '该怎么', '可能有问题',
        '😰', '😟', '😧', '🫤',
    ],
    'thinking': [
        '让我想想', '我觉得', '也许', '或许', '可能', '不确定', '嗯…', '嗯，',
        '🤔', '💭',
    ],
}

_TAG_RE = re.compile(r'^\[EMOTION:(\w+)\]', re.IGNORECASE)


def parse_emotion_tag(text: str) -> Tuple[Optional[str], str]:
    """
    尝试从文本开头提取 [EMOTION:xxx] 标签。
    返回 (emotion_key | None, 去掉标签后的纯文本)。
    """
    m = _TAG_RE.match(text.lstrip())
    if m:
        key = m.group(1).lower()
        clean = text[m.end():].lstrip()
        return key, clean
    return None, text


def heuristic_emotion(text: str) -> Optional[str]:
    """
    纯启发式分析：对文本进行多维度关键词计分，返回得分最高的情感键。
    加权策略：列表靠前的词权重=2，其余=1，防止常见词（如"好"）淹没强信号词。
    """
    scores: dict[str, float] = {}
    for emotion, keywords in _HEURISTIC.items():
        score = 0.0
        for i, kw in enumerate(keywords):
            if kw in text:
                score += 2.0 if i < 3 else 1.0
        if score > 0:
            scores[emotion] = score

    if not scores:
        return None
    return max(scores, key=scores.__getitem__)


def analyze(text: str) -> Tuple[Optional[str], str]:
    """
    主入口：先解析结构化标签，再启发式兜底。
    返回 (live2d_expression_id | None, 展示给用户的纯文本)。
    """
    if not text:
        return None, text

    emotion_key, clean_text = parse_emotion_tag(text)

    if emotion_key is None:
        emotion_key = heuristic_emotion(text)
        clean_text = text   # 无标签，原文不变

    expression = LIVE2D_EXPRESSIONS.get(emotion_key or '')
    return expression, clean_text


# 保留旧接口供向后兼容（只返回表情ID）
class EmotionAnalyzer:
    @staticmethod
    def analyze(text: str) -> Optional[str]:
        expression, _ = analyze(text)
        return expression
