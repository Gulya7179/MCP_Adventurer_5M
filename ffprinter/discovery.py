"""Обнаружение принтера в локальной сети.

Два независимых способа:
1. UDP-broadcast на 48899 с ``~M115`` — принтер отвечает строкой с IP/моделью.
2. Сканирование подсети с проверкой открытых портов 8898/8899/8080.
"""

from __future__ import annotations

import concurrent.futures
import ipaddress
import socket
import subprocess
import sys
from dataclasses import dataclass
from typing import List, Optional

DISCOVERY_PORT = 48899
DISCOVERY_PAYLOAD = b"~M115"
PRINTER_PORTS = (8899, 8898, 8080)


@dataclass
class DiscoveredPrinter:
    ip: str
    model: str = ""
    serial: str = ""
    firmware: str = ""
    name: str = ""
    open_ports: tuple = ()

    def __str__(self) -> str:
        ports = ",".join(str(p) for p in self.open_ports) or "-"
        return (
            f"{self.ip:<15} {self.model or 'неизвестная модель':<28} "
            f"fw={self.firmware or '?':<8} sn={self.serial or '?':<16} порты={ports}"
        )


def _parse_m115(text: str) -> dict:
    info = {}
    for line in text.splitlines():
        if ":" in line and not line.startswith("CMD"):
            key, _, value = line.partition(":")
            info[key.strip()] = value.strip()
    return info


def udp_discover(timeout: float = 3.0, target: str = "255.255.255.255") -> List[DiscoveredPrinter]:
    """Broadcast-обнаружение через UDP 48899."""
    found: dict = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)
    try:
        sock.sendto(DISCOVERY_PAYLOAD, (target, DISCOVERY_PORT))
        deadline = None
        import time as _time

        deadline = _time.time() + timeout
        while _time.time() < deadline:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                break
            info = _parse_m115(data.decode("utf-8", "replace"))
            if not info:
                continue
            found[addr[0]] = DiscoveredPrinter(
                ip=addr[0],
                model=info.get("Machine Type", ""),
                serial=info.get("SN", ""),
                firmware=info.get("Firmware", ""),
                name=info.get("Machine Name", ""),
            )
    finally:
        sock.close()
    return list(found.values())


def local_network() -> Optional[ipaddress.IPv4Network]:
    """Определяет активную подсеть по адресу исходящего интерфейса."""
    try:
        out = subprocess.run(
            ["route", "-n", "get", "default"],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    iface = None
    for line in out.splitlines():
        if "interface:" in line:
            iface = line.split(":", 1)[1].strip()
            break
    if not iface:
        return None
    try:
        addr_out = subprocess.run(
            ["ipconfig", "getifaddr", iface], capture_output=True, text=True, timeout=5
        ).stdout.strip()
        mask_out = subprocess.run(
            ["ipconfig", "getoption", iface, "subnet_mask"],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if not addr_out or not mask_out:
        return None
    return ipaddress.IPv4Network(f"{addr_out}/{mask_out}", strict=False)


def _port_open(ip: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def _probe_host(ip: str, timeout: float = 0.4) -> Optional[DiscoveredPrinter]:
    open_ports = tuple(p for p in PRINTER_PORTS if _port_open(ip, p, timeout))
    if not open_ports:
        return None
    printer = DiscoveredPrinter(ip=ip, open_ports=open_ports)
    try:
        with socket.create_connection((ip, 8899), timeout=2.0) as sock:
            sock.settimeout(2.0)
            sock.sendall(b"~M115\n")
            buf = b""
            while b"ok" not in buf:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buf += chunk
            info = _parse_m115(buf.decode("utf-8", "replace"))
        printer.model = info.get("Machine Type", "")
        printer.serial = info.get("SN", "")
        printer.firmware = info.get("Firmware", "")
        printer.name = info.get("Machine Name", "")
    except OSError:
        pass
    return printer


def scan(network: Optional[ipaddress.IPv4Network] = None, workers: int = 128) -> List[DiscoveredPrinter]:
    """Сканирует подсеть на предмет устройств с портами принтера."""
    net = network or local_network()
    if net is None:
        return []
    hosts = [str(h) for h in net.hosts()]
    results: List[DiscoveredPrinter] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_probe_host, ip): ip for ip in hosts}
        for future in concurrent.futures.as_completed(futures):
            try:
                printer = future.result()
            except Exception:  # noqa: BLE001 — сканирование не должно падать
                continue
            if printer:
                results.append(printer)
    return sorted(results, key=lambda p: ipaddress.IPv4Address(p.ip))


def main() -> int:
    print("== UDP-broadcast 48899 ==")
    udp = udp_discover()
    if udp:
        for p in udp:
            print("  ", p)
    else:
        print("   ответов нет (broadcast может блокироваться Wi-Fi точкой доступа)")

    net = local_network()
    print(f"\n== Сканирование подсети {net} ==" if net else "\n== Подсеть не определена ==")
    found = scan(net)
    if not found:
        print("   принтер не найден")
        return 1
    for p in found:
        print("  ", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
