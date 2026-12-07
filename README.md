# MCP Adventurer 5M — управление принтером с macOS

Локальное управление 3D-принтером **FlashForge Adventurer 5M** без облачных
сервисов: диагностика сети, мониторинг, камера, слайсинг, загрузка файлов,
печать и MCP-сервер для AI-агентов.

Всё работает по локальной сети. Принтер не выставляется в интернет.

---

## Быстрый старт на новом Mac

```bash
git clone https://github.com/Gulya7179/MCP_Adventurer_5M.git
cd MCP_Adventurer_5M
./setup.sh              # базовая установка
./setup.sh --with-3d    # плюс Blender и FreeCAD
```

Скрипт сам создаст окружение, скачает Node.js, поставит слайсер и проверит
связь с принтером. Дальше:

```bash
./ffp status            # состояние принтера
./ffp panel             # веб-панель → http://127.0.0.1:8777
```

Если IP принтера другой — поправить `host` в `config.json`
(или найти: `./ffp discover`).

---

## Что нужно доустановить

### Ставится автоматически через `./setup.sh`

| Компонент | Зачем | Куда |
|---|---|---|
| Python venv | библиотека и CLI | `.venv/` в проекте |
| Node.js 26.14 LTS | MCP-сервер | `.tools/` в проекте |
| Flash Studio Desktop 1.7.23 | слайсер (Orca-Flashforge) | `/Applications` |
| Blender 5.3.0 | 3D-моделирование (флаг `--with-3d`) | `/Applications` |
| FreeCAD 26.3.0 | параметрическое CAD (флаг `--with-3d`) | `/Applications` |

### Требуется вручную, один раз

| Что | Зачем | Команда / где взять |
|---|---|---|
| **Xcode Command Line Tools** | `python3`, `git`, компиляторы | `xcode-select --install` |
| **Rosetta 2** (только Apple Silicon) | Flash Studio собран под x86_64 | `softwareupdate --install-rosetta --agree-to-license` |
| **CheckCode с принтера** *(необязательно)* | только для HTTP API и `/detail` | экран принтера → Настройки → Сеть → LAN Only Mode → код из 8 символов |

Проверить, что уже есть:

```bash
xcode-select -p                    # путь к CLT
/usr/bin/pgrep -q oahd && echo "Rosetta есть"
python3 -V                         # 3.9 или новее
```

### Внешние зависимости Python

**Нет.** Библиотека `ffprinter` использует только стандартную библиотеку
(`socket`, `urllib`, `http.server`, `subprocess`). `pip install` ничего не
требует — это сделано намеренно, чтобы перенос на другой Mac был тривиальным.

### Внешние зависимости Node.js

**Нет.** MCP-сервер написан на голом Node.js (`child_process`, `readline`),
без `npm install`.

---

## Подключение принтера

### 1. Найти принтер в сети

```bash
./ffp discover
```

Сканирует подсеть, находит устройства с портами 8899/8898/8080 и опрашивает
модель. Результат — IP, модель, прошивка, серийный номер.

### 2. Записать адрес

`config.json` создаётся из `config.example.json`. Поля:

```json
{
  "host": "10.30.3.185",
  "serial": "SNMQLE9300429",
  "check_code": ""
}
```

`check_code` заполняется после включения LAN-only (см. ниже).

### 3. Включить LAN-only (необязательно)

Загрузка и печать **работают без LAN-only** — по TCP 8899. LAN-only нужен
только для HTTP API (свободное место, `/detail`, пауза/отмена через HTTP).

Если он всё-таки нужен: **Настройки → Сеть → LAN Only Mode → включить**,
записать **Check Code**. Затем:

```bash
./ffp set-code 3f9a0c1e
./ffp http-status        # должен прийти JSON с detail
```

Подробная инструкция: [`docs/lan-mode.md`](docs/lan-mode.md).

---

## Три канала связи с принтером

| Порт | Протокол | Что даёт | Когда доступен |
|---|---|---|---|
| 8899 | TCP, текст | статус, температуры, файлы, LED, **загрузка и печать**, G/M-code | всегда |
| 8898 | HTTP, JSON | REST API: `/detail`, свободное место, пауза/отмена | только LAN-only |
| 8080 | HTTP, MJPEG | камера | всегда |

Ключевой факт: **8899 работает в любом режиме**, а 8898 в облачном режиме
отвечает `{"code":-2,"message":"Lan mode error"}`.

Загрузка и печать идут по TCP и не требуют ни LAN-only, ни CheckCode:

