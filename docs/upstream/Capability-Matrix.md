# Capability Matrix

This document maps API support across FlashForge printer families. It shows which endpoints, commands, and features each model provides.

## Printer Family Overview

| Family | Firmware Focus | Primary API | Auth Model |
|--------|----------------|-------------|------------|
| Adventurer 5M / 5M Pro | 3.2.7, 5.1.8 | HTTP 8898 + TCP 8899 | CheckCode |
| AD5X | 1.1.7, 1.2.1 | HTTP 8898 + TCP 8899 + IFS | CheckCode |
| Creator 5 / 5 Pro | 1.7.8 / 1.9.2 | HTTP 8898 only (no TCP) + material station | CheckCode |
| Adventurer 3 Series | 2023 lineage | TCP 8899 | None |
| Adventurer 4 Series | Pro: 1.2.1, Lite: 2.0.5 | TCP 8899 | None |

## API Protocol Support

| Feature | A3 Series | A4 Series | 5M | 5M Pro | AD5X |
|---------|-----------|--------|-----|--------|------|
| HTTP REST API (8898) | No | No | Yes | Yes | Yes |
| TCP Protocol (8899) | Yes | Yes | Yes | Yes | Yes |
| Authentication | None | None | CheckCode | CheckCode | CheckCode |
| UDP Discovery (Modern) | No | No | Yes | Yes | Yes |
| UDP Discovery (Legacy) | Yes | Yes | Yes | Yes | Yes |

## HTTP API Endpoints

| Endpoint | A3 Series | A4 Series | 5M | 5M Pro | AD5X |
|----------|-----------|--------|-----|--------|------|
| `/detail` | - | - | Yes | Yes | Yes |
| `/product` | - | - | Yes | Yes | Yes |
| `/control` | - | - | Yes | Yes | Yes |
| `/gcodeList` | - | - | Yes | Yes | Yes (extended) |
| `/gcodeThumb` | - | - | Yes | Yes | Yes |
| `/printGcode` | - | - | Yes | Yes | Yes |
| `/uploadGcode` | - | - | Yes | Yes | Yes |
| `/checkCode` | - | - | Yes | Yes | Yes |

