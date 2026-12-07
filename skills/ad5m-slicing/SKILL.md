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

Результат: `output/plate_1.gcode`.

В проекте это обёрнуто: `./ffp slice model.stl -q standard -m pla -n 0.4`

## Что проверять в готовом G-code

```bash
grep -m1 "total layer number" output/plate_1.gcode
grep -m1 "estimated printing time (normal mode)" output/plate_1.gcode
grep -m1 "printer_model" output/plate_1.gcode
grep -m1 "nozzle_diameter" output/plate_1.gcode
```

Ожидаемо: `printer_model = Flashforge Adventurer 5M`, `nozzle_diameter = 0.4`.

## Практика для AD5M (базовая модель, открытая рама)

- **PLA**: сопло 215–220 °C, стол 55–60 °C, вентилятор 100 % — профиль по умолчанию.
- **PETG**: 240–250 / 75–80 °C, скорость ниже, вентилятор 30–50 %.
- **ABS/ASA**: 255–265 / 95–100 °C. Открытая рама → риск расслоения; печатать
  в защищённом от сквозняков месте, вентилятор выключен.
- **TPU**: 225–235 / 45 °C, скорость 20–30 мм/с, прямой привод это позволяет.
- Первый слой: 0.2 мм при сопле 0.4, ширина линии 0.42–0.45.
- Адгезия: штатная PEI-пластина, для мелких деталей — brim 5 мм.
- Выравнивание стола принтер делает сам перед печатью (`levelingBeforePrint`).

## Ориентация и поддержки

- Максимум нависания без поддержек ≈ 50–55° от вертикали.
- Ставить деталь так, чтобы площадь контакта со столом была максимальной.
- Для высоких узких деталей — brim, иначе оторвёт.
- Дерево поддержек (`tree/organic`) включать, если площадь нависаний > ~40 мм².

## 3D-моделирование (установлено)

- **Blender 5.3.0** — `/Applications/Blender.app`, CLI: `Blender --background --python script.py`
- **FreeCAD 26.3.0** — `/Applications/FreeCAD.app`, параметрическое CAD, экспорт STL.

Оба на arm64, работают нативно на Apple Silicon.
