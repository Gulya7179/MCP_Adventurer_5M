"""Клиент текстового TCP-протокола FlashForge (порт 8899).

Протокол: команды отправляются как ``~<CODE>\\n``, ответ — текстовые строки,
завершающиеся ``ok``. Для управления нужна сессия: ``~M601 S1`` в начале и
``~M602`` в конце. Список файлов (M661) приходит бинарным блоком *после* ``ok``.
"""

from __future__ import annotations

import re
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

SESSION_OPEN = "M601 S1"
SESSION_CLOSE = "M602"

M661_HEADER = b"D\xaa\xaaD"
FILE_MAGIC = b"\xa3\xa3"


class TcpError(RuntimeError):
    """Ошибка обмена по TCP-протоколу."""


@dataclass
class TcpResponse:
    command: str
    text: str
    raw: bytes = b""

    @property
    def ok(self) -> bool:
        return re.search(r"^ok\r?$", self.text, re.MULTILINE) is not None

    def lines(self) -> List[str]:
        return [ln.strip() for ln in self.text.splitlines() if ln.strip()]

    def first_error(self) -> Optional[str]:
        for line in self.lines():
            if "fail" in line.lower() or "error" in line.lower():
                return line
        return None


@dataclass
class PrinterFile:
    path: str

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]


