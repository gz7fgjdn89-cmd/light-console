"""Hue bridge settings.

The bridge address and API key stay on the Pi in
~/.config/light-console/hue.env. That file is not part of the repository.
"""

import os

ENV_PATH = os.path.expanduser("~/.config/light-console/hue.env")


def _load_env():
    data = {}
    try:
        with open(ENV_PATH, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                data[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return data


_raw = _load_env()
BRIDGE_IP = _raw.get("HUE_BRIDGE_IP", "")
API_KEY = _raw.get("HUE_API_KEY", "")