```
M28 <размер> 0:/user/<имя>   → ok
<сырые байты файла, ровно <размер>, без префикса ~>
M29                          → Done saving file.
M23 /data/<имя>              → File selected
M24                          → BUILDING_FROM_SD
```

Принтер сохраняет файл в `/data/`, хотя в `M28` путь указан как `0:/user/`.
Именно `/data/<имя>` нужно передавать в `M23`.

---

## Камера

Три способа посмотреть, что происходит на принтере:

```bash
# 1. Веб-панель с живым обновлением
./ffp panel
open http://127.0.0.1:8777/

# 2. Снимок в файл
./ffp camera -o output/frame.jpg
open output/frame.jpg

# 3. Прямой поток в браузере
open "http://10.30.3.185:8080/?action=stream"
```

Параметры потока: MJPEG, 640×480, ~80 КБ на кадр, `boundarydonotcross`.
Эндпоинта `?action=snapshot` на прошивке 3.1.5 **нет** — снимок берётся
из потока (реализовано в `ffprinter/camera.py`).

Если кадр тёмный — включить подсветку: `./ffp light on`.

---

## Передача файла на печать

```bash
# 1. Нарезать модель (безопасно: принтер не трогается)
./ffp slice models/part.stl -q standard -m pla

# 2. Загрузить в память принтера (TCP, без LAN-only)
./ffp upload output/part.gcode

# 3. Запустить печать (по вашему решению)
./ffp print part.gcode

# 4. Смотреть
./ffp watch
```

Одной командой «нарезать + загрузить»:

```bash
./ffp slice models/part.stl --send
```

Параметры слайсинга:

| Флаг | Значение | Варианты |
|---|---|---|
| `-q` | качество | `fine` 0.12 · `standard` 0.20 · `draft` 0.24 мм |
| `-m` | материал | `pla` · `petg` · `abs` · `asa` · `tpu` |
| `-n` | сопло | `0.25` · `0.4` · `0.6` · `0.8` |
| `-o` | папка вывода | по умолчанию `output/` |

Модели кладутся в `models/`, готовый G-code появляется в `output/`.
Подробный процесс: [`docs/workflow.md`](docs/workflow.md).

### Адгезия первого слоя

Слайсер сам подмешивает поправки к профилю: стол **60 °C** вместо заводских
45 °C, браим **5 мм**, обдув детали включается только с 4-го слоя, первый
слой 20 мм/с. Это встроено в `ffprinter/slicer.py` — отдельных флагов не
требуется. Причина: на текстурированной PEI-пластине PLA при 45 °C не
липнет, и сопло сносит его на первом слое (проверено на модели-кресте).

Температуры стола по материалам: PLA 60, PETG 75, ABS/ASA 100, TPU 50.

---

## Команды

```bash
./ffp discover                    найти принтер в сети
./ffp probe                       проверить порты 8899 / 8898 / 8080
./ffp status [--json]             состояние, температуры, прогресс
./ffp http-status                 подробный статус через REST API
./ffp files                       файлы в памяти принтера
./ffp set-code <код>              сохранить CheckCode
./ffp slice model.stl [флаги]     нарезать модель
./ffp upload file.gcode           загрузить на принтер (TCP)
./ffp print file.gcode            начать печать файла с принтера (TCP)
./ffp job pause|continue|cancel   управление печатью (HTTP)
./ffp light on|off                подсветка
./ffp camera -o frame.jpg         снимок с камеры
./ffp watch [-i 2]                мониторинг в терминале
./ffp panel [--port 8777]         веб-панель
```

`upload` и `print` идут по TCP 8899 и работают без LAN-only. Если нужен
именно HTTP-путь: добавить `--http` (потребуется CheckCode).

Через `make`:

```bash
make status    make files    make camera    make panel
make discover  make test     make mcp
make slice M=models/part.stl Q=standard M2=pla
```

---

## MCP-сервер

Даёт AI-агенту 10 инструментов: `printer_status`, `printer_files`,
`printer_discover`, `printer_probe`, `printer_camera`, `printer_slice`,
`printer_upload`, `printer_print`, `printer_job`, `printer_light`.

Самопроверка:

```bash
.tools/node-v26.14.0-darwin-arm64/bin/node mcp/server.mjs --selftest
# или
make mcp
```

Подключение к клиенту (Claude Desktop, Cursor, OpenCode, Koda).
`setup.sh` генерирует готовый `mcp/mcp.json` с абсолютными путями этой папки —
достаточно скопировать из него блок `mcpServers` в конфиг клиента.

Вручную (если нужно):

