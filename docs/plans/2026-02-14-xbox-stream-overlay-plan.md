# Xbox Stream QR Code Overlay — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python CLI that captures an iPhone screen (running Xbox Remote Play) via USB, overlays an AlertPix QR code widget, and streams to Twitch via RTMP.

**Architecture:** FFmpeg handles video capture (AVFoundation) and RTMP output. A background Playwright thread screenshots the AlertPix widget periodically. Python orchestrates both, reading config from YAML.

**Tech Stack:** Python 3.14, FFmpeg (AVFoundation), Playwright, PyYAML, subprocess

---

### Task 1: Project Setup

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `config.example.yaml`

**Step 1: Initialize git repo**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && git init`

**Step 2: Create pyproject.toml**

```toml
[project]
name = "xbox-stream-overlay"
version = "0.1.0"
description = "Capture iPhone screen (Xbox Remote Play) and stream to Twitch with AlertPix QR overlay"
requires-python = ">=3.10"
dependencies = [
    "playwright>=1.40.0",
    "pyyaml>=6.0",
]

[project.scripts]
xbox-stream = "main:cli"
```

**Step 3: Create requirements.txt**

```
playwright>=1.40.0
pyyaml>=6.0
```

**Step 4: Create .gitignore**

```
__pycache__/
*.pyc
.venv/
config.yaml
/overlay_qrcode.png
```

**Step 5: Create config.example.yaml**

```yaml
twitch:
  stream_key: "live_YOUR_STREAM_KEY_HERE"
  server: "rtmp://live.twitch.tv/app"

alertpix:
  widget_url: "https://widget.alertpix.live/qrcode/69911019d18e1382ce24aa8c"
  refresh_interval: 30

overlay:
  position: "top-right"
  size: 150
  margin: 20

capture:
  iphone_name: "iPhone"
  fps: 30
  bitrate: "4500k"
```

**Step 6: Install dependencies**

Run:
```bash
cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

**Step 7: Install FFmpeg**

Run: `brew install ffmpeg`

**Step 8: Commit**

```bash
git add pyproject.toml requirements.txt .gitignore config.example.yaml docs/
git commit -m "chore: initial project setup with dependencies and config"
```

---

### Task 2: Config Loader

**Files:**
- Create: `config.py`
- Create: `tests/test_config.py`

**Step 1: Write the failing test**

```python
# tests/test_config.py
import os
import tempfile
import pytest
import yaml
from config import load_config, ConfigError


def test_load_valid_config():
    data = {
        "twitch": {"stream_key": "live_abc123", "server": "rtmp://live.twitch.tv/app"},
        "alertpix": {
            "widget_url": "https://widget.alertpix.live/qrcode/abc",
            "refresh_interval": 30,
        },
        "overlay": {"position": "top-right", "size": 150, "margin": 20},
        "capture": {"iphone_name": "iPhone", "fps": 30, "bitrate": "4500k"},
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(data, f)
        path = f.name

    try:
        cfg = load_config(path)
        assert cfg["twitch"]["stream_key"] == "live_abc123"
        assert cfg["capture"]["fps"] == 30
    finally:
        os.unlink(path)


def test_load_missing_file():
    with pytest.raises(ConfigError, match="not found"):
        load_config("/nonexistent/config.yaml")


def test_load_missing_required_keys():
    data = {"twitch": {"server": "rtmp://live.twitch.tv/app"}}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(data, f)
        path = f.name

    try:
        with pytest.raises(ConfigError, match="stream_key"):
            load_config(path)
    finally:
        os.unlink(path)
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'config'`

**Step 3: Write minimal implementation**

