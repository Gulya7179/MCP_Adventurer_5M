"""Слайсинг моделей через CLI Flash Studio Desktop (Orca-Flashforge).

Flash Studio — форк OrcaSlicer с профилями FlashForge. CLI-бинарь лежит внутри
.app и умеет резать без графического интерфейса:

    "Flash Studio" --slice 0 --outputdir out \
        --load-settings "process.json;machine.json" \
        --load-filaments "filament.json" model.stl

Важно: CLI не разворачивает ``inherits`` в профилях филамента, поэтому
подходят только «самодостаточные» профили (например Flashforge Generic PLA.json).
Профили вида ``Flashforge PLA Basic @FF AD5M 0.25 nozzle.json`` падают с
ошибкой "unknown config type". Список рабочих профилей — в PROFILES ниже.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_APP = Path("/Applications/Flash Studio.app")
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class SliceError(RuntimeError):
    """Ошибка слайсинга."""


@dataclass
class SliceResult:
    gcode: Path
    layers: int
    estimated_time: str
    filament_used_g: str
    printer_model: str


def find_binary(app: str | Path = DEFAULT_APP) -> Optional[Path]:
    candidate = Path(app) / "Contents" / "MacOS" / "Flash Studio"
    return candidate if candidate.is_file() else None


def profiles_dir(app: str | Path = DEFAULT_APP) -> Path:
    return Path(app) / "Contents" / "Resources" / "profiles" / "Flashforge"


# Профили, проверенные на практике (CLI принимает их без разворачивания inherits).
PROFILES: Dict[str, Dict[str, str]] = {
    "quality": {
        "fine": "0.12mm Fine @Flashforge AD5M 0.4 Nozzle.json",
        "standard": "0.20mm Standard @Flashforge AD5M 0.4 Nozzle.json",
        "draft": "0.24mm Draft @Flashforge AD5M 0.4 Nozzle.json",
    },
    "machine": {
        "0.4": "Flashforge Adventurer 5M 0.4 Nozzle.json",
        "0.25": "Flashforge Adventurer 5M 0.25 Nozzle.json",
        "0.6": "Flashforge Adventurer 5M 0.6 Nozzle.json",
        "0.8": "Flashforge Adventurer 5M 0.8 Nozzle.json",
    },
    "material": {
        "pla": "Flashforge Generic PLA.json",
        "petg": "Flashforge Generic PETG.json",
        "abs": "Flashforge Generic ABS.json",
        "asa": "Flashforge Generic ASA.json",
        "tpu": "Flashforge Generic TPU.json",
    },
}


def available_profiles(app: str | Path = DEFAULT_APP) -> Dict[str, List[str]]:
    base = profiles_dir(app)
    result: Dict[str, List[str]] = {}
    for kind in ("machine", "process", "filament"):
        folder = base / kind
        if folder.is_dir():
            result[kind] = sorted(p.name for p in folder.glob("*.json"))
        else:
            result[kind] = []
    return result


def _parse_header(gcode: Path) -> Dict[str, str]:
    """Метаданные лежат в заголовке и в CONFIG_BLOCK, поэтому читаем оба блока."""
    meta: Dict[str, str] = {}
    with gcode.open("r", encoding="utf-8", errors="replace") as fh:
        for _ in range(3000):
            line = fh.readline()
            if not line:
                break
            line = line.strip()
            if line.startswith("; total layer number:"):
                meta["layers"] = line.split(":", 1)[1].strip()
            elif line.startswith("; estimated printing time (normal mode)"):
                meta["time"] = line.split("=", 1)[1].strip()
            elif line.startswith("; total filament used [g]"):
                meta["grams"] = line.split("=", 1)[1].strip()
            elif line.startswith("; printer_model ="):
                meta["printer"] = line.split("=", 1)[1].strip()
            elif line.startswith("; CONFIG_BLOCK_END"):
                break
    return meta


def slice_model(
    model: str | Path,
    out_dir: str | Path = PROJECT_ROOT / "output",
    quality: str = "standard",
    material: str = "pla",
    nozzle: str = "0.4",
    app: str | Path = DEFAULT_APP,
    timeout: int = 600,
) -> SliceResult:
    binary = find_binary(app)
    if binary is None:
        raise SliceError(f"Flash Studio не найден: {app}")
    model_path = Path(model).resolve()
    if not model_path.is_file():
        raise SliceError(f"модель не найдена: {model_path}")

    base = profiles_dir(app)
    try:
        process = base / "process" / PROFILES["quality"][quality]
        machine = base / "machine" / PROFILES["machine"][nozzle]
        filament = base / "filament" / PROFILES["material"][material]
    except KeyError as exc:
        raise SliceError(f"неизвестный профиль: {exc}") from exc

    for path in (process, machine, filament):
        if not path.is_file():
            raise SliceError(f"профиль отсутствует: {path}")

    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)
    before = {p.name for p in out_path.glob("*.gcode")}

    cmd = [
        str(binary),
        "--slice", "0",
        "--outputdir", str(out_path),
        "--load-settings", f"{process};{machine}",
        "--load-filaments", str(filament),
        str(model_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    created = [p for p in out_path.glob("*.gcode") if p.name not in before]
    if not created:
        detail = (proc.stdout or "") + (proc.stderr or "")
        raise SliceError(f"слайсинг не дал результата:\n{detail.strip()[-800:]}")

    gcode = max(created, key=lambda p: p.stat().st_mtime)
    meta = _parse_header(gcode)
    return SliceResult(
        gcode=gcode,
        layers=int(meta.get("layers", 0) or 0),
        estimated_time=meta.get("time", ""),
        filament_used_g=meta.get("grams", ""),
        printer_model=meta.get("printer", ""),
    )
