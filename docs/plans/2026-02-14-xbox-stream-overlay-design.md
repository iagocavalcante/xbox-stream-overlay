# Xbox Stream QR Code Overlay — Design

## Problem

Streaming from Xbox Series S via the built-in Twitch app offers no way to add browser overlays (like AlertPix QR code widgets). The user has a Mac and an iPhone available.

## Solution

A Python program that:

1. Captures the iPhone screen (running Xbox Remote Play) via USB using AVFoundation
2. Overlays the AlertPix QR code widget (live, periodically refreshed)
3. Streams the composited video to Twitch via RTMP

The user stops using the Xbox Twitch app and instead streams from the Mac while still playing on the Xbox with the controller.

## Architecture

```
Xbox Series S → iPhone (Xbox Remote Play via Wi-Fi)
                        ↓
              USB cable to Mac
                        ↓
              FFmpeg AVFoundation capture (iPhone screen as video device)
                        ↓
              FFmpeg overlay filter ← QR code image (refreshed every 30s)
                        ↓
              RTMP push to Twitch
```

## Components

### 1. Widget Capturer

- Background thread using Playwright (headless Chromium)
- Screenshots the AlertPix widget page every 30 seconds
- Saves to a temp PNG file that FFmpeg reads as the overlay source
- URL: `https://widget.alertpix.live/qrcode/69911019d18e1382ce24aa8c`

### 2. Stream Pipeline

- FFmpeg captures the iPhone screen via AVFoundation (`-f avfoundation -i "<iphone_device>"`)
- Composites the QR code overlay in the **top-right corner**
- Encodes with libx264 and pushes to Twitch via RTMP
- Configurable resolution, bitrate, and FPS
- Audio captured from the iPhone device as well

### 3. Config (`config.yaml`)

```yaml
twitch:
  stream_key: "live_xxxxxxxxxxxx"
  server: "rtmp://live.twitch.tv/app"

alertpix:
  widget_url: "https://widget.alertpix.live/qrcode/69911019d18e1382ce24aa8c"
  refresh_interval: 30  # seconds

overlay:
  position: "top-right"
  size: 150  # pixels
  margin: 20  # pixels from edge

capture:
  iphone_name: "iPhone"  # name shown in FFmpeg device list
  fps: 30
  bitrate: "4500k"
```

## Usage

1. Connect iPhone to Mac via USB, trust the Mac
2. Open Xbox Remote Play on iPhone, connect to Xbox
3. Run `python main.py`
4. Program captures iPhone screen, overlays QR, streams to Twitch
5. Stop with Ctrl+C

## Helper Commands

- `python main.py --list-devices` — List available AVFoundation devices to find your iPhone
- `python main.py --test-capture` — Test capture without streaming (preview only)

## Dependencies

- macOS
- Python 3.10+
- FFmpeg with AVFoundation support (via `brew install ffmpeg`)
- Playwright (headless browser for widget screenshots)
- PyYAML (config parsing)
