"""ffprinter — локальное управление FlashForge Adventurer 5M с macOS.

Модуль работает напрямую с принтером в локальной сети: TCP-протокол (8899),
HTTP REST API (8898) и камера (MJPEG на 8080). Облачные сервисы не используются.
"""

from __future__ import annotations

from .config import PrinterConfig, load as load_config, save as save_config
from .http_api import ApiResult, HttpClient, HttpApiError
from .tcp import PrinterFile, TcpClient, TcpError, TcpResponse

__version__ = "0.1.0"

__all__ = [
    "PrinterConfig",
    "load_config",
    "save_config",
    "HttpClient",
    "HttpApiError",
    "ApiResult",
    "TcpClient",
    "TcpError",
    "TcpResponse",
    "PrinterFile",
    "__version__",
]
