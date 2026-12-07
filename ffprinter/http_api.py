"""Клиент HTTP REST API FlashForge (порт 8898).

Все запросы — POST с JSON-телом ``serialNumber`` + ``checkCode``.
HTTP-статус всегда 200; реальный результат в поле ``code``.
"""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

LAN_MODE_ERROR = -2
CODE_OK = 0


class HttpApiError(RuntimeError):
    """Ошибка HTTP API принтера."""


@dataclass
class ApiResult:
    code: int
    message: str
    payload: Dict[str, Any]

    @property
    def ok(self) -> bool:
        return self.code == CODE_OK

    @property
    def lan_mode_blocked(self) -> bool:
        return self.code == LAN_MODE_ERROR


class HttpClient:
    def __init__(
        self,
        host: str,
        serial: str,
        check_code: str,
        port: int = 8898,
        timeout: float = 8.0,
    ) -> None:
        self.host = host
        self.serial = serial
        self.check_code = check_code
        self.port = port
        self.timeout = timeout

    @property
    def base(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def configured(self) -> bool:
        return bool(self.check_code)

    # --- низкий уровень ----------------------------------------------------

    def _post(self, endpoint: str, body: Dict[str, Any]) -> ApiResult:
        data = json.dumps(body).encode()
        req = urllib.request.Request(
            f"{self.base}{endpoint}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.URLError as exc:
            raise HttpApiError(f"нет связи с {self.base}{endpoint}: {exc}") from exc
        if not raw:
            raise HttpApiError(f"пустой ответ от {endpoint}")
        parsed = json.loads(raw.decode("utf-8", "replace"))
        return ApiResult(
            code=parsed.get("code", -1),
            message=parsed.get("message", ""),
            payload=parsed,
        )

    def _auth_body(self) -> Dict[str, Any]:
        return {"serialNumber": self.serial, "checkCode": self.check_code}

    # --- эндпоинты ---------------------------------------------------------

    def detail(self) -> ApiResult:
        return self._post("/detail", self._auth_body())

    def product(self) -> ApiResult:
        return self._post("/product", self._auth_body())

    def gcode_list(self) -> ApiResult:
        return self._post("/gcodeList", self._auth_body())

    def check_code_valid(self) -> ApiResult:
        return self._post("/checkCode", self._auth_body())

    def control(self, cmd: str, **args: Any) -> ApiResult:
        body = self._auth_body()
        body["payload"] = {"cmd": cmd, "args": args}
        return self._post("/control", body)

    def print_gcode(self, file_name: str, leveling: bool = True) -> ApiResult:
        body = self._auth_body()
        body["fileName"] = file_name
        body["levelingBeforePrint"] = leveling
        return self._post("/printGcode", body)

    def gcode_thumb(self, file_name: str) -> ApiResult:
        body = self._auth_body()
        body["fileName"] = file_name
        return self._post("/gcodeThumb", body)

    def upload_gcode(
        self,
        path: str | Path,
        print_now: bool = False,
        leveling: bool = True,
    ) -> ApiResult:
        """Загрузка файла: multipart/form-data, авторизация в заголовках."""
        file_path = Path(path)
        if not file_path.is_file():
            raise HttpApiError(f"файл не найден: {file_path}")
        size = file_path.stat().st_size
        boundary = "----KodaPrinterBoundary7d91f3"
        ctype = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"

        head = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="gcodeFile"; filename="{file_path.name}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode()
        tail = f"\r\n--{boundary}--\r\n".encode()

        with file_path.open("rb") as fh:
            payload = fh.read()

        body = head + payload + tail
        req = urllib.request.Request(
            f"{self.base}/uploadGcode",
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "serialNumber": self.serial,
                "checkCode": self.check_code,
                "fileSize": str(size),
                "printNow": "true" if print_now else "false",
                "levelingBeforePrint": "true" if leveling else "false",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=max(self.timeout, 120)) as resp:
                raw = resp.read()
        except urllib.error.URLError as exc:
            raise HttpApiError(f"ошибка загрузки: {exc}") from exc
        parsed = json.loads(raw.decode("utf-8", "replace")) if raw else {}
        return ApiResult(
            code=parsed.get("code", -1),
            message=parsed.get("message", ""),
            payload=parsed,
        )


def availability(host: str, port: int = 8898, timeout: float = 3.0) -> bool:
    import socket

    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False
