---
name: ad5m-slicing
description: Подготовка моделей к печати на FlashForge Adventurer 5M — выбор профилей Flash Studio, качество, материал, ориентация, проверка G-code. Использовать при слайсинге STL/3MF/OBJ, выборе настроек печати, диагностике неудачных профилей и проверке готового G-code.
---

# Слайсинг для AD5M

## CLI Flash Studio

Бинарь: `/Applications/Flash Studio.app/Contents/MacOS/Flash Studio`
Внутри — Orca-Flashforge 2.4.2 (форк OrcaSlicer). Работает headless.

Профили: `/Applications/Flash Studio.app/Contents/Resources/profiles/Flashforge/`

## Проверенные рабочие профили

| Роль | Файл |
|---|---|
| Машина 0.4 | `machine/Flashforge Adventurer 5M 0.4 Nozzle.json` |
| Качество fine | `process/0.12mm Fine @Flashforge AD5M 0.4 Nozzle.json` |
| Качество standard | `process/0.20mm Standard @Flashforge AD5M 0.4 Nozzle.json` |
| Качество draft | `process/0.24mm Draft @Flashforge AD5M 0.4 Nozzle.json` |
| PLA | `filament/Flashforge Generic PLA.json` |
| PETG | `filament/Flashforge Generic PETG.json` |

### Важный подводный камень

CLI **не разворачивает** поле `inherits` в профилях филамента. Профили вида
`Flashforge PLA Basic @FF AD5M 0.25 nozzle.json` падают с
`unknown config type of file … in load-settings`. Использовать только
самодостаточные профили (`Flashforge Generic PLA.json`), либо собирать
развёрнутый JSON заранее.

## Команда

```bash
"/Applications/Flash Studio.app/Contents/MacOS/Flash Studio" \
  --slice 0 \
  --outputdir "$PWD/output" \
  --load-settings "<process.json>;<machine.json>" \
  --load-filaments "<filament.json>" \
  model.stl
```

Результат: `output/plate_1.gcode` (проект сразу копирует его в
`output/<имя_модели>.gcode`).

В проекте это обёрнуто: `./ffp slice model.stl -q standard -m pla -n 0.4`

## Обязательные поправки на адгезию

Заводской профиль PLA ставит стол **45 °C** — на текстурированной PEI-пластине
этого мало, PLA не схватывается и сопло сносит его на первом слое (проверено
на модели-кресте: модель прилипла к соплу). Поэтому `ffprinter/slicer.py`
вливает в профиль свои значения:

| Параметр | Заводское | В проекте |
|---|---|---|
| Температура стола (PLA) | 45 °C | **60 °C** |
| Браим | нет | **5 мм** (`outer_only`) |
| Обдув детали | со 2-го слоя, 100 % | **с 4-го слоя**, от 30 % |
| Первый слой | 30 мм/с | **20 мм/с** |

Температуры стола по материалам: PLA 60, PETG 75, ABS/ASA 100, TPU 50
(TPU — браим 3 мм).

### Как это устроено

`--load-settings` принимает **ровно один** process-профиль: второй файл того же
типа даёт `duplicate process config file`. Поэтому библиотека читает базовый
профиль качества, обновляет ключи через `dict.update()` и пишет результат во
временный JSON, сохраняя `inherits` (иначе слайсер не знает значений по
умолчанию). Неполные профили без `compatible_printers` отвергаются как
`process not compatible with printer`.

Температуру стола задаёт профиль **филамента**, а не process: правки только
в process-профиле игнорируются, в G-code остаётся `M190 S45`. Поэтому
`textured_plate_temp`, `hot_plate_temp` и остальные типы пластин
перезаписываются в профиле филамента тоже.

## Что проверять в готовом G-code

```bash
grep -m1 "total layer number" output/part.gcode
grep -m1 "estimated printing time (normal mode)" output/part.gcode
grep -m1 "printer_model" output/part.gcode
grep -m1 "nozzle_diameter" output/part.gcode
grep -m1 "first_layer_bed_temperature" output/part.gcode   # 60 для PLA
grep -m1 "brim_width" output/part.gcode                    # 5
grep -m1 "M190" output/part.gcode                          # M190 S60
```

Ожидаемо: `printer_model = Flashforge Adventurer 5M`, `nozzle_diameter = 0.4`.

## Практика для AD5M (базовая модель, открытая рама)

- **PLA**: сопло 215–220 °C, стол 60 °C, вентилятор 100 % со 4-го слоя.
- **PETG**: 240–250 / 75 °C, скорость ниже, вентилятор 30–50 %.
- **ABS/ASA**: 255–265 / 95–100 °C. Открытая рама → риск расслоения; печатать
  в защищённом от сквозняков месте, вентилятор выключен.
- **TPU**: 225–235 / 50 °C, скорость 20–30 мм/с, прямой привод это позволяет.
- Первый слой: 0.2 мм при сопле 0.4, ширина линии 0.42–0.45.
- Адгезия: штатная PEI-пластина, браим 5 мм (проект ставит его сам).
- Выравнивание стола выполняет стартовый G-code профиля машины
  (`M190`, `M109`, прогревочные проходы).

## Центр стола

У AD5M центр стола — координаты **(0, 0)**, а не (110, 110). Область печати
задана от −110 до +110. Если модель построена в (110, 110), слайсер всё равно
перенесёт её в центр, и в G-code появятся отрицательные координаты — это норма,
а не ошибка.

## Ориентация и поддержки

- Максимум нависания без поддержек ≈ 50–55° от вертикали.
- Ставить деталь так, чтобы площадь контакта со столом была максимальной.
- Для высоких узких деталей — brim, иначе оторвёт.
- Дерево поддержек (`tree/organic`) включать, если площадь нависаний > ~40 мм².

## 3D-моделирование (установлено)

- **Blender 5.3.0** — `/Applications/Blender.app`, CLI: `Blender --background --python script.py`
- **FreeCAD 26.3.0** — `/Applications/FreeCAD.app`, параметрическое CAD, экспорт STL.

Оба на arm64, работают нативно на Apple Silicon.
