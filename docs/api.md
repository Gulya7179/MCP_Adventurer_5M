# Карта API и кодов

## TCP 8899 — что реально проверено

| Команда | Вызов в коде | Проверено |
|---|---|---|
| `M601 S1` | `TcpClient.open_session()` | ✅ `Control Success V2.1.` |
| `M602` | `TcpClient.close()` | ✅ |
| `M115` | `firmware_info()` | ✅ модель, fw, SN, MAC |
| `M119` | `machine_status()` | ✅ состояние, LED |
| `M105` | `temperatures()` | ✅ сопло и стол |
| `M114` | `position()` | ✅ XYZ |
| `M27` | `job_progress()` | ✅ проценты и слои |
| `M661` | `list_files()` | ✅ бинарный разбор |
| `M662 <путь>` | `file_thumbnail()` | ✅ формат, превью нет |
| `M146 r255 g255 b255 F0` | `led(True)` | ✅ |

### Команды, которые НЕ проверялись (требуют движения/нагрева)

`M23` выбор файла, `M24` старт, `M25` пауза, `M26` стоп, `M104`/`M140`
температуры, `M106`/`M107` вентиляторы, `M17`/`M18` шаговые, `G28` парковка.
Реализовывать их в автоматику без явного согласия нельзя — это физические
действия.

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
- **Свободное место по TCP.** Только `remainingDiskSpace` в `/detail`.
- **Общий объём памяти.** Поле в API отсутствует; вычислять как
  «занято + свободно» нельзя без размера файлов.

Эти три пункта требуют либо LAN-only + эксперимента, либо действий на экране
принтера. Придумывать команды не следует.
