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
