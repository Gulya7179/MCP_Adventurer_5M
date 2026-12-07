"""Конфигурация подключения к принтеру.

Хранится в config.json рядом с корнем проекта. Значения по умолчанию
соответствуют обнаруженному в локальной сети AD5M.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"


@dataclass
class PrinterConfig:
    host: str = "10.30.3.185"
    serial: str = "SNMQLE9300429"
    check_code: str = ""
    tcp_port: int = 8899
    http_port: int = 8898
    camera_port: int = 8080
    timeout: float = 5.0
    name: str = "FlashForge Adventurer 5M"

    @property
    def camera_url(self) -> str:
        return f"http://{self.host}:{self.camera_port}/?action=stream"

    @property
    def camera_snapshot_url(self) -> str:
        return f"http://{self.host}:{self.camera_port}/?action=snapshot"

    @property
    def http_base(self) -> str:
        return f"http://{self.host}:{self.http_port}"


def load(path: Optional[Path] = None) -> PrinterConfig:
    cfg_path = Path(path) if path else CONFIG_PATH
    data = {}
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
    known = {f for f in PrinterConfig.__dataclass_fields__}
    cfg = PrinterConfig(**{k: v for k, v in data.items() if k in known})
    # Переменные окружения имеют приоритет — удобно для разовых запусков.
    env_map = {
        "PRINTER_HOST": "host",
        "PRINTER_SERIAL": "serial",
        "PRINTER_CHECK_CODE": "check_code",
    }
    for env_key, attr in env_map.items():
        value = os.environ.get(env_key)
        if value:
            setattr(cfg, attr, value)
    return cfg


def save(cfg: PrinterConfig, path: Optional[Path] = None) -> Path:
    cfg_path = Path(path) if path else CONFIG_PATH
    cfg_path.write_text(
        json.dumps(asdict(cfg), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return cfg_path
