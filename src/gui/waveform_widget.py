from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QLinearGradient
import numpy as np


class WaveformWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(80)
        self.setMaximumHeight(80)

        self._NUM_BARS = 48          # 条形数量
        self._SMOOTH   = 0.25        # 平滑系数：越小越慢（原来是直接替换=1.0）

        self._bars      = np.zeros(self._NUM_BARS)   # 当前显示高度（已平滑）
        self._target    = np.zeros(self._NUM_BARS)   # 目标高度（来自音频）
        self.is_speaking = False

        self.setStyleSheet("background-color: transparent;")

        # 平滑定时器：60fps 更新，让条形缓慢靠近目标
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ── 公开接口 ──────────────────────────────────────────────────────────────

    def update_audio(self, audio_frame: bytes):
        if not audio_frame:
            return
        arr = np.frombuffer(audio_frame, dtype=np.int16).astype(np.float32) / 32768.0

        # 分成 N 段，每段取 RMS 作为目标高度
        n = self._NUM_BARS
        chunk = max(1, len(arr) // n)
        target = np.array([
            np.sqrt(np.mean(arr[i*chunk:(i+1)*chunk] ** 2))
            for i in range(n)
        ])
        # 拉伸到 0-1，留一点余量
        self._target = np.clip(target * 6.0, 0.0, 1.0)

    def update_audio_with_speaking(self, audio_frame: bytes, is_speaking: bool):
        self.is_speaking = is_speaking
        self.update_audio(audio_frame)

    def clear(self):
        self._target    = np.zeros(self._NUM_BARS)
        self._bars      = np.zeros(self._NUM_BARS)
        self.is_speaking = False
        self.update()

    # ── 内部 ──────────────────────────────────────────────────────────────────

    def _tick(self):
        # 指数平滑：bars 向 target 缓慢靠近
        self._bars += (self._target - self._bars) * self._SMOOTH
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # 背景透明（继承父级深色）
        painter.fillRect(0, 0, w, h, QColor(0, 0, 0, 0))

        n      = self._NUM_BARS
        gap    = 3
        bar_w  = max(2, (w - gap * (n - 1)) // n)
        total  = bar_w * n + gap * (n - 1)
        x0     = (w - total) // 2   # 居中

        # 颜色：说话时绿色渐变，静音时蓝紫渐变
        if self.is_speaking:
            c_top = QColor(72, 199, 116)    # #48C774
            c_bot = QColor(32, 160,  80)
        else:
            c_top = QColor(118, 101, 234)   # #7665EA
            c_bot = QColor(80,  70, 180)

        for i, amp in enumerate(self._bars):
            bar_h = max(3, int(amp * (h - 8)))
            x     = x0 + i * (bar_w + gap)
            y     = (h - bar_h) // 2

            grad = QLinearGradient(x, y, x, y + bar_h)
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)

            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            # 圆角矩形
            painter.drawRoundedRect(x, y, bar_w, bar_h, bar_w // 2, bar_w // 2)