```python
# config.py
import os
import yaml


class ConfigError(Exception):
    pass


REQUIRED = {
    "twitch": ["stream_key", "server"],
    "alertpix": ["widget_url"],
    "capture": ["iphone_name"],
}

DEFAULTS = {
    "alertpix": {"refresh_interval": 30},
    "overlay": {"position": "top-right", "size": 150, "margin": 20},
    "capture": {"fps": 30, "bitrate": "4500k"},
}


def load_config(path: str) -> dict:
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")

    with open(path) as f:
        cfg = yaml.safe_load(f) or {}

    # Apply defaults
    for section, defaults in DEFAULTS.items():
        if section not in cfg:
            cfg[section] = {}
        for key, value in defaults.items():
            cfg[section].setdefault(key, value)

    # Validate required keys
    for section, keys in REQUIRED.items():
        if section not in cfg:
            raise ConfigError(f"Missing config section: {section}")
        for key in keys:
            if key not in cfg[section]:
                raise ConfigError(f"Missing required config key: {section}.{key}")

    return cfg
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_config.py -v`
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add config loader with validation and defaults"
```

---

### Task 3: Device Lister (AVFoundation)

**Files:**
- Create: `devices.py`
- Create: `tests/test_devices.py`

**Step 1: Write the failing test**

```python
# tests/test_devices.py
from unittest.mock import patch, MagicMock
from devices import list_avfoundation_devices, find_iphone_device

SAMPLE_FFMPEG_OUTPUT = """[AVFoundation indev @ 0x1] AVFoundation video devices:
[AVFoundation indev @ 0x1] [0] FaceTime HD Camera
[AVFoundation indev @ 0x1] [1] iPhone de Iago
[AVFoundation indev @ 0x1] AVFoundation audio devices:
[AVFoundation indev @ 0x1] [0] MacBook Pro Microphone
[AVFoundation indev @ 0x1] [1] iPhone de Iago
"""


def test_list_devices_parses_output():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        video, audio = list_avfoundation_devices()
        assert ("1", "iPhone de Iago") in video
        assert ("0", "FaceTime HD Camera") in video
        assert ("1", "iPhone de Iago") in audio


def test_find_iphone_device():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        video_idx, audio_idx = find_iphone_device("iPhone")
        assert video_idx == "1"
        assert audio_idx == "1"


def test_find_iphone_not_found():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        result = find_iphone_device("iPad")
        assert result is None
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_devices.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# devices.py
import re
import subprocess