"Yes (extended)" on `/gcodeList` means the response adds `gcodeListDetail` — per-file metadata including the per-tool material data (`gcodeToolDatas[]`). **The AD5X is the only model that returns it.** The 5M / 5M Pro return file names only, and so does the newer Creator 5 series (see [below](#creator-5--5-pro-http-only)).

## HTTP Control Commands

| Command | A3 Series | A4 Series | 5M | 5M Pro | AD5X |
|---------|-----------|--------|-----|--------|------|
| `lightControl_cmd` | - | - | Yes* | Yes | Yes* |
| `jobCtl_cmd` | - | - | Yes | Yes | Yes |
| `printerCtl_cmd` | - | - | Yes | Yes | Yes |
| `circulateCtl_cmd` | - | - | Accepted† | Yes | No |
| `streamCtrl_cmd` | - | - | Accepted† | Yes | No |
| `stateCtrl_cmd` | - | - | Yes | Yes | Yes |
| `temperatureCtl_cmd` | - | - | Yes | Yes | Yes |
| `reName_cmd` | - | - | Yes | Yes | Yes |
| `delayClose_cmd` | - | - | Yes | Yes | Yes |
| `calibration_cmd` | - | - | Yes | Yes | Yes |

*Works even if `lightCtrlState` reports 0 (aftermarket LEDs)
†The command is accepted and returns Success, but the base 5M has no factory fan or camera hardware. The command actuates nothing.

## AD5X Extended Commands

| Command | 5M | 5M Pro | AD5X |
|---------|-----|--------|------|
| `msConfig_cmd` | No | No | Yes |
| `ms_cmd` | No | No | Yes |
| `moveCtrl_cmd` | No | No | Yes |
| `extrudeCtrl_cmd` | No | No | Yes |
| `homingCtrl_cmd` | No | No | Yes |
| `errorCodeCtrl_cmd` | No | No | Yes |

## TCP Commands

### Session Control

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M601 (Connect) | Yes | Yes | Yes | Yes |
| M602 (Disconnect) | Yes | Yes | Yes | Yes |

### Information Queries

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M115 (Printer Info) | Yes | Yes | Yes | Yes |
| M27 (Print Status) | Yes | Yes | Yes | Yes |
| M105 (Temperatures) | Yes | Yes | Yes | Yes |
| M119 (Endstop Status) | Yes | Yes | Yes | Yes |
| M114 (Position) | Yes | Yes | Yes | Yes |
| M661 (File List) | Yes | Yes | Yes | Yes |
| M662 (Thumbnail) | Yes | Yes | Yes | Yes |

### Job Control

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M23 (Start Print) | Yes | Yes | Yes | Yes |
| M24 (Resume) | Yes | Yes | Yes | Yes |
| M25 (Pause) | Yes | Yes | Yes | Yes |
| M26 (Stop) | Yes | Yes | Yes | Yes |

### Motion

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| G1 (Linear Move) | Yes | Yes | Yes | Yes |
| G28 (Home) | Yes | Yes | Yes | Yes |
| G90 (Absolute) | Yes | Yes | Yes | Yes |
| G91 (Relative) | Yes | Yes | Yes | Yes |
| G92 (Set Position) | Yes | Yes | Yes | Yes |

### Temperature

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M104 (Nozzle Temp) | Yes | Yes | Yes | Yes |
| M140 (Bed Temp) | Yes | Yes | Yes | Yes |

### Fan Control

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M106 (Fan On) | On/Off | On/Off | Variable | Variable |
| M107 (Fan Off) | Yes | Yes | Yes | Yes |

### LED Control

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M146 (RGB) | Yes | Yes | Yes | Yes |
| M144/145 (On/Off) | Yes* | Yes* | Echo only | Yes* |

*Avoid frequent use - writes to EEPROM. On the 5M series, M144 and M145 return an echo reply and perform no action.

### Safety

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M112 (Emergency Stop) | Yes | Yes | Echo only | Yes |

On the 5M series, TCP `M112` returns an echo reply and performs no action. Use `jobCtl_cmd` cancel over HTTP to stop a print.

### File Upload

| Command | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| M28 (Start Upload) | Yes | Yes | Yes* | Yes* |
| M29 (End Upload) | Yes | Yes | Yes* | Yes* |

*HTTP `/uploadGcode` preferred for modern printers

## Hardware Features

| Feature | A3 Series | A4 Series | 5M | 5M Pro | AD5X |
|---------|-----------|--------|-----|--------|------|
| Built-in Camera | Optional | Optional | No | Yes | No |
| Camera Port (8080) | Yes | Yes | Optional | Yes | No |
| Factory LEDs | Model-dependent | Model-dependent | No | Yes | No |
| Air Filtration | No | No | No | Yes | No |
| TVOC Sensor | No | No | No | Yes | No |
| Material Station (IFS) | No | No | No | No | Yes (4 slots) |
| Aftermarket Camera | Yes | Yes | Yes | Yes | Yes |
| Aftermarket LEDs | Yes | Yes | Yes | Yes | Yes |

The 5M firmware includes the camera stream server. It serves port 8080 only when a camera accessory is installed and enabled.

## Discovery Protocol

See [Discovery Protocol](Discovery-Protocol) for the full packet format, ports, and parsing rules. Creator 5 / Creator 5 Pro discovery support is listed under [Creator 5 / 5 Pro](#creator-5--5-pro-http-only).

## Detail Response Fields

### Standard Fields (All Modern Printers)

| Field | 5M | 5M Pro | AD5X |
|-------|-----|--------|------|
| status | Yes | Yes | Yes |
| printProgress | Yes | Yes | Yes |
| estimatedTime | Yes | Yes | Yes |
| printDuration | Yes | Yes | Yes |
| temperatures | Yes | Yes | Yes |
| firmwareVersion | Yes | Yes | Yes |
| lightStatus | Yes | Yes | Yes |

> `estimatedTime` (remaining) and `printDuration` (elapsed) are supported on all three families. Their semantics and ETA derivation are documented in [HTTP REST API > Print Time Fields](HTTP-REST-API#print-time-fields-estimatedtime-and-printduration).

### 5M Pro Exclusive Fields

The fields below appear in `/detail` on every model. On the base 5M they carry fixed values.

| Field | Base 5M value | Description |
|-------|---------------|-------------|
| tvoc | `0` | Total Volatile Organic Compounds level. A live sensor reading on the 5M Pro. Fixed at 0 on the base 5M (not yet verified on hardware) |
| internalFanStatus | config value | Internal circulation fan state. Reflects the stored setting, not hardware. The printer stores one mode, internal or external, so this pair never reads `"open"` twice |
| externalFanStatus | config value | External exhaust fan state. Reflects the stored setting, not hardware |
| cameraStreamUrl | `""` | Camera stream URL. Empty until a camera is installed |
| measure | `220X220X220` | Build volume. Present on all models |
| doorStatus | `close` | Fixed. The 5M series has no door sensor |

### AD5X Exclusive Fields

| Field | Description |
|-------|-------------|
| hasMatlStation | Material station present flag |
| matlStationInfo | Material station status object |

## State Reporting

| Feature | A3 Series | A4 Series | 5M Series | AD5X |
|---------|-----------|--------|-----------|------|
| HTTP `/detail` status | No | No | Yes | Yes |
| TCP M27 status | Yes | Yes | Yes | Yes |
| TCP M119 status | Yes | Yes | Yes | Yes |

## Print Job Options

### /uploadGcode and /printGcode Parameters

| Parameter | 5M | 5M Pro | AD5X |
|-----------|-----|--------|------|
| levelingBeforePrint | Yes | Yes | Yes |
| flowCalibration | No | No | Yes |
| useMatlStation | No | No | Yes |
| gcodeToolCnt | No | No | Yes |
| materialMappings | No | No | Yes |
| firstLayerInspection | No | No | Yes* |
| timeLapseVideo | No | No | Yes* |

*Firmware dependent

## Creator 5 / 5 Pro (HTTP-Only)

The Creator 5 series is a 4-head CoreXY tool-changer. It does **not** fit the columns above. It includes **no TCP command server (8899)** and uses a distinct `/control` command set, so this wiki documents it separately. See **[Creator 5 Series](Creator-5-Series)** for full detail.

### Protocol Support

| Feature | Creator 5 | Creator 5 Pro |
|---------|-----------|---------------|
| HTTP REST API (8898) | Yes | Yes |
| TCP Protocol (8899) | **No** | **No** |
| Camera MJPEG (8080) | Yes | Yes |
| UDP Discovery (Modern) | Yes | Yes |
| Authentication | CheckCode | CheckCode |

### HTTP `/control` Commands

The firmware implements **12** commands. The **7** AD5X motion/material commands are **absent**. The printer silently ACKs an absent command with `{code:0}`, which is not a real success.

| Command | Creator 5 | Notes |
|---------|-----------|-------|
| `temperatureCtl_cmd` | Yes | Per-tool via `nozzles[4]` (set a tool to `0` to turn it off); `rightNozzle`/`leftNozzle` not used |
| `printerCtl_cmd` | Yes | speed / fans / z-offset |
| `lightControl_cmd` | Yes | chamber LED |
| `circulateCtl_cmd` | Yes* | filtration fans (Pro; present but **NOT API-controllable**) |
| `jobCtl_cmd` | Yes | pause / continue / cancel |
| `stateCtrl_cmd` | Yes | |
| `msConfig_cmd` | Yes | slot **metadata only** (`{slot, mt, rgb}`) |
| `calibration_cmd` / `reName_cmd` / `streamCtrl_cmd`† / `delayClose_cmd` / `userProfile_cmd` | Yes | cloud/app-originated |
| `ms_cmd` (load/unload) | **No** | no slot load/unload command |
| `ipdMs_cmd` / `ipdMsConfig_cmd` | **No** | AD5X independent-material commands |
| `moveCtrl_cmd` / `homingCtrl_cmd` / `extrudeCtrl_cmd` | **No** | no axis jog/home/extrude |
| `errorCodeCtrl_cmd` | **No** | no error-clear command |

*Accepted and ACKed, but does not actuate any fan on either model. The Pro runs its chamber fans itself; no API command drives them. The `tvoc` field in `/detail` is always `0` on both models.
†`streamCtrl_cmd` is accepted but is a **no-op across the whole Creator 5 series**. The MJPEG stream is always served on :8080. The API cannot start or stop it.

### Hardware Features

| Feature | Creator 5 | Creator 5 Pro |
|---------|-----------|---------------|
| Tool heads (extruders) | 4 | 4 |
| Material Station (4-slot) | Yes | Yes |
| Built-in Camera | Yes | Yes |
| Heated Chamber (reading) | No | Yes |
| Heated Chamber (control) | No | Yes (API-controllable; the API applies no 80 °C cap itself) |
| Air Filtration | No | Yes (present, not API-controllable) |
| `tvoc` field in `/detail` | Always `0` | Always `0` |
| Door Sensor | No (`doorStatus` not meaningful; same logic as the Pro) | Yes (front door + top lid) |

### File Listing & Material Matching

| Capability | Creator 5 / 5 Pro | AD5X |
|------------|-------------------|------|
| `/gcodeList` returns file names | Yes | Yes |
| `gcodeListDetail` (per-file metadata) | **No** | Yes |
| Per-tool material data (`gcodeToolDatas[]`) | **No** | Yes |
| Per-file thumbnail (`/gcodeThumb`) | Yes | Yes |
| Material Station slot contents (`/detail`) | Yes | Yes |
| Material matching for a file **already on the printer** | Only with the client's own copy of the `.3mf` | Yes |
| Material matching **at upload** (client parses the 3mf) | Yes | Yes |

The Creator 5 reports **file names only**. It omits print time, filament weight, and per-tool materials. The older AD5X returns a full `gcodeListDetail` instead. Live-confirmed on a Creator 5 Pro (2026-08-05).

Matching a file already on the printer needs both halves: what the file requires and what the slots hold. The Creator 5 reports the second but not the first. `/printGcode` applies mappings to any file on the printer. So a client can offer matching only if it still has its own copy of the `.3mf`. Do not reconstruct the missing half from the slot report or the file name — that sends the printer a mapping it never described. See [Creator 5 Series → `/gcodeList`](Creator-5-Series#gcodelist--file-names-only).

### Print Job Parameters

| Parameter | Where sent | Notes |
|-----------|------------|-------|
| levelingBeforePrint | upload + print | required on `/printGcode` |
| flowCalibration | upload + print | |
| timeLapseVideo | upload + print | |
| useMatlStation | — | ignored by the printer; clients can send it for compatibility |
| gcodeToolCnt | — | ignored by the printer; clients can send it for compatibility |
| materialMappings | `/printGcode` (recommended) or upload with `printNow: "true"` | 5-field shape (same as AD5X); Base64 header on upload. Send one per tool, single-tool prints included. `.3mf` only. Never send on an upload that doesn't start the print |
| firstLayerInspection | — | not supported on Creator 5 |

