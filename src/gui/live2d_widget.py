from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings, QWebEnginePage
from PyQt6.QtCore import QUrl, pyqtSlot
from pathlib import Path
from loguru import logger


class Live2DPage(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source):
        logger.debug(f"[JS] {message}")


class Live2DWidget(QWebEngineView):
    def __init__(self, parent=None):
        super().__init__(parent)

        page = Live2DPage(self)
        self.setPage(page)

        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)

        self._mouth_value = 0.0
        self._speaking = False

        self.load_page()

    def load_page(self):
        web_path = Path(__file__).parent.parent.parent / "web" / "index.html"
        url = QUrl.fromLocalFile(str(web_path.absolute()))
        self.load(url)
        logger.info(f"Live2D页面加载: {url.toString()}")

    # ── 说话动画驱动 ──────────────────────────────────────
    def start_speaking(self):
        self._speaking = True
        self.page().runJavaScript("triggerMotion('TalkIdle', 0);")

    def stop_speaking(self):
        self._speaking = False
        self.set_mouth_open(0.0)
        self.page().runJavaScript("triggerMotion('Idle', 0);")

    # ── JS 接口 ──────────────────────────────────────────
    @pyqtSlot(float)
    def set_mouth_open(self, value: float):
        self.page().runJavaScript(f"setMouthOpen({value:.3f});")

    @pyqtSlot(str)
    def set_expression(self, name: str):
        self.page().runJavaScript(f"setExpression('{name}');")

    @pyqtSlot(str, int)
    def trigger_motion(self, group: str, index: int = 0):
        self.page().runJavaScript(f"triggerMotion('{group}', {index});")
