# Xbox Stream Overlay

Stream your Xbox gameplay to Twitch with HTML widget overlays (e.g. AlertPix donations). Captures video from an iPhone connected via USB or from a macOS screen, composites web-based widgets on top using Playwright + FFmpeg, and pushes the result to Twitch via RTMP.

## How It Works

1. **Video capture** — Grabs video from your iPhone (connected via USB as an AVFoundation camera) or from a macOS screen capture
2. **Widget capture** — Runs headless Chromium via Playwright to screenshot HTML widget pages (e.g. AlertPix) at a configurable interval
3. **Overlay compositing** — FFmpeg composites the widget screenshots on top of the video feed in real time
4. **Streaming** — Sends the final output to Twitch via RTMP/RTMPS

## Prerequisites

- **macOS** (uses AVFoundation for video/audio capture)
- **Python 3.12+**
- **FFmpeg** installed and available in your PATH
- **Twitch account** with a stream key
- For iPhone mode: iPhone connected via USB and trusted on the Mac
- For audio loopback (optional): [BlackHole](https://github.com/ExistentialAudio/BlackHole) or similar virtual audio device

### Install FFmpeg

```bash
brew install ffmpeg
```

## Setup

1. **Clone the repository:**

```bash
git clone https://github.com/IagoCavalcante/xbox-stream-overlay.git
cd xbox-stream-overlay
```

2. **Create a virtual environment and install dependencies:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. **Install Playwright browsers:**

```bash
playwright install chromium
```

4. **Create your config file:**

```bash
cp config.example.yaml config.yaml
```

5. **Edit `config.yaml`** with your settings (see [Configuration](#configuration) below).

## Usage

### List available capture devices

```bash
python main.py --list-devices
```

This shows all AVFoundation video and audio devices with their index numbers. Use these to configure your `config.yaml`.

### Start streaming

```bash
python main.py
```

Or with a custom config path:

```bash
python main.py --config path/to/config.yaml
```

### Controls

- **Ctrl+C** — Graceful shutdown (stops FFmpeg, closes widget capturers, cleans up overlay files)
- **SIGUSR1** — Restart FFmpeg without stopping widget capturers (useful if the stream stalls):

```bash
kill -USR1 $(pgrep -f "python main.py")
```

## Configuration

Edit `config.yaml` based on the example below:

```yaml
twitch:
  stream_key: "live_YOUR_STREAM_KEY_HERE"
  server: "rtmps://live.twitch.tv:443/app"

widgets:
  - name: alertpix
    url: "https://widget.alertpix.live/qrcode/YOUR_WIDGET_ID"
    width: 400
    height: 400
    position: "top-right"    # top-right, top-left, bottom-right, bottom-left
    margin: 20
    refresh_interval: 30     # seconds between screenshot updates

capture:
  # "iphone" (USB via AVFoundation) or "screen" (macOS screen capture)
  source: iphone

  # iPhone mode — auto-detects by name, or set explicit device indices
  iphone_name: "iPhone"
  # video_device: "0"
  # audio_device: "0"

  # Screen mode — device name from --list-devices
  screen_device: "Capture screen 0"

  # Mac audio loopback (e.g. BlackHole) — used in both modes
  mac_audio_device: "BlackHole 2ch"

  fps: 30
  bitrate: "4500k"
```

### Widget options

| Option | Default | Description |
|---|---|---|
| `name` | `widget_N` | Identifier used for the overlay temp file |
| `url` | *(required)* | URL of the HTML widget page |
| `width` | `400` | Widget viewport and overlay width in pixels |
| `height` | `400` | Widget viewport and overlay height in pixels |
| `position` | `top-right` | Overlay position: `top-right`, `top-left`, `bottom-right`, `bottom-left` |
| `margin` | `20` | Pixel margin from the screen edge |
| `refresh_interval` | `30` | Seconds between widget screenshot refreshes |

### Capture modes

**iPhone mode (`source: iphone`):** Captures video and audio from an iPhone connected via USB. The iPhone appears as an AVFoundation camera. The tool auto-detects the device by name, or you can set `video_device` and `audio_device` explicitly using indices from `--list-devices`.

**Screen mode (`source: screen`):** Captures a macOS screen. Set `screen_device` to the screen name shown by `--list-devices`. Audio comes only from `mac_audio_device` (no screen audio by default).

## Auto-restart

The stream pipeline includes a watchdog that monitors FFmpeg output. If FFmpeg crashes or stalls (no output for 10 seconds), it automatically restarts up to 5 times before giving up.

## License

MIT
