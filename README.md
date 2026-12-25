# Console 1

Console 1 is a Raspberry Pi 5 light console. It draws on a Waveshare 3.5 inch SPI panel, starts by itself after power-on, and controls Hue lamps plus one Meross plug.

The wake word is **Jarvis**.

## Layout

| Path | What it is |
| --- | --- |
| `ui.py` | Main screen program |
| `ui_settings.json` | Saved screen and control settings |
| `voice_phrases.json` | Extra spoken sentences |
| `custom_presets.json` | Saved presets |
| `Ferdi_logo.svg`, `Ferdi_logo.png` | Start and sleep logo |
| `bridge/` | Hue and Meross connections |
| `screen/` | Panel drawing, lights, presets, fan |
| `voice/` | Wake word and spoken commands |
| `voice/vosk-model-small-en-us-0.15/` | Offline speech model |
| `scripts/` | Start, shutdown blanking, and hardware checks |
| `overlays/` | Device-tree files for the panel and microphone |
| `systemd/` | Boot services |
| `config/` | Example secret files |
| `docs/` | Wiring and Pi setup |

## Secrets

Hue and Meross logins stay on the Pi, outside this repository:

- `~/.config/light-console/hue.env`
- `~/.config/light-console/meross.env`

Copy the examples in `config/` and fill in the real values. Do not commit those files.

## Run

On the Pi, from a terminal:

```bash
python3 ui.py
```

After boot, `console1.service` starts the same program. See [docs/setup.md](docs/setup.md).

## Hardware

Wiring is listed in [docs/hardware.md](docs/hardware.md). Use 3.3 V only.