class TcpClient:
    """Одна сессия управления принтером."""

    def __init__(self, host: str, port: int = 8899, timeout: float = 5.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: Optional[socket.socket] = None
        self._session_open = False

    # --- служебное ---------------------------------------------------------

    def connect(self) -> None:
        if self._sock is not None:
            return
        self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self._sock.settimeout(self.timeout)

    def close(self) -> None:
        if self._sock is None:
            return
        if self._session_open:
            try:
                self._send(SESSION_CLOSE)
            except OSError:
                pass
            self._session_open = False
        try:
            self._sock.close()
        finally:
            self._sock = None

    def __enter__(self) -> "TcpClient":
        self.connect()
        self.open_session()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    # --- низкий уровень ----------------------------------------------------

    def _send(self, command: str) -> None:
        if self._sock is None:
            raise TcpError("соединение не открыто")
        self._sock.sendall(f"~{command}\n".encode())

    def _recv_until_ok(self, quiet: float = 0.25, limit: float = 10.0) -> bytes:
        """Читает данные до строки ``ok`` плюс небольшой «хвост» после неё."""
        assert self._sock is not None
        buf = b""
        deadline = time.time() + limit
        while time.time() < deadline:
            try:
                chunk = self._sock.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
            if re.search(rb"^ok\r?$", buf, re.MULTILINE):
                # M661 присылает бинарный блок уже после ok — дочитываем его.
                tail_deadline = time.time() + quiet
                self._sock.settimeout(quiet)
                try:
                    while time.time() < tail_deadline:
                        tail = self._sock.recv(65536)
                        if not tail:
                            break
                        buf += tail
                except socket.timeout:
                    pass
                finally:
                    self._sock.settimeout(self.timeout)
                break
        return buf

    def execute(self, command: str, wait: float = 0.0) -> TcpResponse:
        self.connect()
        self._send(command)
        if wait:
            time.sleep(wait)
        raw = self._recv_until_ok()
        return TcpResponse(command=command, text=raw.decode("utf-8", "replace"), raw=raw)

    # --- сессия ------------------------------------------------------------

    def open_session(self) -> TcpResponse:
        resp = self.execute(SESSION_OPEN)
        if "Control Success" not in resp.text:
            raise TcpError(f"не удалось получить управление: {resp.text.strip()}")
        self._session_open = True
        return resp

    # --- статус ------------------------------------------------------------

    def firmware_info(self) -> dict:
        resp = self.execute("M115")
        info: dict = {}
        for line in resp.lines():
            if ":" in line and not line.startswith("CMD"):
                key, _, value = line.partition(":")
                info[key.strip()] = value.strip()
        return info

    def machine_status(self) -> dict:
        resp = self.execute("M119")
        data: dict = {}
        for line in resp.lines():
            if ":" not in line or line.startswith("CMD"):
                continue
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip()
        return data

    def temperatures(self) -> dict:
        """Возвращает {'nozzle': (current, target), 'bed': (current, target)}."""
        resp = self.execute("M105")
        result: dict = {}
        for line in resp.lines():
            if not line.startswith("T0:"):
                continue
            for token in line.split():
                if token.startswith("T0:"):
                    cur, _, tgt = token[3:].partition("/")
                    result["nozzle"] = (float(cur), float(tgt))
                elif token.startswith("B:"):
                    cur, _, tgt = token[2:].partition("/")
                    result["bed"] = (float(cur), float(tgt))
        return result

    def position(self) -> dict:
        resp = self.execute("M114")
        pos: dict = {}
        for line in resp.lines():
            if not line.startswith("X:"):
                continue
            for token in line.split():
                key, _, value = token.partition(":")
                try:
                    pos[key.lower()] = float(value)
                except ValueError:
                    pos[key.lower()] = value
        return pos

    def job_progress(self) -> dict:
        """M27: прогресс текущего задания. ``byte`` — проценты 0..100."""
        resp = self.execute("M27")
        progress: dict = {"percent": 0.0, "layer": 0, "total_layers": 0}
        for line in resp.lines():
            if line.startswith("SD printing byte"):
                value = line.split()[-1]
                cur, _, total = value.partition("/")
                try:
                    progress["percent"] = float(cur) / float(total) * 100 if total else 0.0
                except (ValueError, ZeroDivisionError):
                    pass
            elif line.startswith("Layer:"):
                cur, _, total = line.split()[1].partition("/")
                try:
                    progress["layer"] = int(cur)
                    progress["total_layers"] = int(total)
                except ValueError:
                    pass
        return progress

    # --- файлы -------------------------------------------------------------

    def list_files(self) -> List[PrinterFile]:
        """M661: список файлов. Данные приходят после ``ok`` в бинарном виде."""
        resp = self.execute("M661", wait=0.6)
        return parse_m661(resp.raw)

    def file_thumbnail(self, path: str) -> Optional[bytes]:
        """M662: PNG-превью файла (собственный заголовок 0xa2a22a2a)."""
        resp = self.execute(f"M662 {path}", wait=0.6)
        return extract_png(resp.raw)

    # --- загрузка и печать -------------------------------------------------

    def upload_gcode(self, source: Path, remote_name: Optional[str] = None) -> str:
        """Загрузка G-code по TCP: ``M28`` → raw-байты → ``M29``.

        Работает без LAN-only и CheckCode, в отличие от HTTP /uploadGcode.
        Путь в команде указывается как ``0:/user/<имя>``, но принтер сохраняет
        файл в ``/data/`` — это и есть реальный путь для ``M23``.
        Возвращает путь файла на принтере.
        """
        if self._sock is None:
            raise TcpError("соединение не открыто")
        data = Path(source).read_bytes()
        name = remote_name or Path(source).name
        resp = self.execute(f"M28 {len(data)} 0:/user/{name}", wait=0.3)
        if not resp.ok:
            raise TcpError(f"M28 отклонён: {resp.text.strip()}")

        # Тело файла идёт без префикса ``~`` и без экранирования — ровно size байт.
        sent = 0
        while sent < len(data):
            chunk = data[sent : sent + 4096]
            self._sock.sendall(chunk)
            sent += len(chunk)

        resp = self.execute("M29", wait=0.5)
        if "Done saving file" not in resp.text and not resp.ok:
            raise TcpError(f"M29 отклонён: {resp.text.strip()}")
        return f"/data/{name}"

    def start_print(self, path: str) -> TcpResponse:
        """Выбор файла (``M23``) и старт печати (``M24``)."""
        if not path.startswith("/"):
            path = f"/data/{path}"
        selected = self.execute(f"M23 {path}", wait=0.3)
        if "File selected" not in selected.text:
            raise TcpError(f"M23: файл не выбран — {selected.text.strip()}")
        return self.execute("M24", wait=0.3)

    # --- безопасное управление --------------------------------------------

    def led(self, on: bool) -> TcpResponse:
        return self.execute("M146 r255 g255 b255 F0" if on else "M146 r0 g0 b0 F0")


def parse_m661(raw: bytes) -> List[PrinterFile]:
    """Разбор бинарного блока M661.

    Формат (проверено на AD5M, прошивка 3.1.5):
    ``D\\xaa\\xaaD`` + uint32 BE (число записей), далее на каждый файл
    ``::`` + ``\\xa3\\xa3`` + uint32 BE (длина пути) + путь в UTF-8.
    """
    idx = raw.find(M661_HEADER)
    if idx < 0:
        return []
    blob = raw[idx + len(M661_HEADER) :]
    if len(blob) < 4:
        return []
    count = int.from_bytes(blob[:4], "big")
    pos = 4
    files: List[PrinterFile] = []
    for _ in range(max(count, 0)):
        sep = blob.find(b"::", pos)
        if sep < 0:
            break
        pos = sep + 2
        if blob[pos : pos + 2] == FILE_MAGIC:
            pos += 2
        if len(blob) < pos + 4:
            break
        name_len = int.from_bytes(blob[pos : pos + 4], "big")
        pos += 4
        name = blob[pos : pos + name_len].decode("utf-8", "replace")
        pos += name_len
        if name:
            files.append(PrinterFile(path=name))
    if not files:
        # Резервный разбор: пути, разделённые ``::``.
        text = raw[idx:].decode("utf-8", "replace")
        for chunk in text.split("::")[1:]:
            cleaned = re.sub(r"^[\x00-\x1f\x7f-\xff]{0,8}", "", chunk).strip()
            if cleaned.startswith("/"):
                files.append(PrinterFile(path=cleaned))
    return files


def extract_png(raw: bytes) -> Optional[bytes]:
    start = raw.find(b"\x89PNG")
    if start < 0:
        return None
    end = raw.find(b"IEND", start)
    if end < 0:
        return raw[start:]
    return raw[start : end + 8]


def probe(host: str, port: int = 8899, timeout: float = 3.0) -> Tuple[bool, str]:
    """Быстрая проверка доступности TCP-порта принтера."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, "порт открыт"
    except OSError as exc:
        return False, str(exc)
