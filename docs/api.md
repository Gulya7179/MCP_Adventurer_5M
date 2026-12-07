# Карта API и кодов

## TCP 8899 — что реально проверено

| Команда | Вызов в коде | Проверено |
|---|---|---|
| `M601 S1` | `TcpClient.open_session()` | ✅ `Control Success V2.1.` |
| `M602` | `TcpClient.close()` | ✅ |
| `M115` | `firmware_info()` | ✅ модель, fw, SN, MAC |
| `M119` | `machine_status()` | ✅ состояние, LED, текущий файл |
| `M105` | `temperatures()` | ✅ сопло и стол |
| `M114` | `position()` | ✅ XYZ |
| `M27` | `job_progress()` | ✅ проценты и слои |
| `M661` | `list_files()` | ✅ бинарный разбор |
| `M662 <путь>` | `file_thumbnail()` | ✅ формат, превью нет |
| `M146 r255 g255 b255 F0` | `led(True)` | ✅ |
| `M28 <размер> 0:/user/<имя>` | `upload_gcode()` | ✅ приём файла |
| `M29` | `upload_gcode()` | ✅ `Done saving file.` |
| `M23 /data/<имя>` | `start_print()` | ✅ `File selected` |
| `M24` | `start_print()` | ✅ `BUILDING_FROM_SD` |

### Загрузка файла по TCP

Загрузка и печать **не требуют LAN-only и CheckCode** — это главный вывод,
проверенный на железе. Обмен идёт в одной сессии управления:

```
~M601 S1
        → CMD M601 Received. / Control Success V2.1. / ok
~M28 56174 0:/user/cross_test.gcode
        → CMD M28 Received. / ok
<56174 байта файла — ровно столько, без префикса ~ и без экранирования>
~M29
        → CMD M29 Received. / Done saving file. / ok
~M602
```

Тонкости, на которых легко ошибиться:

- **Тело файла идёт без `~`.** Префикс нужен только текстовым командам.
  Если добавить `~` к бинарным данным, файл будет испорчен.
- **Размер в `M28` должен точно совпадать** с числом отправленных байт.
  Меньше — принтер ждёт остаток, больше — лишние байты попадут в следующую
  команду.
- **Путь `0:/user/...` — фиктивный.** Принтер сохраняет файл в `/data/`.
  Реальный путь виден в `M661` и его же нужно передавать в `M23`.
- После `M28` полезно подождать ~0.3 с, после `M29` — ~0.5 с: принтер
  обрабатывает запись на флеш и отвечает не мгновенно.

### Печать файла по TCP

```
~M23 /data/cross_test.gcode
        → CMD M23 Received. / File opened: cross_test.gcode Size: 56174
          File selected / ok
~M24
        → CMD M24 Received. / ok
~M119
        → MachineStatus: BUILDING_FROM_SD, CurrentFile: cross_test.gcode
```

`M23` принимает и `/data/...`, и `/user/...` — принтер сам находит файл.
Старт происходит сразу: нагрев, парковка и выравнивание описаны в G-code
(стартовый блок профиля машины).

### Команды, которые НЕ проверялись

`M25` пауза, `M26` стоп, `M104`/`M140` температуры, `M106`/`M107`
вентиляторы, `M17`/`M18` шаговые, `G28` парковка, `M30` удаление файла.
Реализовывать их в автоматику без явного согласия нельзя — это физические
действия. Пауза и отмена доступны через HTTP `/control`.

## HTTP 8898 — карта эндпоинтов

| Эндпоинт | Метод | Авторизация | Статус на 3.1.5 |
|---|---|---|---|
| `/detail` | POST | JSON body | отвечает `code:-2` (облачный режим) |
| `/product` | POST | JSON body | отвечает `code:-2` |
| `/gcodeList` | POST | JSON body | не проверено (нужен LAN-only) |
| `/gcodeThumb` | POST | JSON body | не проверено |
| `/printGcode` | POST | JSON body | не проверено |
| `/uploadGcode` | POST | заголовки | не проверено |
| `/control` | POST | JSON body | не проверено |
| `/checkCode` | POST | JSON body | не проверено |
| `/getThum` | GET | без | не проверено |

