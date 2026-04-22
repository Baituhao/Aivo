from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                             QLabel, QPushButton, QDialog,
                             QListWidget, QListWidgetItem,
                             QMessageBox, QSplitter, QTextEdit, QFrame)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QAction
from .live2d_widget import Live2DWidget
from .chat_widget import ChatWidget
from .waveform_widget import WaveformWidget


_BASE_STYLE = """
    QMainWindow, QWidget#rightPanel {
        background-color: #171717;
    }
    QMenuBar {
        background-color: #171717;
        color: #888;
        font-size: 13px;
        border-bottom: 1px solid #242424;
    }
    QMenuBar::item:selected { background: #252525; color: #fff; }
    QMenu {
        background: #1e1e1e; color: #ccc;
        border: 1px solid #333;
    }
    QMenu::item:selected { background: #6c63ff; color: #fff; }
"""


class HistoryDialog(QDialog):
    session_load_requested   = pyqtSignal(str)
    session_delete_requested = pyqtSignal(str)

    def __init__(self, sessions: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("历史聊天记录")
        self.resize(700, 480)
        self.sessions = sessions
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("""
            QDialog  { background: #171717; color: #ddd; }
            QSplitter::handle { background: #252525; }
            QListWidget {
                background: #1e1e1e; color: #ccc;
                border: 1px solid #2a2a2a; border-radius: 8px;
                font-size: 13px; outline: none;
            }
            QListWidget::item { padding: 8px 10px; border-bottom: 1px solid #252525; }
            QListWidget::item:selected { background: #6c63ff; color: #fff; border-radius: 4px; }
            QTextEdit {
                background: #1e1e1e; color: #bbb;
                border: 1px solid #2a2a2a; border-radius: 8px;
                font-size: 13px; padding: 8px;
            }
            QPushButton {
                background: #252525; color: #ccc;
                border: 1px solid #333; border-radius: 6px;
                padding: 7px 16px; font-size: 13px;
            }
            QPushButton:hover   { background: #6c63ff; color: #fff; border-color: #6c63ff; }
            QPushButton#delete  { background: #2a1515; color: #e57373; border-color: #5c2222; }
            QPushButton#delete:hover { background: #c0392b; color: #fff; border-color: #c0392b; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.list_widget = QListWidget()
        for s in self.sessions:
            date_part = s["created_at"][:10]
            time_part = s["created_at"][11:19].replace("-", ":") if len(s["created_at"]) > 10 else ""
            label = f"{date_part}  {time_part}    {s['count']} 条\n{s['preview'] or '（空会话）'}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, s["session_id"])
            self.list_widget.addItem(item)
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        splitter.addWidget(self.list_widget)

        self.preview_label = QTextEdit()
        self.preview_label.setReadOnly(True)
        self.preview_label.setPlaceholderText("选择左侧会话查看预览…")
        splitter.addWidget(self.preview_label)
        splitter.setSizes([240, 440])
        layout.addWidget(splitter)

        btn_row = QHBoxLayout()
        self.load_btn = QPushButton("加载该会话")
        self.load_btn.setEnabled(False)
        self.load_btn.clicked.connect(self._on_load)

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("delete")
        self.delete_btn.setEnabled(False)
        self.delete_btn.clicked.connect(self._on_delete)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.reject)

        btn_row.addWidget(self.load_btn)
        btn_row.addWidget(self.delete_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def set_preview(self, messages: list[dict]):
        lines = []
        for m in messages:
            prefix = "你: " if m["role"] == "user" else "AI: "
            lines.append(prefix + m["text"])
        self.preview_label.setPlainText("\n\n".join(lines))

    def _on_item_changed(self, current, _previous):
        enabled = current is not None
        self.load_btn.setEnabled(enabled)
        self.delete_btn.setEnabled(enabled)
        if current:
            self.session_load_requested.emit(current.data(Qt.ItemDataRole.UserRole))

    def _on_load(self):
        item = self.list_widget.currentItem()
        if item:
            ret = QMessageBox.question(
                self, "加载会话", "加载该历史会话将替换当前对话，确认吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if ret == QMessageBox.StandardButton.Yes:
                self._load_sid = item.data(Qt.ItemDataRole.UserRole)
                self.accept()

    def _on_delete(self):
        item = self.list_widget.currentItem()
        if item:
            ret = QMessageBox.question(
                self, "删除会话", "确认永久删除该历史记录？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if ret == QMessageBox.StandardButton.Yes:
                self.session_delete_requested.emit(item.data(Qt.ItemDataRole.UserRole))
                self.list_widget.takeItem(self.list_widget.currentRow())
                self.preview_label.clear()
                self.load_btn.setEnabled(False)
                self.delete_btn.setEnabled(False)


class MainWindow(QMainWindow):
    clear_chat_signal   = pyqtSignal()
    text_submitted      = pyqtSignal(str)
    mic_toggled         = pyqtSignal(bool)
    history_load_signal = pyqtSignal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.mic_enabled = True
        self._history_manager = None
        self.init_ui()

    def set_history_manager(self, hm):
        self._history_manager = hm

    def init_ui(self):
        self.setWindowTitle("Aivo")
        self.setStyleSheet(_BASE_STYLE)
        self.resize(
            self.config.gui.get('window_width', 1200),
            self.config.gui.get('window_height', 800)
        )

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # ── 左侧：Live2D ─────────────────────────────────────
        self.live2d_widget = Live2DWidget()
        main_layout.addWidget(self.live2d_widget, 1)

        # 细分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedWidth(1)
        sep.setStyleSheet("background: #242424;")
        main_layout.addWidget(sep)

        # ── 右侧面板 ─────────────────────────────────────────
        right_panel = QWidget()
        right_panel.setObjectName("rightPanel")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # 顶部工具栏（状态 + 麦克风开关）
        toolbar = QWidget()
        toolbar.setFixedHeight(44)
        toolbar.setStyleSheet("background: #1a1a1a; border-bottom: 1px solid #242424;")
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(14, 0, 10, 0)
        tb_layout.setSpacing(8)

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #4CAF50; font-size: 10px;")
        tb_layout.addWidget(self.status_dot)

        self.status_label = QLabel("准备就绪")
        self.status_label.setStyleSheet("color: #888; font-size: 13px;")
        tb_layout.addWidget(self.status_label)

        tb_layout.addStretch()

        # 麦克风切换按钮（图标式，无文字）
        self.mic_button = QPushButton("🎤")
        self.mic_button.setCheckable(True)
        self.mic_button.setChecked(True)
        self.mic_button.setFixedSize(32, 32)
        self.mic_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_button.setToolTip("麦克风开/关")
        self.mic_button.setStyleSheet("""
            QPushButton {
                background: #252525;
                border: 1px solid #333;
                border-radius: 16px;
                font-size: 15px;
            }
            QPushButton:checked { background: #6c63ff; border-color: #6c63ff; }
            QPushButton:!checked{ background: #2a2a2a; border-color: #444; color: #555; }
            QPushButton:hover   { background: #6c63ff; border-color: #6c63ff; }
        """)
        self.mic_button.clicked.connect(self._on_mic_toggle)
        tb_layout.addWidget(self.mic_button)

        # 历史按钮
        hist_btn = QPushButton("🕐")
        hist_btn.setFixedSize(32, 32)
        hist_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hist_btn.setToolTip("历史记录 (Ctrl+H)")
        hist_btn.setStyleSheet("""
            QPushButton {
                background: #252525; border: 1px solid #333;
                border-radius: 16px; font-size: 15px;
            }
            QPushButton:hover { background: #333; border-color: #555; }
        """)
        hist_btn.clicked.connect(self._open_history)
        tb_layout.addWidget(hist_btn)

        # 清空按钮
        clear_btn = QPushButton("✕")
        clear_btn.setFixedSize(32, 32)
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.setToolTip("清空对话 (Ctrl+L)")
        clear_btn.setStyleSheet("""
            QPushButton {
                background: #252525; border: 1px solid #333;
                border-radius: 16px; font-size: 13px; color: #888;
            }
            QPushButton:hover { background: #3a1a1a; border-color: #c0392b; color: #e57373; }
        """)
        clear_btn.clicked.connect(self.on_clear_chat)
        tb_layout.addWidget(clear_btn)

        right_layout.addWidget(toolbar)

        # 声纹显示
        self.waveform_widget = WaveformWidget()
        self.waveform_widget.setStyleSheet("background: #1a1a1a; border-bottom: 1px solid #242424;")
        right_layout.addWidget(self.waveform_widget)

        # 聊天区
        self.chat_widget = ChatWidget()
        self.chat_widget.text_submitted.connect(self.text_submitted)
        right_layout.addWidget(self.chat_widget)

        main_layout.addWidget(right_panel, 1)

        self._create_menu_bar()
        # 不使用 QStatusBar，界面更简洁

    def _create_menu_bar(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu("文件")

        clear_action = QAction("清空对话", self)
        clear_action.setShortcut("Ctrl+L")
        clear_action.triggered.connect(self.on_clear_chat)
        file_menu.addAction(clear_action)

        history_action = QAction("历史记录…", self)
        history_action.setShortcut("Ctrl+H")
        history_action.triggered.connect(self._open_history)
        file_menu.addAction(history_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    # ── 公开接口 ──────────────────────────────────────────────

    def set_status(self, status: str, color: str = "#4CAF50"):
        # 去掉 emoji，只显示纯文字
        import re
        text = re.sub(r'[^-一-鿿　-〿，。！？、：；…·一-龥]', '', status).strip()
        self.status_label.setText(text or status)
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 10px;")
        self.status_label.setStyleSheet(f"color: {color}; font-size: 13px;")

    def set_input_enabled(self, enabled: bool):
        self.chat_widget.set_input_enabled(enabled)

    def on_clear_chat(self):
        self.clear_chat_signal.emit()
        self.chat_widget.clear()

    def _on_mic_toggle(self):
        self.mic_enabled = self.mic_button.isChecked()
        self.mic_toggled.emit(self.mic_enabled)

    def _open_history(self):
        if not self._history_manager:
            return
        sessions = self._history_manager.list_sessions()
        if not sessions:
            QMessageBox.information(self, "历史记录", "暂无保存的聊天记录。")
            return

        dlg = HistoryDialog(sessions, self)

        def on_preview(sid):
            msgs = self._history_manager.load_session(sid)
            dlg.set_preview(msgs)

        dlg.session_load_requested.connect(on_preview)
        dlg.session_delete_requested.connect(self._history_manager.delete_session)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            sid = getattr(dlg, "_load_sid", None)
            if sid:
                self.history_load_signal.emit(sid)
