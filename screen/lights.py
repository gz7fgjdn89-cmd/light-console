"""Lamp color, glow, and updates sent to the Hue bridge."""

import colorsys
import threading
import time

import pygame

from screen import state
from screen.panel import ON_YELLOW, TEXT_GREEN, TEXT_GREY, TEXT_WHITE, font_bri, screen

bri_jobs = {}
group_job = {"pct": None, "seq": 0}
color_job = {"lid": None, "hue": None, "sat": None, "bri": None, "rgb": None, "seq": 0}
bri_lock = threading.Lock()


def xy_to_rgb(x, y):
    """The Hue app writes color as xy. That value is what changes when the color changes."""
    if y <= 0:
        return ON_YELLOW
    z = 1.0 - x - y
    big_y = 1.0
    big_x = (big_y / y) * x
    big_z = (big_y / y) * z
    red = big_x * 1.656492 - big_y * 0.354851 - big_z * 0.255038
    green = -big_x * 0.707196 + big_y * 1.655397 + big_z * 0.036152
    blue = big_x * 0.051713 - big_y * 0.121364 + big_z * 1.011530

    def correct(channel):
        channel = max(0.0, channel)
        if channel <= 0.0031308:
            return channel * 12.92
        return 1.055 * (channel ** (1 / 2.4)) - 0.055

    red, green, blue = correct(red), correct(green), correct(blue)
    peak = max(red, green, blue, 0.0001)
    return tuple(max(0, min(255, int(channel / peak * 255))) for channel in (red, green, blue))


def lamp_color(reading):
    """Color for bulbs in a color mode. White and candle lamps return nothing."""
    mode = reading.get("colormode")
    if mode == "xy" and reading.get("xy"):
        x, y = reading["xy"]
        return xy_to_rgb(float(x), float(y))
    if mode == "hs" and "hue" in reading:
        hue = int(reading.get("hue") or 0) % 65536
        sat = min(int(reading.get("sat") or 0), 254) / 254
        red, green, blue = colorsys.hsv_to_rgb(hue / 65536, sat, 1)
        return (int(red * 255), int(green * 255), int(blue * 255))
    return None


def lamp_reading(reading):
    return (
        bool(reading.get("on")),
        int(reading.get("bri") or 0),
        lamp_color(reading),
    )


def refresh_connection():
    """Read each lamp from the Hue hub and record whether it is on."""
    try:
        from bridge.hue import get_lights

        lights = get_lights()
        latest = {}
        for lid, data in lights.items():
            bulb = data.get("state", {})
            latest[lid] = lamp_reading(bulb)
            # Device-only name. The Hue bridge keeps its own lamp name.
            state.light_names[lid] = "Ferdis lamp" if lid == "17" else data.get("name", lid)
            state.light_caps[lid] = {
                "on": "on" in bulb,
                "bri": "bri" in bulb,
                "color": "hue" in bulb or "xy" in bulb,
            }
        changed = latest != state.light_state
        state.light_state = latest
        state.online = sum(1 for data in lights.values() if data["state"].get("reachable"))
        state.total = len(lights)
        state.connected = True
        return changed
    except Exception:
        state.connected = False
        return False


def send_state(lid, payload, on, bri, color=None, set_color=False):
    try:
        from bridge.hue import set_light
        set_light(lid, **payload)
    except Exception as exc:
        print(f"Hue update failed: {exc}")
        return
    prev = state.light_state.get(lid, (False, 0, None))
    state.light_state[lid] = (on, bri, color if set_color else prev[2])


def queue_brightness(lid, bri, on=None):
    """Remember the latest slider value for this lamp. A background thread tells the bridge."""
    if on is None:
        on = bri > 0
    with bri_lock:
        job = bri_jobs.setdefault(lid, {"seq": 0})
        job["bri"] = bri
        job["on"] = on
        job["seq"] += 1


def queue_color(lid, hue, sat, bri, rgb):
    """Remember the latest dial color. The same background thread sends it."""
    with bri_lock:
        color_job["lid"] = lid
        color_job["hue"] = hue
        color_job["sat"] = sat
        color_job["bri"] = bri
        color_job["rgb"] = rgb
        color_job["seq"] += 1


