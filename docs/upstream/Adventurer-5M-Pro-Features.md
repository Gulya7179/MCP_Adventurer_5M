# Adventurer 5M Pro Features

The 5M Pro model includes exclusive hardware features not present in the base 5M. This document covers camera, air filtration, and LED control specific to the Pro variant.

## Feature Overview

| Feature | 5M | 5M Pro |
|---------|-----|--------|
| Built-in Camera | No | Yes |
| Factory LEDs | No | Yes |
| Air Filtration | No | Yes |
| TVOC Sensor | No | Yes |
| Internal Circulation Fan | No | Yes |
| External Exhaust Fan | No | Yes |

## Camera Subsystem

The 5M Pro includes a built-in USB camera. Use it to monitor prints.

### Camera Specifications

| Property | Value |
|----------|-------|
| Interface | USB (V4L2) |
| Resolution | 1280x720 at 30 fps |
| Format | MJPEG |
| Port | 8080 |

### Accessing the Camera Stream

**MJPEG Stream URL:**
```
http://<printer-ip>:8080/?action=stream
```

**Usage:**
- Direct browser access
- VLC media player
- FFmpeg processing
- Integration into applications

### Stream Control

Start or stop the camera stream via HTTP API.

**Start Stream:**
```http
POST http://10.0.0.42:8898/control
Content-Type: application/json

{
  "serialNumber": "SNADVA5MPROXX",
  "checkCode": "3f9a0c1e",
  "payload": {
    "cmd": "streamCtrl_cmd",
    "args": {
      "action": "open"
    }
  }
}
```

**Stop Stream:**
```json
{
  "cmd": "streamCtrl_cmd",
  "args": {
    "action": "close"
  }
}
```

### Camera in /detail Response

```json
{
  "detail": {
    "cameraStreamUrl": "http://10.0.0.42:8080/?action=stream"
  }
}
```

### Technical Architecture

The camera stack is built on standard Linux video components:

| Component | Purpose |
|-----------|---------|
| V4L2 | Video capture driver |
| FFmpeg | Video processing |
| x264 | H.264 encoding (for cloud) |
| librtmp | RTMP streaming (cloud only) |

**Note:** H.264 transcoding and RTMP streaming are used for cloud recording. Local network access uses MJPEG only.

### Still Capture

The firmware stores periodic JPEG snapshots on the printer at:
```
/data/camera/
```

The camera path writes one snapshot about every 3 seconds. The cloud timelapse feature consumes them. The local stream does not depend on them.

## Air Filtration System

The 5M Pro includes a dual-fan air management system for filtration and ventilation.

### Fan Configuration

| Fan | Purpose |
|-----|---------|
| Internal | Internal circulation mode |
| External | External exhaust mode |

The printer runs a distinct fan and damper combination for each mode. Which fan moves air through the filter in each mode is not yet verified on hardware.

### Filtration Control

Control both fans via the `circulateCtl_cmd` command.

**Command Format:**
```http
POST http://10.0.0.42:8898/control
Content-Type: application/json

{
  "serialNumber": "SNADVA5MPROXX",
  "checkCode": "3f9a0c1e",
  "payload": {
    "cmd": "circulateCtl_cmd",
    "args": {
      "internal": "open",
      "external": "close"
    }
  }
}
```

| Argument | Values | Description |
|----------|--------|-------------|
| internal | "open", "close" | Internal circulation fan |
| external | "open", "close" | External exhaust fan |

### How the printer stores the fan mode

The printer stores **one** mode: internal **or** external. Send `"close"` for the fan you do not want. The mode choice also moves an internal air damper. The physical airflow of each mode is not yet verified on hardware.

### Use Cases

**Internal mode:**
```json
{
  "internal": "open",
  "external": "close"
}
```

**External mode:**
```json
{
  "internal": "close",
  "external": "open"
}
```

**Both open behaves like external mode.** If you send `"open"` for both fans, the printer runs the same commands as external mode. There is no separate "both" mode.

**Fans Off:**
```json
{
  "internal": "close",
  "external": "close"
}
```
Both fans stop only when you send `"close"` for both.

### Filtration in /detail Response

```json
{
  "detail": {
    "internalFanStatus": "open",
    "externalFanStatus": "close",
    "chamberFanSpeed": 100
  }
}
```

