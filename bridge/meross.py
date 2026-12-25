"""Meross smart plug.

Cloud is used only to log in and for the first status update (needs MAC for
LAN encryption). After that, on/off goes straight to the plug on Wi‑Fi.
"""

import asyncio
import logging
import os
import threading
import time

from screen import state

ENV_PATH = os.path.expanduser("~/.config/light-console/meross.env")
_loop = None
_thread = None
_device = None
_manager = None
_http = None
_ready = False
_wanted_name = ""
_lan_ip = ""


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


def _config():
    raw = _load_env()
    email = raw.get("MEROSS_EMAIL", "")
    password = raw.get("MEROSS_PASSWORD", "")
    api = raw.get("MEROSS_API", "https://iotx-eu.meross.com")
    name = raw.get("MEROSS_PLUG_NAME", "")
    lan = raw.get("MEROSS_LAN_IP", "")
    if api and not api.startswith("http"):
        api = f"https://{api}"
    return email, password, api, name, lan


def _plug_on(dev):
    if dev is None:
        return None
    status = getattr(dev, "_channel_togglex_status", None) or {}
    if 0 in status:
        return bool(status[0])
    if getattr(dev, "_last_full_update_ts", None) is None:
        return None
    reader = getattr(dev, "is_on", None)
    if not callable(reader):
        return None
    try:
        return reader(0)
    except Exception:
        return None


def _apply_state(on):
    if on is None:
        return
    state.meross_on = bool(on)
    state.meross_online = True


def _match_name(dev, wanted):
    if not wanted:
        return True
    low = wanted.lower()
    name = (dev.name or "").lower()
    return low in name or name in low


def _lan_ready(dev):
    """Encrypted LAN needs IP and MAC. Without MAC, meross_iot crashes on LAN."""
    if dev is None:
        return False
    if getattr(dev, "_inner_ip", None) is None and _lan_ip:
        dev._inner_ip = _lan_ip
    return bool(getattr(dev, "lan_ip", None) and getattr(dev, "mac_address", None))


def _use_lan(manager, enabled):
    from meross_iot.manager import TransportMode

    manager.default_transport_mode = (
        TransportMode.LAN_HTTP_FIRST if enabled else TransportMode.MQTT_ONLY
    )


async def _on_push(namespace, data, device_internal_id):
    reading = _plug_on(_device)
    if reading is not None:
        _apply_state(reading)


async def _find(manager, wanted):
    from meross_iot.model.enums import OnlineStatus

    await manager.async_device_discovery()
    devices = manager.find_devices()
    if wanted:
        devices = [d for d in devices if _match_name(d, wanted)]
    else:
        devices = [d for d in devices if callable(getattr(d, "async_turn_on", None))] or devices
    online = [d for d in devices if d.online_status == OnlineStatus.ONLINE]
    return (online or devices or [None])[0]


async def _close():
    global _device, _manager, _http, _ready
    _ready = False
    _device = None
    if _manager is not None:
        try:
            _manager.close()
        except Exception:
            pass
        _manager = None
    if _http is not None:
        try:
            await _http.async_logout()
        except Exception:
            pass
        _http = None


