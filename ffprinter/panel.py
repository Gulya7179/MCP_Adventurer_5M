"""Локальная веб-панель управления AD5M.

Работает без внешних зависимостей: встроенный http.server + опрос принтера
по TCP-протоколу. Отдаёт JSON API и статическую страницу из web/.
Слушает только loopback — снаружи машины панель недоступна.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from . import camera, config
from .tcp import TcpClient, TcpError

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
DEFAULT_PORT = 8777

_cache: Dict[str, Any] = {"data": None, "ts": 0.0}
_cache_lock = threading.Lock()
CACHE_TTL = 1.0


def _collect(cfg: config.PrinterConfig) -> Dict[str, Any]:
    """Собирает состояние принтера. Кэш на секунду — чтобы UI не спамил принтер."""
    now = time.time()
    with _cache_lock:
        if _cache["data"] and now - _cache["ts"] < CACHE_TTL:
            return _cache["data"]

    data: Dict[str, Any] = {
        "ok": False,
        "host": cfg.host,
        "camera": camera.available(cfg.host, cfg.camera_port, 0.6),
        "timestamp": now,
    }
    try:
        with TcpClient(cfg.host, cfg.tcp_port, cfg.timeout) as client:
            info = client.firmware_info()
            status = client.machine_status()
            temps = client.temperatures()
            progress = client.job_progress()
            files = client.list_files()
        data.update(
            ok=True,
            model=info.get("Machine Type", ""),
            name=info.get("Machine Name", ""),
            firmware=info.get("Firmware", ""),
            serial=info.get("SN", ""),
            state=status.get("MachineStatus", ""),
            led=status.get("LED", ""),
            current_file=status.get("CurrentFile", ""),
            nozzle=temps.get("nozzle"),
            bed=temps.get("bed"),
            progress=progress,
            files=[f.path for f in files],
        )
    except (TcpError, OSError) as exc:
        data["error"] = str(exc)

    with _cache_lock:
        _cache["data"] = data
        _cache["ts"] = now
    return data


class Handler(BaseHTTPRequestHandler):
    cfg: config.PrinterConfig = config.load()

    server_version = "ffpanel/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:  # тише в консоли
        return

    # --- ответы ------------------------------------------------------------

    def _json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path: Path, ctype: str) -> None:
        try:
            body = path.read_bytes()
        except OSError:
            self._json({"error": "not found"}, 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # --- маршруты ----------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 — имя задано базовым классом
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._file(WEB_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path == "/app.js":
            self._file(WEB_DIR / "app.js", "application/javascript; charset=utf-8")
            return
        if path == "/style.css":
            self._file(WEB_DIR / "style.css", "text/css; charset=utf-8")
            return
        if path == "/api/status":
            self._json(_collect(self.cfg))
            return
        if path == "/api/snapshot":
            try:
                frame = camera.grab_frame(self.cfg.host, self.cfg.camera_port)
            except camera.CameraError as exc:
                self._json({"error": str(exc)}, 503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(frame)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(frame)
            return
        self._json({"error": "unknown endpoint"}, 404)


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> None:
    Handler.cfg = config.load()
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Панель: http://{host}:{port}/  (принтер {Handler.cfg.host})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
