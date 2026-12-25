#!/usr/bin/env python3
"""Meross connectivity checklist for the light console.

Reads ~/.config/light-console/meross.env. Never prints the password.
Run:  python3 scripts/meross_diag.py
"""

import asyncio
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
ENV_PATH = os.path.expanduser("~/.config/light-console/meross.env")


def load_env():
    data = {}
    with open(ENV_PATH, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def step(title):
    print(f"\n=== {title} ===")


async def main():
    import logging
    import subprocess

    logging.getLogger("meross_iot").setLevel(logging.CRITICAL)

    step("1. Config keys (no secrets)")
    cfg = load_env()
    for key in ("MEROSS_EMAIL", "MEROSS_API", "MEROSS_PLUG_NAME", "MEROSS_LAN_IP"):
        val = cfg.get(key, "")
        if key == "MEROSS_EMAIL" and val:
            val = val[:3] + "***" + val[val.find("@") :] if "@" in val else "(set)"
        print(f"  {key}={val or '(missing)'}")
    print(f"  MEROSS_PASSWORD={'set' if cfg.get('MEROSS_PASSWORD') else 'MISSING'}")

    lan = cfg.get("MEROSS_LAN_IP") or ""
    step("2. Ping plug on LAN")
    if not lan:
        print("  SKIP: no MEROSS_LAN_IP")
    else:
        rc = subprocess.call(
            ["ping", "-c", "2", "-W", "1", lan],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"  ping {lan}: {'OK' if rc == 0 else 'FAIL'}")
        try:
            import urllib.request

            urllib.request.urlopen(f"http://{lan}/", timeout=2)
            print("  http GET /: responded")
        except Exception as exc:
            print(f"  http GET /: {type(exc).__name__} (404/empty is still OK if host is up)")

    step("3. Cloud login + discovery")
    from meross_iot.http_api import MerossHttpClient
    from meross_iot.manager import MerossManager, TransportMode

    api = cfg.get("MEROSS_API", "")
    if api and not api.startswith("http"):
        api = f"https://{api}"
    t0 = time.time()
    http = await MerossHttpClient.async_from_user_password(
        email=cfg["MEROSS_EMAIL"],
        password=cfg["MEROSS_PASSWORD"],
        api_base_url=api,
    )
    print(f"  login OK in {time.time() - t0:.2f}s  api={api}")
    mgr = MerossManager(http_client=http)
    mgr.default_transport_mode = TransportMode.LAN_HTTP_FIRST
    await mgr.async_init()
    await mgr.async_device_discovery()
    await asyncio.sleep(2)
    devices = mgr.find_devices()
    print(f"  devices found: {len(devices)}")
    for dev in devices:
        print(f"    - {dev.name!r} type={getattr(dev, 'type', '?')} online={dev.online_status}")

    wanted = (cfg.get("MEROSS_PLUG_NAME") or "").lower()
    dev = next((d for d in devices if wanted and wanted in (d.name or "").lower()), None)
    if dev is None and devices:
        dev = devices[0]
        print(f"  WARN: name {wanted!r} not matched; using {dev.name!r}")
    if dev is None:
        print("  FAIL: no device")
        mgr.close()
        await http.async_logout()
        return 1

    step("4. async_update (fills LAN IP + MAC for encryption)")
    try:
        t0 = time.time()
        await asyncio.wait_for(dev.async_update(), timeout=6)
        print(f"  update OK in {time.time() - t0:.2f}s")
    except Exception as exc:
        print(f"  update FAIL: {type(exc).__name__}: {exc}")
    if lan and getattr(dev, "_inner_ip", None) is None:
        dev._inner_ip = lan
        print(f"  pinned _inner_ip={lan}")
    print(f"  lan_ip={dev.lan_ip!r}")
    print(f"  mac_set={bool(getattr(dev, 'mac_address', None))}")
    print(f"  encrypt={dev.support_encryption()}")
    try:
        on = dev.is_on(0)
    except Exception as exc:
        on = f"error {type(exc).__name__}"
    print(f"  is_on={on}")

    step("5. Toggle via LAN only")
    mgr.default_transport_mode = TransportMode.LAN_HTTP_FIRST
    try:
        target = not bool(dev.is_on(0))
        t0 = time.time()
        if target:
            await asyncio.wait_for(dev.async_turn_on(channel=0, timeout=4), timeout=5)
        else:
            await asyncio.wait_for(dev.async_turn_off(channel=0, timeout=4), timeout=5)
        print(f"  LAN {'on' if target else 'off'} OK in {time.time() - t0:.2f}s  is_on={dev.is_on(0)}")
    except Exception as exc:
        print(f"  LAN FAIL: {type(exc).__name__}: {exc}")

    step("6. Toggle via MQTT cloud only")
    mgr.default_transport_mode = TransportMode.MQTT_ONLY
    try:
        target = not bool(dev.is_on(0))
        t0 = time.time()
        if target:
            await asyncio.wait_for(dev.async_turn_on(channel=0, timeout=6), timeout=8)
        else:
            await asyncio.wait_for(dev.async_turn_off(channel=0, timeout=6), timeout=8)
        print(f"  MQTT {'on' if target else 'off'} OK in {time.time() - t0:.2f}s  is_on={dev.is_on(0)}")
    except Exception as exc:
        print(f"  MQTT FAIL: {type(exc).__name__}: {exc}")

    step("7. Other ui.py processes")
    try:
        out = subprocess.check_output(["pgrep", "-af", "python3 -u ui.py"], text=True)
        print(out.strip() or "  none")
    except subprocess.CalledProcessError:
        print("  none")

    mgr.close()
    await http.async_logout()
    print("\nDone. Paste this whole output into chat.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