GET-запросы на все эндпоинты возвращают `404` — сервер принимает только POST.

HTTP API **не нужен для печати**: и загрузка, и запуск делаются по TCP 8899.
HTTP остаётся для того, чего нет в TCP: `/detail` (свободное место),
`jobCtl_cmd` (пауза/отмена), `temperatureCtl_cmd`, `printerCtl_cmd`.

## Коды ответов HTTP API

| code | message | Что делать |
|---|---|---|
| 0 | Success | всё хорошо |
| -1 | Parameters is error | проверить тело запроса |
| -2 | Lan mode error | включить LAN-only |
| 1 | SN is different | проверить `serial` в config.json |
| 1 | Access code is different | проверить CheckCode |
| 2 | Printer is Busy | принтер занят |
| 3 | File does not exist | нет такого файла в памяти |

## Управляющие команды `/control`

| `cmd` | `args` | Действие |
|---|---|---|
| `jobCtl_cmd` | `{"jobID":"", "action":"pause"\|"continue"\|"cancel"}` | пауза/продолжить/отмена |
| `temperatureCtl_cmd` | `{"rightNozzle": 210, "platform": 60}` | нагрев (`-100` = выкл, `-200` = не менять) |
| `printerCtl_cmd` | `{"speed": 120}` | скорость в % (`-200` = не менять) |
| `lightControl_cmd` | `{"status": "open"\|"close"}` | подсветка |
| `stateCtrl_cmd` | `{"action": "setClearPlatform"}` | сброс диалога отмены |
| `reName_cmd` | `{"name": "..."}` | переименовать принтер |

Внимание: `printerCtl_cmd` применяет `speed`/`chamberFan`/`coolingFan` только
при значениях ≥ 0. Не посылать `0` как «значение по умолчанию» — это выключит
вентилятор.

## Камера 8080

| URL | Результат |
|---|---|
| `/?action=stream` | `200`, `multipart/x-mixed-replace;boundary=boundarydonotcross` |
| `/?action=snapshot` | соединение открывается, данных нет (таймаут) |

Формат кадра: `--boundarydonotcross\r\nContent-Type: image/jpeg\r\nContent-Length: N\r\nX-Timestamp: ...\r\n\r\n<jpeg>`

## Поля `/detail`, которые важны

| Поле | Смысл |
|---|---|
| `status` | состояние (`ready`, `printing`, `pause`, …) |
| `printProgress` | доля 0.0–1.0, умножать на 100 |
| `estimatedTime` | остаток, секунды (обратный отсчёт) |
| `printDuration` | прошло, секунды |
| `printLayer` / `targetPrintLayer` | текущий / всего слоёв |
| `platTemp` / `platTargetTemp` | стол |
| `rightTemp` / `rightTargetTemp` | сопло |
| `remainingDiskSpace` | свободное место, КБ |
| `pid` | 35 = 5M, 36 = 5M Pro |
| `cameraStreamUrl` | URL потока, пустой если камеры нет |
| `doorStatus` | на 5M всегда `close` (датчика нет) |
| `tvoc` | на базовой 5M всегда 0 |

## Что не документировано

- **Удаление файлов.** Ни `M30`, ни HTTP-эндпоинт для 5M не описаны.
  Массовая очистка не поддерживается документированным способом.
  Файлы копятся в `/data/` — удалять через экран принтера.
- **Свободное место по TCP.** Только `remainingDiskSpace` в `/detail`
  (нужен LAN-only).
- **Общий объём памяти.** Поле в API отсутствует; вычислять как
  «занято + свободно» нельзя без размера файлов.

Придумывать команды не следует: неподтверждённая команда на этом принтере
может запустить движение или нагрев.