def brightness_sender():
    seen_bri = {}
    seen_color = 0
    seen_group = 0
    while True:
        time.sleep(0.08)
        with bri_lock:
            pending = [
                (lid, job["bri"], job["on"], job["seq"])
                for lid, job in bri_jobs.items()
            ]
            color = dict(color_job)
            group_pct, group_seq = group_job["pct"], group_job["seq"]
        if group_pct is not None and group_seq != seen_group:
            seen_group = group_seq
            _send_group_brightness(group_pct)
        for lid, bri, on, seq in pending:
            if seen_bri.get(lid) == seq:
                continue
            seen_bri[lid] = seq
            payload = {"on": on}
            if on:
                payload["bri"] = max(1, bri)
            send_state(lid, payload, on, bri if on else 0)
        if color["lid"] and color["seq"] != seen_color:
            seen_color = color["seq"]
            send_state(
                color["lid"],
                {"on": True, "hue": color["hue"], "sat": color["sat"], "bri": color["bri"]},
                True,
                color["bri"],
                color["rgb"],
                set_color=True,
            )


def draw_aura(center, bri, spread, color):
    level = max(0, min(bri, 254)) / 254
    radius = max(6, int(round((9 + level * spread) * 0.75)))
    alpha = int(40 + level * 180)
    alpha = max(0, min(220, alpha))
    size = radius * 2 + 2
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    mid = radius + 1
    pygame.draw.circle(glow, (*color, alpha // 3), (mid, mid), radius)
    pygame.draw.circle(glow, (*color, alpha), (mid, mid), max(3, int(radius * 0.55)))
    screen.blit(glow, (center[0] - mid, center[1] - mid))


def draw_lamp(lid, center, spread, off_dim=False, label_at=None, radius=7):
    on, bri, color = state.light_state.get(lid, (False, 0, None))
    ink = color if color else ON_YELLOW
    if on:
        draw_aura(center, bri, spread, ink)
        pygame.draw.circle(screen, ink, center, radius)
    elif off_dim:
        pygame.draw.circle(screen, (42, 46, 54), center, radius)
        pygame.draw.circle(screen, (110, 114, 124), center, radius, 2)
    else:
        pygame.draw.circle(screen, (255, 255, 255), center, radius, 2)
    pct = int(round(bri / 254 * 100))
    label = "off" if not on or pct == 0 else str(pct)
    text = font_bri.render(label, True, TEXT_WHITE if on else TEXT_GREY)
    screen.blit(text, label_at or (center[0] + radius + 4, center[1] - 7))
    if lid in state.control_pick:
        pygame.draw.circle(screen, ON_YELLOW, center, radius + 6, 2)
    elif lid == state.selected:
        pygame.draw.circle(screen, TEXT_GREEN, center, radius + 5, 2)


def _send_group_brightness(steps):
    """Tell the hub. The screen is already showing this value."""
    steps = max(0, min(100, int(steps)))
    bri = int(steps / 100 * 254)
    on = bri > 0
    from bridge.hue import set_group
    try:
        if on:
            set_group(0, on=True, bri=bri)
        else:
            set_group(0, on=False)
    except Exception as exc:
        print(f"Hue update failed: {exc}")


def _level_from_volts(volts):
    """Slider voltage, 0–3.3 V. The last 5% at either end is fully off or fully on."""
    pct = max(0.0, min(1.0, volts / 3.3))
    if pct <= 0.05:
        pct = 0.0
    elif pct >= 0.95:
        pct = 1.0
    return pct


def apply_level_to(lids, pct):
    """Set the same 0–1 level on every assigned light. Meross is on/off only."""
    pct = max(0.0, min(1.0, float(pct)))
    bri = int(round(pct * 254))
    on = bri > 0
    for lid in lids:
        if lid == "meross":
            from bridge import meross

            if pct <= 0.05:
                meross.set_on(False)
            elif pct >= 0.95:
                meross.set_on(True)
            continue
        prev = state.light_state.get(lid, (False, 0, None))
        state.light_state[lid] = (on, bri if on else prev[1], prev[2])
        if state.selected == lid:
            state.menu_bri = max(1, bri)
        queue_brightness(lid, bri, on)


def note_hardware_slider(lid, volts):
    """Slider voltage dims one Hue lamp, or every light in a list."""
    lids = lid if isinstance(lid, (list, tuple)) else [lid]
    apply_level_to(lids, _level_from_volts(volts))


def set_brightness_from_steps(steps, lids=None):
    """Map a 0–100 level onto the assigned lamps.

    The picture updates immediately. The hub gets the latest value only,
    so a fast spin does not wait on every step.
    """
    steps = max(0, min(100, int(steps)))
    if lids is None:
        lids = list(state.light_state)
    apply_level_to(lids, steps / 100.0)
    state.encoder_steps = steps