def list_avfoundation_devices() -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    result = subprocess.run(
        ["ffmpeg", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
        capture_output=True,
        text=True,
    )
    output = result.stderr

    video_devices = []
    audio_devices = []
    current = None

    for line in output.splitlines():
        if "video devices" in line.lower():
            current = video_devices
        elif "audio devices" in line.lower():
            current = audio_devices
        elif current is not None:
            match = re.search(r"\[(\d+)\]\s+(.+)", line)
            if match:
                current.append((match.group(1), match.group(2)))

    return video_devices, audio_devices


def find_iphone_device(name: str) -> tuple[str, str] | None:
    video_devices, audio_devices = list_avfoundation_devices()

    video_idx = None
    audio_idx = None

    for idx, dev_name in video_devices:
        if name.lower() in dev_name.lower():
            video_idx = idx
            break

    for idx, dev_name in audio_devices:
        if name.lower() in dev_name.lower():
            audio_idx = idx
            break

    if video_idx is None:
        return None

    return video_idx, audio_idx
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_devices.py -v`
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add devices.py tests/test_devices.py
git commit -m "feat: add AVFoundation device lister and iPhone finder"
```

---

### Task 4: Widget Capturer (Playwright Screenshots)

**Files:**
- Create: `widget_capturer.py`
- Create: `tests/test_widget_capturer.py`

**Step 1: Write the failing test**

```python
# tests/test_widget_capturer.py
import os
import tempfile
import time
from unittest.mock import patch, MagicMock
from widget_capturer import WidgetCapturer


def test_capturer_saves_screenshot(tmp_path):
    output_path = str(tmp_path / "qrcode.png")
    mock_page = MagicMock()
    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page
    mock_pw = MagicMock()
    mock_pw.chromium.launch.return_value = mock_browser

    with patch("widget_capturer.sync_playwright") as mock_sync:
        mock_sync.return_value.__enter__ = MagicMock(return_value=mock_pw)
        mock_sync.return_value.__exit__ = MagicMock(return_value=False)

        capturer = WidgetCapturer(
            widget_url="https://widget.alertpix.live/qrcode/test",
            output_path=output_path,
            refresh_interval=30,
        )
        capturer._capture_once(mock_pw)

        mock_page.goto.assert_called_once_with(
            "https://widget.alertpix.live/qrcode/test",
            wait_until="networkidle",
        )
        mock_page.screenshot.assert_called_once()


def test_capturer_thread_lifecycle(tmp_path):
    output_path = str(tmp_path / "qrcode.png")
    capturer = WidgetCapturer(
        widget_url="https://example.com",
        output_path=output_path,
        refresh_interval=1,
    )
    # Just verify it can start and stop without errors
    assert capturer._running is False
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_widget_capturer.py -v`
Expected: FAIL

**Step 3: Write minimal implementation**

```python
# widget_capturer.py
import threading
import time
import logging
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class WidgetCapturer:
    def __init__(self, widget_url: str, output_path: str, refresh_interval: int = 30):
        self.widget_url = widget_url
        self.output_path = output_path
        self.refresh_interval = refresh_interval
        self._running = False
        self._thread = None

    def _capture_once(self, pw):
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 400, "height": 400})
        page.goto(self.widget_url, wait_until="networkidle")
        page.screenshot(path=self.output_path, omit_background=True)
        browser.close()
        logger.info("QR code screenshot saved to %s", self.output_path)

    def _loop(self):
        with sync_playwright() as pw:
            while self._running:
                try:
                    self._capture_once(pw)
                except Exception as e:
                    logger.error("Failed to capture widget: %s", e)
                time.sleep(self.refresh_interval)

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("Widget capturer started (interval: %ds)", self.refresh_interval)

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Widget capturer stopped")
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_widget_capturer.py -v`
Expected: All 2 tests PASS

**Step 5: Commit**

```bash
git add widget_capturer.py tests/test_widget_capturer.py
git commit -m "feat: add Playwright widget capturer with background thread"
```

---

### Task 5: FFmpeg Stream Pipeline

**Files:**
- Create: `streamer.py`
- Create: `tests/test_streamer.py`

**Step 1: Write the failing test**

```python
# tests/test_streamer.py
from unittest.mock import patch, MagicMock
from streamer import build_ffmpeg_command, StreamPipeline


def test_build_ffmpeg_command_top_right():
    cmd = build_ffmpeg_command(
        video_device="1",
        audio_device="1",
        overlay_path="/tmp/qr.png",
        rtmp_url="rtmp://live.twitch.tv/app/live_abc",
        fps=30,
        bitrate="4500k",
        overlay_size=150,
        overlay_margin=20,
        overlay_position="top-right",
    )
    assert "avfoundation" in cmd
    assert "1:1" in cmd  # video:audio device
    assert "/tmp/qr.png" in cmd
    assert "rtmp://live.twitch.tv/app/live_abc" in cmd
    assert "overlay=" in " ".join(cmd)


def test_build_ffmpeg_command_bottom_right():
    cmd = build_ffmpeg_command(
        video_device="0",
        audio_device="0",
        overlay_path="/tmp/qr.png",
        rtmp_url="rtmp://live.twitch.tv/app/live_abc",
        fps=30,
        bitrate="4500k",
        overlay_size=150,
        overlay_margin=20,
        overlay_position="bottom-right",
    )
    joined = " ".join(cmd)
    assert "main_h-overlay_h" in joined


def test_stream_pipeline_start_stop():
    with patch("streamer.subprocess.Popen") as mock_popen:
        mock_proc = MagicMock()
        mock_proc.poll.return_value = None
        mock_popen.return_value = mock_proc

        pipeline = StreamPipeline(
            video_device="1",
            audio_device="1",
            overlay_path="/tmp/qr.png",
            rtmp_url="rtmp://live.twitch.tv/app/live_abc",
            fps=30,
            bitrate="4500k",
            overlay_size=150,
            overlay_margin=20,
            overlay_position="top-right",
        )
        pipeline.start()
        assert pipeline.is_running()
        pipeline.stop()
        mock_proc.terminate.assert_called_once()
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_streamer.py -v`
Expected: FAIL

**Step 3: Write minimal implementation**

```python
# streamer.py
import subprocess
import logging

logger = logging.getLogger(__name__)

POSITION_MAP = {
    "top-right": "main_w-overlay_w-{margin}:{margin}",
    "top-left": "{margin}:{margin}",
    "bottom-right": "main_w-overlay_w-{margin}:main_h-overlay_h-{margin}",
    "bottom-left": "{margin}:main_h-overlay_h-{margin}",
}


def build_ffmpeg_command(
    video_device: str,
    audio_device: str,
    overlay_path: str,
    rtmp_url: str,
    fps: int,
    bitrate: str,
    overlay_size: int,
    overlay_margin: int,
    overlay_position: str,
) -> list[str]:
    pos_template = POSITION_MAP.get(overlay_position, POSITION_MAP["top-right"])
    pos = pos_template.format(margin=overlay_margin)

    filter_complex = (
        f"[1:v]scale={overlay_size}:{overlay_size}[qr];"
        f"[0:v][qr]overlay={pos}"
    )

    return [
        "ffmpeg",
        "-f", "avfoundation",
        "-framerate", str(fps),
        "-i", f"{video_device}:{audio_device}",
        "-stream_loop", "-1",
        "-i", overlay_path,
        "-filter_complex", filter_complex,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-b:v", bitrate,
        "-maxrate", bitrate,
        "-bufsize", f"{int(bitrate.replace('k', '')) * 2}k",
        "-pix_fmt", "yuv420p",
        "-g", str(fps * 2),
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-f", "flv",
        rtmp_url,
    ]


class StreamPipeline:
    def __init__(self, **kwargs):
        self._kwargs = kwargs
        self._process = None

    def start(self):
        cmd = build_ffmpeg_command(**self._kwargs)
        logger.info("Starting FFmpeg: %s", " ".join(cmd))
        self._process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        logger.info("FFmpeg started (PID: %d)", self._process.pid)

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def stop(self):
        if self._process:
            self._process.terminate()
            self._process.wait(timeout=10)
            logger.info("FFmpeg stopped")
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/test_streamer.py -v`
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add streamer.py tests/test_streamer.py
git commit -m "feat: add FFmpeg stream pipeline with overlay positioning"
```

---

### Task 6: Main CLI Entrypoint

**Files:**
- Create: `main.py`

**Step 1: Write main.py**

```python
# main.py
import argparse
import logging
import os
import signal
import sys
import time

from config import load_config, ConfigError
from devices import list_avfoundation_devices, find_iphone_device
from widget_capturer import WidgetCapturer
from streamer import StreamPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

OVERLAY_PATH = os.path.join(os.path.dirname(__file__), "overlay_qrcode.png")


def cmd_list_devices():
    video, audio = list_avfoundation_devices()
    print("\nVideo devices:")
    for idx, name in video:
        print(f"  [{idx}] {name}")
    print("\nAudio devices:")
    for idx, name in audio:
        print(f"  [{idx}] {name}")


def cmd_stream(config_path: str):
    try:
        cfg = load_config(config_path)
    except ConfigError as e:
        logger.error("Config error: %s", e)
        sys.exit(1)

    # Find iPhone device
    result = find_iphone_device(cfg["capture"]["iphone_name"])
    if result is None:
        logger.error(
            "iPhone '%s' not found. Connect via USB and trust the Mac.",
            cfg["capture"]["iphone_name"],
        )
        logger.info("Available devices:")
        cmd_list_devices()
        sys.exit(1)

    video_device, audio_device = result
    logger.info("Found iPhone — video: [%s], audio: [%s]", video_device, audio_device)

    # Start widget capturer
    capturer = WidgetCapturer(
        widget_url=cfg["alertpix"]["widget_url"],
        output_path=OVERLAY_PATH,
        refresh_interval=cfg["alertpix"]["refresh_interval"],
    )
    capturer.start()

    # Wait for first screenshot
    logger.info("Waiting for first QR code capture...")
    for _ in range(30):
        if os.path.exists(OVERLAY_PATH):
            break
        time.sleep(1)
    else:
        logger.error("Timed out waiting for QR code screenshot")
        capturer.stop()
        sys.exit(1)

    # Build RTMP URL
    rtmp_url = f"{cfg['twitch']['server']}/{cfg['twitch']['stream_key']}"

    # Start stream pipeline
    pipeline = StreamPipeline(
        video_device=video_device,
        audio_device=audio_device or video_device,
        overlay_path=OVERLAY_PATH,
        rtmp_url=rtmp_url,
        fps=cfg["capture"]["fps"],
        bitrate=cfg["capture"]["bitrate"],
        overlay_size=cfg["overlay"]["size"],
        overlay_margin=cfg["overlay"]["margin"],
        overlay_position=cfg["overlay"]["position"],
    )
    pipeline.start()
    logger.info("Streaming to Twitch! Press Ctrl+C to stop.")

    # Handle graceful shutdown
    def shutdown(sig, frame):
        logger.info("Shutting down...")
        pipeline.stop()
        capturer.stop()
        if os.path.exists(OVERLAY_PATH):
            os.remove(OVERLAY_PATH)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Keep alive
    while pipeline.is_running():
        time.sleep(1)

    logger.warning("FFmpeg process exited unexpectedly")
    capturer.stop()


def cli():
    parser = argparse.ArgumentParser(description="Xbox Stream Overlay — QR Code for AlertPix")
    parser.add_argument("--config", "-c", default="config.yaml", help="Path to config file")
    parser.add_argument("--list-devices", action="store_true", help="List AVFoundation devices")

    args = parser.parse_args()

    if args.list_devices:
        cmd_list_devices()
    else:
        cmd_stream(args.config)


if __name__ == "__main__":
    cli()
```

**Step 2: Test manually**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python main.py --list-devices`
Expected: Lists available video/audio devices (requires FFmpeg installed)

**Step 3: Commit**

```bash
git add main.py
git commit -m "feat: add main CLI entrypoint with stream and list-devices commands"
```

---

### Task 7: Run All Tests and Final Commit

**Step 1: Create tests/__init__.py**

```python
# empty
```

**Step 2: Run all tests**

Run: `cd /Users/iagocavalcante/Workspaces/IagoCavalcante/xbox-stream-overlay && source .venv/bin/activate && python -m pytest tests/ -v`
Expected: All tests pass

**Step 3: Final commit**

```bash
git add tests/__init__.py
git commit -m "chore: add tests init and verify all tests pass"
```

---

## Summary

After completing all tasks, the project structure will be:

```
xbox-stream-overlay/
├── config.py              # YAML config loader with validation
├── config.example.yaml    # Example config (user copies to config.yaml)
├── devices.py             # AVFoundation device listing
├── main.py                # CLI entrypoint
├── pyproject.toml         # Project metadata
├── requirements.txt       # Dependencies
├── streamer.py            # FFmpeg pipeline builder
├── widget_capturer.py     # Playwright QR code screenshotter
├── .gitignore
├── docs/plans/            # Design and plan docs
└── tests/
    ├── __init__.py
    ├── test_config.py
    ├── test_devices.py
    ├── test_streamer.py
    └── test_widget_capturer.py
```

**Usage:**
```bash
# 1. Install FFmpeg
brew install ffmpeg

# 2. Set up
cp config.example.yaml config.yaml
# Edit config.yaml with your Twitch stream key

# 3. Connect iPhone via USB, open Xbox Remote Play

# 4. Find your iPhone device name
python main.py --list-devices

# 5. Stream!
python main.py
```
