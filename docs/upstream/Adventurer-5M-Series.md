# Adventurer 5M Series

The Adventurer 5M series (5M and 5M Pro) represents FlashForge's modern printer lineup with HTTP REST API as the primary control interface.

## Protocol Architecture

| Protocol | Port | Purpose |
|----------|------|---------|
| HTTP REST | 8898 | Primary control and status |
| TCP Control | 8899 | Low-level G/M code fallback |
| Camera HTTP | 8080 | MJPEG video streaming (Pro only) |

## Firmware Coverage

Validated firmware: **3.2.7** and **5.1.8**. The HTTP routes, `/control` command set, and TCP protocol are the same in both. Firmware 5.x adds three `/detail` states (`cloud_slicing`, `sending`, `unzipping`) and four discovery-packet trailing bytes.

Firmware **2.6.x** has a smaller HTTP API. It has only `/checkCode`, `/detail`, `/product`, `/uploadGcode`, `/control` and `/getThum`. The routes `/gcodeList`, `/gcodeThumb`, `/printGcode` and `/notifyWanBind` start in firmware 3.1.3. On 2.6.x these routes return HTTP status 404. Firmware 2.6.x also has no `stateCtrl_cmd`.

### Cloud Mode

The HTTP API behaviour in cloud mode depends on the firmware version:

| Firmware | HTTP API in cloud mode |
|----------|------------------------|
| 2.6.x | Port 8898 is closed. |
| 3.1.3 – 5.1.4 | Every endpoint except `/notifyWanBind` returns `{code:-2,"Lan mode error"}`. |
| 5.1.8 and later | Available. The normal serial number and check code check applies. |