## TVOC Monitoring

The 5M Pro includes a Total Volatile Organic Compounds (TVOC) sensor.

### Reading TVOC Levels

TVOC is reported in the `/detail` response:

```json
{
  "detail": {
    "tvoc": 0
  }
}
```

### TVOC Interpretation

The `tvoc` field is an integer. The firmware does not document its unit. The printer screen shows a green icon while the value stays below 30. The icon turns orange at 30 or above. The value does not change any fan by itself. The threshold numbers are firmware-derived. Their meaning in common air-quality units is not yet verified on hardware.

**Note:** TVOC readings are most relevant during prints with materials that emit VOCs (ABS, ASA, etc.).

## LED Control

The 5M Pro includes factory-installed chamber LEDs.

### LED Control Command

**Turn On:**
```http
POST http://10.0.0.42:8898/control
Content-Type: application/json

{
  "serialNumber": "SNADVA5MPROXX",
  "checkCode": "3f9a0c1e",
  "payload": {
    "cmd": "lightControl_cmd",
    "args": {
      "status": "open"
    }
  }
}
```

**Turn Off:**
```json
{
  "cmd": "lightControl_cmd",
  "args": {
    "status": "close"
  }
}
```

### LED in /detail Response

```json
{
  "detail": {
    "lightStatus": "open"
  }
}
```

## Feature Detection

To programmatically determine if a printer is a Pro model:

### Method 1 (Recommended): Check `/detail` `pid`

The `pid` field is the canonical model identifier. Firmware reports it in `/detail` as a **hex-encoded string**; parse it base-16 to get the decimal model number. For the 5M family:

- `36` ("0024") = Adventurer 5M Pro
- `35` ("0023") = Adventurer 5M
- `38` ("0026") = Adventurer 5X (AD5X)

This is the **most reliable method** and is stable across user printer-name renames. It is the preferred model-identification check. See [Printer PIDs](Printer-PIDs) for the full list.

### Method 2: Check /product — filtration capability

```http
POST http://10.0.0.42:8898/product
```

Look for:
```json
{
  "product": {
    "internalFanCtrlState": 1,    // Pro feature
    "externalFanCtrlState": 1     // Pro feature
  }
}
```

Filtration requires **both** `internalFanCtrlState` **and** `externalFanCtrlState` to read `1` (AND, not OR). The `/product` CtrlState flags are **not reliable** across models and firmware. If hardware is absent, FlashForge firmware may report `1`. If hardware is present, the firmware may report `0`. Even a matching pair is only a hint, not authoritative. Prefer the `pid` method above. See [Feature Detection](Adventurer-5M-Series#feature-detection) for full guidance.

### Method 3: Check /detail — feature fields

The fields below are present in `/detail` on every 5M-series model. Check their **values**, not their presence:
- `cameraStreamUrl` non-empty
- `tvoc` above 0 during a print (live on the Pro, fixed at 0 on the base 5M)
- `internalFanStatus` / `externalFanStatus` change after a `circulateCtl_cmd`

### Method 4: Check Machine Type

Use TCP M115:
```
~M115
```
Response contains:
```
Machine Type: Flashforge Adventurer 5M Pro
```

**Note:** This method is less reliable if the user has renamed the printer.

## Quick Reference

### Camera

| Operation | Method |
|-----------|--------|
| View stream | Browser: `http://<ip>:8080/?action=stream` |
| Start stream | `streamCtrl_cmd` with action "open" |
| Stop stream | `streamCtrl_cmd` with action "close" |

### Filtration

| Operation | Method |
|-----------|--------|
| Internal fan on | `circulateCtl_cmd` with internal "open" |
| External fan on | `circulateCtl_cmd` with external "open" |
| Both off | `circulateCtl_cmd` with both "close" |

### LED

| Operation | Method |
|-----------|--------|
| Lights on | `lightControl_cmd` with status "open" |
| Lights off | `lightControl_cmd` with status "close" |

### Monitoring

| Data | Source |
|------|--------|
| TVOC level | `/detail` tvoc field |
| Fan status | `/detail` internalFanStatus, externalFanStatus |
| Light status | `/detail` lightStatus |
| Camera URL | `/detail` cameraStreamUrl |

