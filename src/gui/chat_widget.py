from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QLineEdit, QPushButton)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QTextCursor, QKeyEvent


class InputBox(QLineEdit):
    submit = pyqtSignal(str)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and \
                not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            text = self.text().strip()
            if text:
                self.submit.emit(text)
                self.clear()
            return
        super().keyPressEvent(event)


class ChatWidget(QWidget):
    text_submitted = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ai_block_open = False
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 12)
        layout.setSpacing(10)

        # ── 对话显示区 ──────────────────────────────────────
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setStyleSheet("""
            QTextEdit {
                background-color: transparent;
                color: #e8e8e8;
                border: none;
                font-size: 14px;
                font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
                line-height: 1.6;
                padding: 4px;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 4px;
                border-radius: 2px;
            }
            QScrollBar::handle:vertical {
                background: #444;
                border-radius: 2px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        layout.addWidget(self.chat_display)

        # ── 输入区 ──────────────────────────────────────────
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_box = InputBox()
        self.input_box.setPlaceholderText("发送消息…")
        self.input_box.setFixedHeight(42)
        self.input_box.setStyleSheet("""
            QLineEdit {
                background-color: #2a2a2a;
                color: #e8e8e8;
                border: 1px solid #383838;
                border-radius: 21px;
                padding: 0px 18px;
                font-size: 14px;
                font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
            }
            QLineEdit:focus {
                border: 1px solid #6c63ff;
                background-color: #2f2f2f;
            }
        """)
        self.input_box.submit.connect(self._on_submit)

        self.send_btn = QPushButton("↑")
        self.send_btn.setFixedSize(42, 42)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c63ff;
                color: white;
                border: none;
                border-radius: 21px;
                font-size: 18px;
                font-weight: bold;
            }
            QPushButton:hover   { background-color: #7b73ff; }
            QPushButton:pressed { background-color: #5a52e0; }
            QPushButton:disabled{ background-color: #333; color: #555; }
        """)
        self.send_btn.clicked.connect(self._on_send_clicked)

        input_row.addWidget(self.input_box)
        input_row.addWidget(self.send_btn)
        layout.addLayout(input_row)

    # ── 内部槽 ──────────────────────────────────────────────
    def _on_submit(self, text: str):
        self.text_submitted.emit(text)

    def _on_send_clicked(self):
        text = self.input_box.text().strip()
        if text:
            self.input_box.clear()
            self.text_submitted.emit(text)

    def set_input_enabled(self, enabled: bool):
        self.input_box.setEnabled(enabled)
        self.send_btn.setEnabled(enabled)

    # ── 消息显示 ────────────────────────────────────────────
    def add_user_message(self, text: str):
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        self.chat_display.append(
            f'<div style="text-align:right;margin:6px 0 6px 40px;">'
            f'<span style="background:#6c63ff;color:#fff;padding:9px 14px;'
            f'border-radius:18px 18px 4px 18px;display:inline-block;'
            f'max-width:75%;word-break:break-all;line-height:1.5;'
            f'font-size:14px;">{safe}</span></div>'
        )
        self.scroll_to_bottom()

    def begin_ai_message(self):
        self._ai_block_open = True
        self.chat_display.append(
            '<div style="text-align:left;margin:6px 40px 6px 0;">'
            '<span style="background:#252525;color:#e0e0e0;padding:9px 14px;'
            'border-radius:18px 18px 18px 4px;display:inline-block;max-width:75%;'
            'word-break:break-all;line-height:1.5;font-size:14px;">'
        )

    def append_ai_chunk(self, chunk: str):
        safe = chunk.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(safe)
        self.chat_display.setTextCursor(cursor)
        self.scroll_to_bottom()

    def end_ai_message(self):
        if self._ai_block_open:
            cursor = self.chat_display.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertHtml('</span></div>')
            self.chat_display.setTextCursor(cursor)
            self._ai_block_open = False
            self.scroll_to_bottom()

    def add_ai_message(self, text: str):
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        self.chat_display.append(
            f'<div style="text-align:left;margin:6px 40px 6px 0;">'
            f'<span style="background:#252525;color:#e0e0e0;padding:9px 14px;'
            f'border-radius:18px 18px 18px 4px;display:inline-block;max-width:75%;'
            f'word-break:break-all;line-height:1.5;font-size:14px;">{safe}</span></div>'
        )
        self.scroll_to_bottom()

    def scroll_to_bottom(self):
        self.chat_display.verticalScrollBar().setValue(
            self.chat_display.verticalScrollBar().maximum()
        )

    def load_messages(self, messages: list[dict]):
        self.clear()
        for msg in messages:
            role = msg.get("role", "user")
            text = msg.get("text", "")
            if role == "user":
                self.add_user_message(text)
            else:
                self.add_ai_message(text)

    def clear(self):
        self.chat_display.clear()
        self._ai_block_open = False
