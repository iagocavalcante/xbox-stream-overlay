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
