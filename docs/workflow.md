# Рабочий процесс: от модели до печати

## Схема

```
модель (.stl/.3mf/.obj)
      │  ./ffp slice
      ▼
output/plate_1.gcode
      │  ./ffp upload            (нужен LAN-only + CheckCode)
      ▼
память принтера
      │  ./ffp print             (запуск по вашей команде)
      ▼
печать → ./ffp watch / ./ffp camera
```

## 1. Модель

Положить файл в `models/`. Поддерживаются STL, 3MF, OBJ.

Создать модель можно в установленных программах:

- **Blender** — скульптинг, органика, художественные детали.
  Экспорт: `File → Export → Stl (.stl)`.
- **FreeCAD** — точные инженерные детали, параметрические модели.
  Экспорт: выделить тело → `File → Export → STL`.

Проверить модель без печати:
```bash
./ffp slice models/part.stl -q draft     # быстрый тест на 0.24 мм
```

## 2. Слайсинг

```bash
./ffp slice models/part.stl -q standard -m pla
```

| Флаг | Значение | Варианты |
|---|---|---|
| `-q` | качество | `fine` 0.12 мм · `standard` 0.20 мм · `draft` 0.24 мм |
| `-m` | материал | `pla` · `petg` · `abs` · `asa` · `tpu` |
| `-n` | сопло | `0.25` · `0.4` (штатное) · `0.6` · `0.8` |
| `-o` | папка | по умолчанию `output/` |

Результат — `output/plate_1.gcode`. В консоли печатается число слоёв,
оценка времени и модель принтера.

Проверить файл вручную:
```bash
grep -m1 "printer_model" output/plate_1.gcode       # Flashforge Adventurer 5M
grep -m1 "nozzle_diameter" output/plate_1.gcode     # 0.4
grep -m1 "estimated printing time" output/plate_1.gcode
```

## 3. Загрузка на принтер

Требуется LAN-only режим (`docs/lan-mode.md`).

```bash
./ffp upload output/plate_1.gcode
```

Файл попадает в память принтера, печать **не** начинается.
Проверить: `./ffp files`.

Одной командой «нарезать и загрузить»:
```bash
./ffp slice models/part.stl --send
```

## 4. Запуск печати

```bash
./ffp print plate_1.gcode
```

По умолчанию включено выравнивание стола (`levelingBeforePrint: true`) —
принтер сам прогреет сопло, проверит стол и начнёт печать.

Отключить выравнивание (быстрее, но риск плохого первого слоя):
```bash
./ffp print plate_1.gcode --no-leveling
```

## 5. Наблюдение

```bash
./ffp watch                  # строка состояния в терминале
./ffp camera -o out.jpg      # снимок
./ffp panel                  # веб-панель с камерой
```

`./ffp watch` обновляет строку каждые 2 секунды: состояние, температуры,
процент и номер слоя.

## 6. Управление печатью

```bash
./ffp job pause       # пауза
./ffp job continue    # продолжить
./ffp job cancel      # отмена
```

После отмены через TCP принтер может остаться в состоянии с диалогом на
экране. Через HTTP это снимается командой `stateCtrl_cmd` с
`action: setClearPlatform`; через TCP — только подтверждением на экране.

## Типовой сценарий целиком

```bash
# подготовка
./ffp status
./ffp slice models/bracket.stl -q standard -m petg

# отправка
./ffp upload output/plate_1.gcode
./ffp files

# печать (только по вашему решению)
./ffp print plate_1.gcode

# наблюдение
./ffp watch
```

## Правила

- Слайсинг и загрузка безопасны: они не греют и не двигают принтер.
- `print` и `job` меняют физическое состояние — запускать только осознанно.
- Перед печатью проверить: стол чистый, пластина PEI на месте, филамент
  заправлен, сопло нужного диаметра.
