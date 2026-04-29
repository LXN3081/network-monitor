"""配置管理模块。

从数据库或环境变量加载应用配置，提供统一的配置访问接口。
"""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from src.utils.exceptions import ConfigError

logger = logging.getLogger(__name__)

# 默认配置
DEFAULT_CONFIG: Dict[str, Any] = {
    "capture": {
        "default_interface": "",
        "default_filter": "",
        "queue_size": 10000,
        "snapshot_length": 65535,
        "buffer_timeout": 100,
    },
    "parse": {
        "deep_parse_protocols": ["DNS", "HTTP", "ARP"],
        "max_parse_time_us": 500,
        "truncated_threshold": 64,
    },
    "stats": {
        "rate_window_seconds": 5,
        "rate_history_length": 300,
        "top_n_count": 10,
        "low_freq_threshold": 5,
    },
    "ui": {
        "refresh_interval_ms": 100,
        "chart_refresh_ms": 1000,
        "table_max_rows": 10000,
        "theme": "light",
        "pie_max_slices": 8,
    },
    "alert": {
        "enabled": True,
        "default_cooldown": 60,
        "sound_critical": True,
        "log_max_entries": 1000,
        "persist_batch_size": 10,
    },
    "db": {
        "path": "",
        "archive_days": 7,
        "purge_archive_days": 30,
        "batch_insert_size": 100,
        "wal_mode": True,
    },
    "logging": {
        "level": "INFO",
        "max_file_size_mb": 10,
        "backup_count": 5,
        "capture_packets": False,
    },
}

# 环境变量映射
ENV_OVERRIDES = {
    "NM_CAPTURE_INTERFACE": ("capture", "default_interface"),
    "NM_DB_PATH": ("db", "path"),
    "NM_LOG_LEVEL": ("logging", "level"),
}


class ConfigManager:
    """应用配置管理器。

    配置优先级：环境变量 > 配置文件 > 默认值
    """

    def __init__(self, config_path: Optional[str] = None):
        """初始化配置管理器。

        Args:
            config_path: 配置文件路径。None 则使用默认路径。
        """
        self._config: Dict[str, Any] = {}
        self._config_path = config_path or self._default_config_path()
        self._load()

    @staticmethod
    def _default_config_path() -> str:
        """获取默认配置文件路径。"""
        if os.name == "nt":
            base = os.environ.get("APPDATA", str(Path.home()))
            return str(Path(base) / "NetworkMonitor" / "config.json")
        else:
            return str(Path.home() / ".config" / "network-monitor" / "config.json")

    def _load(self) -> None:
        """加载配置。"""
        # 1. 加载默认配置（深拷贝）
        self._config = json.loads(json.dumps(DEFAULT_CONFIG))

        # 2. 加载配置文件
        config_file = Path(self._config_path)
        if config_file.exists():
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    file_config = json.load(f)
                self._merge(self._config, file_config)
                logger.info("Loaded config from %s", self._config_path)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("Failed to load config file: %s", e)

        # 3. 应用环境变量覆盖
        for env_key, (section, key) in ENV_OVERRIDES.items():
            env_value = os.environ.get(env_key)
            if env_value is not None:
                self._config.setdefault(section, {})[key] = env_value
                logger.debug("Config override from env: %s=%s", env_key, env_value)

    @staticmethod
    def _merge(base: Dict, override: Dict) -> None:
        """递归合并字典，override 覆盖 base。"""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                ConfigManager._merge(base[key], value)
            else:
                base[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项，支持点号分隔路径。

        Args:
            key: 配置键，如 "capture.queue_size"
            default: 键不存在时的默认值

        Returns:
            配置值
        """
        parts = key.split(".")
        value = self._config
        for part in parts:
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """设置配置项（运行时）。"""
        parts = key.split(".")
        config = self._config
        for part in parts[:-1]:
            config = config.setdefault(part, {})
        config[parts[-1]] = value

    def save(self) -> None:
        """将当前配置持久化到配置文件。"""
        config_file = Path(self._config_path)
        config_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=4, ensure_ascii=False)
            logger.info("Config saved to %s", self._config_path)
        except OSError as e:
            raise ConfigError(f"Failed to save config: {e}") from e

    @property
    def config(self) -> Dict[str, Any]:
        """返回完整配置字典的只读副本。"""
        return json.loads(json.dumps(self._config))
