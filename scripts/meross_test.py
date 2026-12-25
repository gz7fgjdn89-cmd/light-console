#!/usr/bin/env python3
"""One-off Meross plug test. Reads ~/.config/light-console/meross.env only."""

import asyncio
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)


def _load_env():
    path = os.path.expanduser("~/.config/light-console/meross.env")
    data = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data


async def main():
    from meross_iot.http_api import MerossHttpClient
    from meross_iot.manager import MerossManager

    cfg = _load_env()
    email = cfg.get("MEROSS_EMAIL")
    password = cfg.get("MEROSS_PASSWORD")
    api = cfg.get("MEROSS_API", "https://iotx-eu.meross.com")
    wanted = cfg.get("MEROSS_PLUG_NAME", "")
    if api and not api.startswith("http"):
        api = f"https://{api}"
    if not email or not password:
        print("FAIL: set MEROSS_EMAIL and MEROSS_PASSWORD in meross.env")
        return 1

    http = await MerossHttpClient.async_from_user_password(
        email=email, password=password, api_base_url=api
    )
    manager = MerossManager(http_client=http)
    await manager.async_init()
    await manager.async_device_discovery()
    devices = manager.find_devices()
    print(f"Found {len(devices)} device(s) on this account:")
    for dev in devices:
        print(f"  - {dev.name!r} type={getattr(dev, 'type', '?')}")

    dev = None
    if wanted:
        low = wanted.lower()
        for item in devices:
            if low in (item.name or "").lower():
                dev = item
                break
    if dev is None and devices:
        for item in devices:
            if hasattr(item, "async_turn_on"):
                dev = item
                break
    if dev is None:
        print("FAIL: no matching plug. Fix MEROSS_PLUG_NAME in meross.env")
        manager.close()
        await http.async_logout()
        return 1

    print(f"Using plug: {dev.name!r}")
    await dev.async_update()
    print(f"State now: {'on' if dev.is_on else 'off'}")
    print("Turning on…")
    await dev.async_turn_on(channel=0)
    await asyncio.sleep(2)
    await dev.async_update()
    print(f"State: {'on' if dev.is_on else 'off'}")
    print("Turning off…")
    await dev.async_turn_off(channel=0)
    await asyncio.sleep(2)
    await dev.async_update()
    print(f"State: {'on' if dev.is_on else 'off'}")
    print("OK")
    manager.close()
    await http.async_logout()
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    raise SystemExit(asyncio.run(main()))