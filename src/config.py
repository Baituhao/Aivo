import os
import yaml
from pathlib import Path
from dotenv import load_dotenv
from loguru import logger

class Config:
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        load_dotenv(self.base_dir / ".env")

        config_path = self.base_dir / "config.yaml"
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        self.ai = self._load_ai_config(config_data.get('ai', {}))
        self.stt = config_data.get('stt', {})
        self.tts = config_data.get('tts', {})
        self.vad = config_data.get('vad', {})
        self.live2d = config_data.get('live2d', {})
        self.audio = config_data.get('audio', {})
        self.gui = config_data.get('gui', {})

        self.logs_dir = self.base_dir / "logs"
        self.logs_dir.mkdir(exist_ok=True)

        self.data_dir = self.base_dir / "data"
        self.data_dir.mkdir(exist_ok=True)

        logger.add(
            self.logs_dir / "aivo_{time}.log",
            rotation="1 day",
            retention="7 days",
            level="INFO"
        )

    def _load_ai_config(self, ai_config):
        return {
            'api_key': self._expand_env(ai_config.get('api_key', '')),
            'base_url': self._expand_env(ai_config.get('base_url', '')),
            'model': self._expand_env(ai_config.get('model', '')),
            'temperature': ai_config.get('temperature', 0.7),
            'max_tokens': ai_config.get('max_tokens', 2000),
            'system_prompt': ai_config.get('system_prompt', '')
        }

    def _expand_env(self, value):
        if isinstance(value, str) and value.startswith('${') and value.endswith('}'):
            env_var = value[2:-1]
            return os.getenv(env_var, '')
        return value

_config_instance = None

def get_config():
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance
