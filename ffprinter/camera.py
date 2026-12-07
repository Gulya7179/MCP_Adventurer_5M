"""Работа с MJPEG-потоком камеры AD5M (порт 8080).

Камера отдаёт ``multipart/x-mixed-replace; boundary=boundarydonotcross``.
Кадры — обычные JPEG. Отдельного ``?action=snapshot`` на прошивке 3.1.5 нет:
на такой запрос принтер просто молчит, поэтому снимок берётся из потока.
"""

from __future__ import annotations

import socket
import time
import urllib.request
from pathlib import Path
from typing import Iterator, Optional

BOUNDARY = b"boundarydonotcross"


class CameraError(RuntimeError):
    """Камера недоступна."""


def stream_url(host: str, port: int = 8080) -> str:
    return f"http://{host}:{port}/?action=stream"


def grab_frame(host: str, port: int = 8080, timeout: float = 8.0) -> bytes:
    """Забирает один JPEG-кадр из MJPEG-потока."""
    req = urllib.request.Request(stream_url(host, port))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            buf = b""
            deadline = time.time() + timeout
            while time.time() < deadline:
                chunk = resp.read(65536)
                if not chunk:
                    break
                buf += chunk
                start = buf.find(b"\xff\xd8")
                if start < 0:
                    continue
                end = buf.find(b"\xff\xd9", start)
                if end > 0:
                    return buf[start : end + 2]
    except (urllib.error.URLError, socket.timeout, OSError) as exc:
        raise CameraError(f"камера недоступна: {exc}") from exc
    raise CameraError("не удалось выделить JPEG-кадр из потока")


def save_frame(host: str, dest: str | Path, port: int = 8080) -> Path:
    path = Path(dest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(grab_frame(host, port))
    return path


def frames(host: str, port: int = 8080, limit: Optional[int] = None) -> Iterator[bytes]:
    """Генератор кадров для прямой трансляции."""
    req = urllib.request.Request(stream_url(host, port))
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            buf = b""
            count = 0
            while limit is None or count < limit:
                chunk = resp.read(8192)
                if not chunk:
                    break
                buf += chunk
                while True:
                    start = buf.find(b"\xff\xd8")
                    if start < 0:
                        buf = b""
                        break
                    end = buf.find(b"\xff\xd9", start)
                    if end < 0:
                        buf = buf[start:]
                        break
                    yield buf[start : end + 2]
                    count += 1
                    buf = buf[end + 2 :]
                    if limit is not None and count >= limit:
                        break
    except (urllib.error.URLError, socket.timeout, OSError) as exc:
        raise CameraError(f"камера недоступна: {exc}") from exc


def available(host: str, port: int = 8080, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False