```json
{
  "mcpServers": {
    "flashforge-ad5m": {
      "command": "/путь/до/MCP_Adventurer_5M/.tools/node-v26.14.0-darwin-arm64/bin/node",
      "args": ["/путь/до/MCP_Adventurer_5M/mcp/server.mjs"],
      "env": { "PRINTER_HOST": "10.30.3.185" }
    }
  }
}
```

Пути заменить на фактические после клонирования. `npm install` не нужен.
Шаблон без путей — `mcp/mcp.example.json`.

---

## Структура

```
MCP_Adventurer_5M/
├── setup.sh             установка на новом Mac
├── panel.sh             запуск веб-панели
├── Makefile             короткие команды
├── ffp                  CLI (главная точка входа)
├── config.example.json  шаблон конфигурации
├── ffprinter/           Python-библиотека, только stdlib
│   ├── config.py        конфигурация
│   ├── tcp.py           протокол 8899, разбор бинарного M661
│   ├── http_api.py      REST API 8898
│   ├── camera.py        MJPEG 8080
│   ├── discovery.py     поиск принтера
│   ├── slicer.py        обёртка Flash Studio CLI
│   └── panel.py         веб-панель
├── web/                 интерфейс панели (без сборки)
├── mcp/                 MCP-сервер + шаблон конфига
│   ├── server.mjs       10 инструментов, без npm-зависимостей
│   └── mcp.example.json шаблон (mcp.json генерирует setup.sh)
├── skills/              навыки для агентов
│   ├── ad5m-control/    управление принтером
│   └── ad5m-slicing/    слайсинг и материалы
├── docs/                документация
│   ├── printer.md       параметры и протоколы
│   ├── api.md           карта API и кодов
│   ├── lan-mode.md      включение LAN-only
│   ├── workflow.md      модель → печать
│   ├── troubleshooting.md  типовые проблемы
│   └── upstream/        документация сообщества
├── models/              исходные модели
└── output/              G-code и снимки
```

---

## Перенос на другой компьютер

1. `git clone` репозитория.
2. `./setup.sh --with-3d` — окружение и программы.
3. При необходимости поправить `host` в `config.json` (`./ffp discover`).
4. `./ffp set-code <код>` — если CheckCode отличается.
5. Проверить: `make test`.

`config.json` в репозиторий не попадает: у каждой машины и принтера он свой.
Всё остальное переносится как есть — внешних зависимостей нет.

---

## Ограничения, проверенные на железе

- **Удаление файлов** не документировано ни в TCP, ни в HTTP API для 5M.
  Массовая очистка недоступна программно — удалять через экран принтера.
- **Свободное место** доступно только как `remainingDiskSpace` в `/detail`,
  то есть после включения LAN-only.
- **Список файлов** (M661) приходит бинарным блоком *после* `ok`:
  `D\xaa\xaaD` + uint32 BE (кол-во) + на каждый файл `::` `\xa3\xa3` +
  uint32 BE (длина) + путь. Разбор — `ffprinter/tcp.py:parse_m661`.
- **CLI слайсера** не разворачивает `inherits` в профилях филамента.
  Работают только самодостаточные профили (`Flashforge Generic PLA.json`).
  Рабочие имена зафиксированы в `ffprinter/slicer.py`.

---

## Безопасность

- Панель слушает только `127.0.0.1` — с других устройств недоступна.
- Доступ к принтеру из интернета не открывается.
- Прошивка не обновляется, заводские настройки не сбрасываются.
- Нагрев, движение и печать запускаются только явной командой.
- Файлы не удаляются автоматически.
- `config.json` с CheckCode исключён из git.

---

## Документация

| Файл | Содержание |
|---|---|
| [`docs/printer.md`](docs/printer.md) | параметры, порты, протоколы, состояния |
| [`docs/api.md`](docs/api.md) | карта эндпоинтов, M-коды, коды ошибок |
| [`docs/lan-mode.md`](docs/lan-mode.md) | LAN-only и CheckCode по шагам |
| [`docs/workflow.md`](docs/workflow.md) | модель → слайсинг → загрузка → печать |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | типовые проблемы и решения |

---

## Лицензия и происхождение

Проект собрал локальные знания о конкретном принтере (AD5M, прошивка 3.1.5).
Документация протоколов в `docs/upstream/` — из открытого сообщества
[Parallel-7/flashforge-api-docs](https://gitlab.com/parallel-7/flashforge-api-docs)
(unofficial, не связан с FlashForge).

Flash Studio Desktop — собственность Zhejiang Flashforge 3D Technology.
Blender — GPL. FreeCAD — LGPL.