async def _connect():
    global _device, _manager, _http, _ready, _wanted_name, _lan_ip
    _ready = False
    state.meross_online = False
    from meross_iot.http_api import MerossHttpClient
    from meross_iot.manager import MerossManager

    logging.getLogger("meross_iot").setLevel(logging.ERROR)

    email, password, api, name, lan = _config()
    _wanted_name = name
    _lan_ip = lan
    if not email or not password:
        raise RuntimeError("Missing MEROSS_EMAIL or MEROSS_PASSWORD in meross.env")

    _http = await MerossHttpClient.async_from_user_password(
        email=email, password=password, api_base_url=api
    )
    _manager = MerossManager(http_client=_http)
    # First update must use MQTT. LAN before MAC raises TypeError in the library.
    _use_lan(_manager, False)
    await _manager.async_init()
    await asyncio.sleep(2.0)

    dev = await _find(_manager, _wanted_name)
    if dev is None:
        raise RuntimeError("No Meross plug found for that account or name")
    _device = dev
    try:
        dev.register_push_notification_handler_coroutine(_on_push)
    except Exception:
        pass

    if _lan_ip and getattr(dev, "_inner_ip", None) is None:
        dev._inner_ip = _lan_ip

    updated = False
    for attempt in range(3):
        try:
            await asyncio.wait_for(dev.async_update(), timeout=6.0)
            updated = True
            break
        except Exception as exc:
            print(f"Meross update try {attempt + 1}: {type(exc).__name__}")
            await asyncio.sleep(1.0)

    if _lan_ip and getattr(dev, "_inner_ip", None) is None:
        dev._inner_ip = _lan_ip

    if _lan_ready(dev):
        _use_lan(_manager, True)
        print(f"Meross: direct LAN {dev.lan_ip}")
    else:
        _use_lan(_manager, False)
        print(
            "Meross: cloud only "
            f"(lan_ip={getattr(dev, 'lan_ip', None)!r} mac={bool(getattr(dev, 'mac_address', None))} update={updated})"
        )

    reading = _plug_on(dev)
    if reading is not None:
        _apply_state(reading)
    try:
        dev.default_command_timeout = 4.0
    except Exception:
        pass
    _ready = True
    state.meross_online = True


async def _set_on(on):
    if _device is None or _manager is None:
        raise RuntimeError("Meross plug not found")
    # Never attempt LAN without MAC — library TypeError, then slow MQTT retry.
    _use_lan(_manager, _lan_ready(_device))
    path = "lan" if _lan_ready(_device) else "cloud"
    t0 = time.time()
    if on:
        await _device.async_turn_on(channel=0, timeout=4.0)
    else:
        await _device.async_turn_off(channel=0, timeout=4.0)
    _apply_state(on)
    print(f"Meross {path} {'on' if on else 'off'} {time.time() - t0:.2f}s")


def _ensure_loop():
    global _loop, _thread

    async def _main():
        # Console 1 starts before Wi-Fi. Keep trying until the plug answers.
        while True:
            try:
                await _connect()
                # Keep the asyncio loop alive so toggles from the UI thread can run.
                while _ready:
                    await asyncio.sleep(30)
                    if _device is None:
                        break
                    try:
                        await asyncio.wait_for(_device.async_update(), timeout=6.0)
                        reading = _plug_on(_device)
                        if reading is not None:
                            _apply_state(reading)
                        else:
                            state.meross_online = False
                    except Exception as exc:
                        print(f"Meross lost the plug: {type(exc).__name__}")
                        state.meross_online = False
                        break
            except Exception as exc:
                print(f"Meross: {type(exc).__name__}")
                state.meross_online = False
            await _close()
            await asyncio.sleep(5)

    def runner():
        global _loop
        _loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_loop)
        try:
            _loop.run_until_complete(_main())
        except Exception as exc:
            print(f"Meross: {type(exc).__name__}")
            state.meross_online = False
        finally:
            if _manager is not None:
                _manager.close()

    if _thread is None or not _thread.is_alive():
        _thread = threading.Thread(target=runner, name="meross", daemon=True)
        _thread.start()


def start():
    _ensure_loop()


def _submit(coro):
    if _loop is None or not _ready:
        print("Meross: not ready yet")
        return False
    future = asyncio.run_coroutine_threadsafe(coro, _loop)

    def finished(done):
        try:
            done.result()
        except Exception as exc:
            print(f"Meross command failed: {type(exc).__name__}")

    future.add_done_callback(finished)
    return True


def set_on(on):
    on = bool(on)
    if not _ready:
        print("Meross: not ready yet")
        return False
    state.meross_on = on
    print(f"Meross tap → {'on' if on else 'off'}", flush=True)
    return _submit(_set_on(on))


def toggle():
    return set_on(not state.meross_on)


def refresh():
    if not _ready:
        state.meross_online = False
        return
    reading = _plug_on(_device)
    if reading is not None:
        _apply_state(reading)
