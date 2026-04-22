"""
聊天记录持久化管理器
- 每次会话保存为 data/history/YYYY-MM-DD_HH-MM-SS.json
- 格式: {"session_id": str, "created_at": ISO8601, "messages": [{"role", "text", "ts"}]}
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from loguru import logger


class HistoryManager:
    def __init__(self, data_dir: Path):
        self.history_dir = data_dir / "history"
        self.history_dir.mkdir(parents=True, exist_ok=True)

        self._session_id: str = _now_str()
        self._session_file: Path = self.history_dir / f"{self._session_id}.json"
        self._messages: list[dict] = []
        logger.info(f"历史记录会话: {self._session_id}")

    # ── 写入 ─────────────────────────────────────────────────────────────────

    def append(self, role: str, text: str):
        """追加一条消息（role: 'user' | 'assistant'）并立即持久化。"""
        entry = {"role": role, "text": text, "ts": datetime.now().isoformat()}
        self._messages.append(entry)
        self._save()

    def clear_session(self):
        """清空当前会话内容（文件保留但置空，或直接删除）。"""
        self._messages = []
        if self._session_file.exists():
            self._session_file.unlink()
        # 开新的 session ID 避免和旧文件冲突
        self._session_id = _now_str()
        self._session_file = self.history_dir / f"{self._session_id}.json"
        logger.info(f"会话已清空，新会话: {self._session_id}")

    # ── 读取 ─────────────────────────────────────────────────────────────────

    def list_sessions(self) -> list[dict]:
        """返回所有历史会话列表，按时间倒序。
        每项: {"session_id", "created_at", "preview", "count"}
        """
        sessions = []
        for f in sorted(self.history_dir.glob("*.json"), reverse=True):
            try:
                data = json.loads(f.read_text("utf-8"))
                msgs = data.get("messages", [])
                first_user = next((m["text"] for m in msgs if m["role"] == "user"), "")
                sessions.append({
                    "session_id": data.get("session_id", f.stem),
                    "created_at": data.get("created_at", f.stem),
                    "preview": first_user[:40] + ("…" if len(first_user) > 40 else ""),
                    "count": len(msgs),
                    "path": str(f),
                })
            except Exception:
                pass
        return sessions

    def load_session(self, session_id: str) -> list[dict]:
        """加载指定会话的消息列表，返回 [{"role", "text", "ts"}, ...]。"""
        path = self.history_dir / f"{session_id}.json"
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text("utf-8"))
            return data.get("messages", [])
        except Exception as e:
            logger.error(f"加载历史记录失败: {e}")
            return []

    def load_latest_session(self) -> Optional[tuple[str, list[dict]]]:
        """返回最近一次会话 (session_id, messages)，若无则返回 None。"""
        files = sorted(self.history_dir.glob("*.json"), reverse=True)
        for f in files:
            # 跳过当前会话自身（它是空的新文件）
            if f.stem == self._session_id:
                continue
            try:
                data = json.loads(f.read_text("utf-8"))
                msgs = data.get("messages", [])
                if msgs:
                    return f.stem, msgs
            except Exception:
                pass
        return None

    def delete_session(self, session_id: str):
        path = self.history_dir / f"{session_id}.json"
        if path.exists():
            path.unlink()
            logger.info(f"已删除历史记录: {session_id}")

    # ── 内部 ─────────────────────────────────────────────────────────────────

    def _save(self):
        payload = {
            "session_id": self._session_id,
            "created_at": self._session_id,   # ISO 格式时间字符串
            "messages": self._messages,
        }
        try:
            self._session_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), "utf-8"
            )
        except Exception as e:
            logger.error(f"保存历史记录失败: {e}")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
