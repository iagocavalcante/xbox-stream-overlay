import os
import yaml


class ConfigError(Exception):
    pass


WIDGET_DEFAULTS = {
    "width": 400,
    "height": 400,
    "position": "top-right",
    "margin": 20,
    "refresh_interval": 30,
}


def load_config(path: str) -> dict:
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")

    with open(path) as f:
        cfg = yaml.safe_load(f) or {}

    # Validate twitch
    if "twitch" not in cfg:
        raise ConfigError("Missing config section: twitch")
    for key in ["stream_key", "server"]:
        if key not in cfg["twitch"]:
            raise ConfigError(f"Missing required config key: twitch.{key}")

    # Validate and apply defaults to widgets
    if "widgets" not in cfg or not cfg["widgets"]:
        raise ConfigError("Missing config section: widgets (need at least one widget)")
    for i, widget in enumerate(cfg["widgets"]):
        if "url" not in widget:
            raise ConfigError(f"Widget {i} missing required key: url")
        for key, default in WIDGET_DEFAULTS.items():
            widget.setdefault(key, default)

    # Validate capture
    if "capture" not in cfg:
        raise ConfigError("Missing config section: capture")
    cfg["capture"].setdefault("source", "iphone")
    if cfg["capture"]["source"] not in ("iphone", "screen"):
        raise ConfigError("capture.source must be 'iphone' or 'screen'")
    cfg["capture"].setdefault("screen_device", "Capture screen 0")
    cfg["capture"].setdefault("fps", 30)
    cfg["capture"].setdefault("bitrate", "4500k")

    return cfg
