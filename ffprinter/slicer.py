"""Слайсинг моделей через CLI Flash Studio Desktop (Orca-Flashforge).

Flash Studio — форк OrcaSlicer с профилями FlashForge. CLI-бинарь лежит внутри
.app и умеет резать без графического интерфейса:

    "Flash Studio" --slice 0 --outputdir out \
        --load-settings "process.json;machine.json" \
        --load-filaments "filament.json" model.stl

Две особенности CLI, проверенные на практике:

1. ``inherits`` в профиле **филамента** не разворачивается — подходят только
   самодостаточные файлы вроде ``Flashforge Generic PLA.json``. Профили вида
   ``Flashforge PLA Basic @FF AD5M 0.25 nozzle.json`` падают с ошибкой
   "unknown config type".
2. ``--load-settings`` принимает ровно один process-профиль. Второй файл того
   же типа вызывает "duplicate process config file". Поэтому переопределения
   вливаются в базовый профиль программно, а результат пишется во временный
   файл.

Отсюда — генерация пресетов в :func:`_presets`: базовый профиль качества плюс
поправки на адгезию. Это надёжнее, чем держать в репозитории неполные JSON:
шаблон без ``inherits`` и без ключей вроде ``compatible_printers`` слайсер
отвергает как "process not compatible with printer".
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_APP = Path("/Applications/Flash Studio.app")
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Температура стола для текстурированной PEI-пластины. Заводской профиль PLA
# ставит 45 °C — при такой температуре PLA к PEI не прилипает и его сносит
# соплом на первом слое. Проверено: 60 °C + браим 5 мм держат мёртво.
BED_TEMPERATURE: Dict[str, int] = {
    "pla": 60,
    "petg": 75,
    "abs": 100,
    "asa": 100,
    "tpu": 50,
}

# Браим вокруг модели. Для гибкого пластика уже, чтобы легче снимать.
BRIM_WIDTH: Dict[str, int] = {"tpu": 3}

DEFAULT_BRIM = 5
# Обдув детали включается не сразу: первые слои должны схватиться со столом.
FAN_OFF_LAYERS = 3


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


def _presets(
    process: Path,
    filament: Path,
    material: str,
    work_dir: Path,
) -> tuple[Path, Path]:
    """Собирает process- и filament-профиль с поправками на адгезию.

    Базовый process-профиль Flash Studio содержит только отличия от
    ``fdm_process_flashforge_*``, поэтому ключ ``inherits`` сохраняем — иначе
    слайсер не знает значений по умолчанию и отказывается резать.
    """
    bed = BED_TEMPERATURE.get(material, 60)
    brim = BRIM_WIDTH.get(material, DEFAULT_BRIM)

    proc_data = json.loads(process.read_text(encoding="utf-8"))
    proc_data.update(
        {
            "name": f"{proc_data.get('name', 'process')} + adhesion",
            "from": "user",
            "instantiation": "true",
            "curr_bed_type": "Textured PEI Plate",
            "first_layer_bed_temperature": str(bed),
            "bed_temperature": str(bed),
            "first_layer_speed": "20",
            "initial_layer_infill_speed": "40",
            "brim_type": "outer_only",
            "brim_width": str(brim),
            "close_fan_the_first_x_layers": str(FAN_OFF_LAYERS),
            "fan_min_speed": "30",
            "slow_down_layer_time": "10",
        }
    )
    proc_path = work_dir / "process.json"
    proc_path.write_text(json.dumps(proc_data, ensure_ascii=False), encoding="utf-8")

    fil_data = json.loads(filament.read_text(encoding="utf-8"))
    # Профиль филамента в CLI обязан быть самодостаточным: ``inherits``
    # остаётся, но переопределения ниже должны покрывать все типы пластин.
    for key in (
        "textured_plate_temp",
        "textured_plate_temp_initial_layer",
        "hot_plate_temp",
        "hot_plate_temp_initial_layer",
        "cool_plate_temp",
        "cool_plate_temp_initial_layer",
        "eng_plate_temp",
        "eng_plate_temp_initial_layer",
    ):
        fil_data[key] = [str(bed)]
    fil_data["name"] = f"{fil_data.get('name', 'filament')} {bed}C"
    fil_data["from"] = "user"
    fil_data["instantiation"] = "true"
    fil_data["close_fan_the_first_x_layers"] = [str(FAN_OFF_LAYERS)]
    fil_data["fan_min_speed"] = ["30"]
    fil_path = work_dir / "filament.json"
    fil_path.write_text(json.dumps(fil_data, ensure_ascii=False), encoding="utf-8")

    return proc_path, fil_path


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
    # Слайсер всегда пишет plate_N.gcode, поэтому сравниваем время записи,
    # а не имена: повторный запуск перезаписывает тот же файл.
    before = {p: p.stat().st_mtime for p in out_path.glob("*.gcode")}

    with tempfile.TemporaryDirectory(prefix="ffp-slice-") as tmp:
        proc_path, fil_path = _presets(process, filament, material, Path(tmp))
        cmd = [
            str(binary),
            "--slice", "0",
            "--outputdir", str(out_path),
            "--load-settings", f"{proc_path};{machine}",
            "--load-filaments", str(fil_path),
            str(model_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

    created = [
        p for p in out_path.glob("*.gcode")
        if p not in before or p.stat().st_mtime > before[p]
    ]
    if not created:
        detail = (proc.stdout or "") + (proc.stderr or "")
        raise SliceError(f"слайсинг не дал результата:\n{detail.strip()[-800:]}")

    gcode = max(created, key=lambda p: p.stat().st_mtime)
    meta = _parse_header(gcode)

    # Слайсер пишет безличное plate_1.gcode и перезаписывает его при каждом
    # запуске. Сохраняем результат под именем модели, чтобы G-code не терялся
    # и имя файла на принтере было понятным.
    named = out_path / f"{model_path.stem}.gcode"
    if named.resolve() != gcode.resolve():
        shutil.copyfile(gcode, named)
        gcode = named

    return SliceResult(
        gcode=gcode,
        layers=int(meta.get("layers", 0) or 0),
        estimated_time=meta.get("time", ""),
        filament_used_g=meta.get("grams", ""),
        printer_model=meta.get("printer", ""),
    )