See [Authentication](Authentication#authentication-errors) for all models.

> **Note:** The 2.6.x route list and the cloud-mode behaviour are not yet verified on hardware.

## Authentication

All HTTP endpoints require authentication:

```json
{
  "serialNumber": "SNADVA5MXXXXX",
  "checkCode": "3f9a0c1e"
}
```

See [Authentication](Authentication) for complete details.

## HTTP API Endpoints

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/detail` | POST | Comprehensive printer status |
| `/product` | POST | Feature availability flags |
| `/control` | POST | Send control commands |
| `/gcodeList` | POST | List recent files |
| `/gcodeThumb` | POST | Get file thumbnail |
| `/printGcode` | POST | Start local file print |
| `/uploadGcode` | POST | Upload and optionally print file |

### Additional Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/checkCode` | POST | Validate credentials |
| `/notifyWanBind` | POST | Cloud binding notification |
| `/getThum` | GET | Get thumbnail image |

## Control Commands

The `/control` endpoint accepts payloads for LEDs, jobs, temperatures, print settings, and calibration.

### Standard Commands

| Command | Description | Parameters |
|---------|-------------|------------|
| `lightControl_cmd` | LED on/off | status: "open"/"close" |
| `jobCtl_cmd` | Job control | action: "pause"/"continue"/"cancel" |
| `printerCtl_cmd` | Print settings | speed, zAxisCompensation, chamberFan, coolingFan, coolingLeftFan (int %; fan sentinel -200=no change) |
| `temperatureCtl_cmd` | Temperature control | rightNozzle, leftNozzle, platform, chamber (int; -100=off, -200=no change) |
| `stateCtrl_cmd` | State control | action: "setClearPlatform" |
| `reName_cmd` | Rename printer | name: string |
| `delayClose_cmd` | Auto shutdown | automaticShutdown: "open"/"close", shutdownAfterTime: int (minutes) |
| `calibration_cmd` | Calibration | Various |

**Note:** The firmware applies `temperatureCtl_cmd` over HTTP on all 5M-series models. The command sets the bed (`platform`) and the right nozzle (`rightNozzle`). It accepts `leftNozzle` and `chamber` but ignores them, because the 5M series has one extruder and no heated chamber.
**Note:** For `printerCtl_cmd`, `chamberFan` and `coolingFan` are fan-speed percentages. The sentinel `-200` means "no change": omit the field or send `-200` to leave a fan unchanged. `coolingLeftFan` targets the left part-cooling fan on dual-fan setups (e.g. 5M Pro / AD5X). Single-fan machines ignore it.

### Example: Pause Print

```http
POST http://10.0.0.42:8898/control
Content-Type: application/json

{
  "serialNumber": "SNADVA5MXXXXX",
  "checkCode": "3f9a0c1e",
  "payload": {
    "cmd": "jobCtl_cmd",
    "args": {
      "jobID": "",
      "action": "pause"
    }
  }
}
```

### Example: Set Print Speed

```http
POST http://10.0.0.42:8898/control
Content-Type: application/json

{
  "serialNumber": "SNADVA5MXXXXX",
  "checkCode": "3f9a0c1e",
  "payload": {
    "cmd": "printerCtl_cmd",
    "args": {
      "speed": 120
    }
  }
}
```

**Note:** Only include fields you want to change. Omitted fields are ignored. Do not send 0 or default values for fields you do not intend to change.

## Model Differences

### Adventurer 5M (Base Model)

| Feature | Status |
|---------|--------|
| HTTP API | Yes |
| TCP Fallback | Yes |
| Built-in Camera | No |
| Factory LEDs | No |
| Air Filtration | No |
| TVOC Sensor | No |

### Adventurer 5M Pro

| Feature | Status |
|---------|--------|
| HTTP API | Yes |
| TCP Fallback | Yes |
| Built-in Camera | Yes (port 8080) |
| Factory LEDs | Yes |
| Air Filtration | Yes (internal + external) |
| TVOC Sensor | Yes |

See [5M Pro Features](Adventurer-5M-Pro-Features) for Pro-specific documentation.

## Feature Detection

### Using /product Endpoint

```http
POST http://10.0.0.42:8898/product
Content-Type: application/json

{
  "serialNumber": "SNADVA5MXXXXX",
  "checkCode": "3f9a0c1e"
}
```

**Response (base 5M):**

```json
{
  "code": 0,
  "message": "Success",
  "product": {
    "nozzleTempCtrlState": 1,
    "platformTempCtrlState": 1,
    "chamberTempCtrlState": 0,
    "lightCtrlState": 0,
    "internalFanCtrlState": 0,
    "externalFanCtrlState": 0
  }
}
```

On the base 5M these values are fixed. They do not change when accessories are installed.

**Detecting Capabilities — the reliable approach:**

The `/product` `*CtrlState` flags (`internalFanCtrlState`, `externalFanCtrlState`, `lightCtrlState`, `chamberTempCtrlState`, etc.) are **not a reliable** source of truth for which hardware is present. If hardware is absent, FlashForge firmware may report `1` (over-report). If hardware is present, the firmware may report `0` (under-report). On the base 5M the values are fixed constants. Do **not** use them to decide whether a feature exists.

Use this approach instead:

1. Identify the model from `/detail` `pid`. It is a hex string — parse it base-16 to a decimal, then look it up in the [Printer PIDs](Printer-PIDs) table.
2. Map that model to its capabilities using a hardcoded [Capability Matrix](Capability-Matrix).
3. Treat the `/product` `*CtrlState` flags as a secondary hint only — never the source of truth.

```pseudo
pid_hex = detail.pid              # e.g. "0024"
pid    = int(pid_hex, 16)         # 36 -> Adventurer 5M Pro
caps   = CAPABILITY_MATRIX[pid]   # { filtration: true, camera: true, led: true, ... }
# /product CtrlState is only a corroborating hint, not authoritative
```

**Known quirks (hints, not detection methods):**
- **Aftermarket LEDs:** on the base 5M, `lightCtrlState` is fixed at `0`. The `lightControl_cmd` command works regardless. So a `0` reading with a working light does not indicate an aftermarket LED on this model — it indicates a 5M.
- **Filtration hint:** if you *do* inspect fan state, filtration requires **both** `internalFanCtrlState` **and** `externalFanCtrlState` to read `1` (AND, not OR) — and even a matching pair is only a hint, not proof. On the base 5M both are fixed at `0`.

### Using /detail Endpoint

Check these fields:

- `cameraStreamUrl`: Filled in on models with a camera. Empty string on a base 5M without a camera accessory
- `tvoc`: Reports values on Pro. Fixed at `0` on the base 5M (not yet verified on hardware)
- `pid`: 35 on the 5M, 36 on the 5M Pro. The most reliable model detector

## File Operations

### Upload File

```http
POST http://10.0.0.42:8898/uploadGcode
Content-Type: multipart/form-data
serialNumber: SNADVA5MXXXXX
checkCode: 3f9a0c1e
fileSize: 1234567
printNow: "false"
levelingBeforePrint: "true"

[gcodeFile form data with binary content]
```

### Print Local File

The 5M-series firmware reads two fields: `fileName` and `levelingBeforePrint`. Send this body on every 5M-series firmware version:

```http
POST http://10.0.0.42:8898/printGcode
Content-Type: application/json

{
  "serialNumber": "SNADVA5MXXXXX",
  "checkCode": "3f9a0c1e",
  "fileName": "Benchy.gcode",
  "levelingBeforePrint": true
}
```

The material-station fields used by the AD5X (`flowCalibration`, `useMatlStation`, `gcodeToolCnt`, `materialMappings`) are not read by 5M-series firmware. The printer ignores them if a client sends them. See [HTTP REST API](HTTP-REST-API#printgcode---print-local-file).

## TCP Fallback

For operations not available via HTTP, use TCP port 8899:

### When to Use TCP

- Direct G-code commands (motion, positioning)
- Homing operations
- Manual extrusion
- Low-level status queries
- Debugging/troubleshooting

### Example: Home Axes via TCP

```
Connect to 10.0.0.42:8899
Send: ~M601 S1
Send: ~G28
Send: ~M602
Close connection
```

## Recommended Client Strategy

### 1. Initialize with HTTP

1. Discover printer via UDP
2. Authenticate with `/detail` to verify credentials
3. Query `/product` for feature detection
4. Cache feature flags for session

### 2. Use HTTP for Status

Poll `/detail` every 1-2 seconds for:

- Print progress
- Temperatures
- Machine state
- Job information

### 3. Use HTTP for Control

All standard user actions via `/control`:

- Start/pause/cancel prints
- Temperature changes
- LED control
- Settings adjustments

### 4. Reserve TCP for Advanced

Use TCP only when HTTP is insufficient:

- Direct motion control
- Homing sequences
- Manual extrusion

## Status Monitoring

### /detail Response Fields

| Field | Type | Description |
|-------|------|-------------|
| status | string | Machine state |
| printProgress | float | Progress (0.0-1.0) |
| estimatedTime | float | Remaining print time, seconds (countdown). See [Print Time Fields](HTTP-REST-API#print-time-fields-estimatedtime-and-printduration). |
| printDuration | int | Elapsed print time for this job, seconds. See [Print Time Fields](HTTP-REST-API#print-time-fields-estimatedtime-and-printduration). |
| printLayer | int | Current layer |
| printFileName | string | Active file name |
| platTemp | float | Bed temperature |
| platTargetTemp | float | Bed target |
| leftTemp/rightTemp | float | Extruder temperatures |
| lightStatus | string | LED state |
| tvoc | int | TVOC level. A live reading on the Pro. Fixed at 0 on the base 5M |

### State Values

| Status | Description |
|--------|-------------|
| ready | Idle, ready for jobs |
| busy | Performing operation |
| heating | Warming up |
| printing | Actively printing |
| pausing | Transitioning to pause |
| pause | Job paused |
| canceling | Cancelling in progress |
| cancel | Job cancelled |
| completed | Job finished |
| calibrate_doing | Calibration in progress |
| downloading | Receiving a file or job |
| cloud_slicing | Cloud slicing in progress (firmware 5.x) |
| sending | Sending data (firmware 5.x) |
| unzipping | Extracting a received file (firmware 5.x) |
| error | Error state |

The paused state is spelled `pause`. The values `working`, `paused`, and `building` do not occur on 5M-series firmware.

## Aftermarket Upgrades

The 5M base model supports aftermarket additions:

### Camera Installation

- OEM or third-party cameras can be installed
- Camera becomes available on port 8080
- May require enabling in printer settings

### LED Installation

- Aftermarket LEDs can be controlled via `lightControl_cmd`
- Works even if `lightCtrlState` reports 0
- Use standard LED control commands

## Common Issues

### Authentication Failure

- Verify serialNumber and checkCode from printer settings
- Check for typos in credentials. The check code has 8 characters and can contain the letters a–f.
- Ensure headers are correct for `/uploadGcode`
- If the response is `code: -2`, turn on LAN-only mode on the printer. See [Cloud Mode](#cloud-mode).

### Command Not Working

- Check `/product` for feature availability
- Verify printer is in correct state (not busy/printing)
- Some commands only work when idle

### File Upload Issues

- Include all required headers
- Verify file size matches actual file
- Ensure multipart boundary is correct

