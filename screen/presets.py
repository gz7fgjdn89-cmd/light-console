"""Hue presets from the Jarvis button, and presets made on this console.

The Jarvis list recalls Hue scenes saved on Bedroom, Living room, and Office,
plus presets saved here. The editor stores a named snapshot of every lamp.
"""

import json
import math
import os
import threading
import time

import pygame

from screen import state
from screen.panel import (
    HEIGHT,
    ROOM_BORDER,
    TEXT_GREEN,
    TEXT_GREY,
    TEXT_WHITE,
    WIDTH,
    font_bri,
    font_room,
    screen,
)

# Hue's own room scenes, in the order the Hue app shows them.
# Anything else saved on a room is still listed, after these.
KNOWN_ORDER = ("Bright", "Energize", "Read", "Relax", "Dimmed", "Nightlight")
ROOM_GROUPS = {"1", "2", "3"}
PANEL = pygame.Rect(16, 42, 288, 318)
CLOSE = pygame.Rect(232, 86, 64, 28)
ROW_TOP = 118
MAKER = pygame.Rect(16, 70, 288, 276)
MAKER_CLOSE = pygame.Rect(232, 78, 64, 28)
CUSTOM_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "custom_presets.json")

# Editor chrome. The list/edit panel and the naming flow are separate so the
# lights stay reachable while a new preset is being set up.
panel = None  # None | "list" | "edit"
flow = None  # None | "naming" | "renaming" | "capture"
draft_name = ""
edit_name = ""
_custom = None
_banner_hits = []


def refresh_presets():
    """Read the saved room scenes from the bridge."""
    try:
        from bridge.hue import get_scenes

        found = {}
        for scene_id, scene in get_scenes().items():
            if scene.get("recycle") or scene.get("type") != "GroupScene":
                continue
            group = str(scene.get("group"))
            if group not in ROOM_GROUPS:
                continue
            name = scene.get("name") or "Scene"
            if name == "Concentrate":
                continue
            found.setdefault(name, []).append((group, scene_id))
        state.scenes = [
            {"name": name, "calls": calls}
            for name, calls in sorted(found.items(), key=lambda item: _sort_key(item[0]))
        ]
        state.scenes.append({"name": "All off", "off": True})
    except Exception as exc:
        print(f"Hue scenes failed: {exc}")


def _sort_key(name):
    try:
        return (0, KNOWN_ORDER.index(name))
    except ValueError:
        return (1, name.lower())


def open_presets():
    """Jarvis button. Opens the preset list, or closes it if it is already open."""
    global panel
    state.selected = None
    if panel in ("list", "edit"):
        panel = None
    state.presets_open = not state.presets_open
    if state.presets_open:
        refresh_presets()


def _menu_items():
    custom = [{"name": item["name"], "custom": True} for item in load_custom()]
    return custom + list(state.scenes)


def apply_preset(name):
    """Recall this scene, then show it on the top bar."""
    if apply_custom(name):
        state.presets_open = False
        return
    entry = next((item for item in state.scenes if item["name"] == name), None)
    if entry is None:
        return
    from screen.lights import refresh_connection

    if entry.get("off"):
        from bridge.hue import turn_all_off
        from bridge import meross

        try:
            if not meross.set_on(False):
                print("Meross All off failed")
        except Exception as exc:
            print(f"Meross All off failed: {exc}")
        try:
            turn_all_off()
        except Exception as exc:
            print(f"Hue scene failed: {exc}")
            return
        state.preset = name
        state.presets_open = False
        refresh_connection()
        return

    from bridge.hue import recall_scene

    worked = False
    for group_id, scene_id in entry["calls"]:
        try:
            recall_scene(group_id, scene_id)
            worked = True
        except Exception as exc:
            print(f"Hue scene failed: {exc}")
    if worked:
        state.preset = name
        state.presets_open = False
        refresh_connection()


def preset_at(px, py):
    for rect, name in _rows():
        if rect.collidepoint(px, py):
            return name
    return None


def _rows():
    items = _menu_items()
    return _fit(items, ROW_TOP, PANEL.bottom - 8)


def _fit(items, top, bottom):
    rows = []
    count = len(items)
    if count == 0:
        return rows
    row_h = min(36, max(26, (bottom - top) // count))
    for index, item in enumerate(items):
        rect = pygame.Rect(28, top + index * row_h, 264, row_h - 4)
        rows.append((rect, item["name"] if isinstance(item, dict) else item))
    return rows


def draw_preset_menu():
    pygame.draw.rect(screen, (8, 10, 16), PANEL)
    pygame.draw.rect(screen, ROOM_BORDER, PANEL, 2, border_radius=8)
    title = font_room.render("Presets", True, TEXT_WHITE)
    screen.blit(title, (PANEL.x + 12, PANEL.y + 12))
    if not state.controls_edit:
        pygame.draw.rect(screen, (60, 64, 78), CLOSE, border_radius=6)
        close = font_bri.render("Close", True, TEXT_WHITE)
        screen.blit(close, (CLOSE.centerx - close.get_width() // 2, CLOSE.y + 6))

    if not _menu_items():
        empty = font_bri.render("No presets yet", True, TEXT_GREY)
        screen.blit(empty, (40, 160))
        return

    for rect, name in _rows():
        active = name == (state.preset_pick if state.controls_edit else state.preset)
        if active:
            pygame.draw.rect(screen, (28, 48, 36), rect, border_radius=8)
        pygame.draw.rect(screen, TEXT_GREEN if active else (70, 76, 88), rect, 2, border_radius=8)
        draw_symbol(name, rect.x + 22, rect.centery, 11, TEXT_WHITE)
        label = font_room.render(name, True, TEXT_WHITE)
        screen.blit(label, (rect.x + 44, rect.centery - label.get_height() // 2))


def draw_active_preset(min_x, right):
    """Small mark on the top bar, ending before the settings gear."""
    if not state.preset:
        return
    symbol_r = 7
    symbol_cx = right - symbol_r
    if symbol_cx - symbol_r < min_x:
        return
    draw_symbol(state.preset, symbol_cx, 18, symbol_r, TEXT_WHITE)
    label = font_bri.render(state.preset, True, TEXT_WHITE)
    text_x = symbol_cx - symbol_r - 6 - label.get_width()
    if text_x >= min_x:
        screen.blit(label, (text_x, 12))


def draw_symbol(name, cx, cy, radius, color):
    icon = _ICONS.get(name.lower(), _icon_star)
    icon(int(cx), int(cy), radius, color)


def _icon_sun(cx, cy, radius, color):
    pygame.draw.circle(screen, color, (cx, cy), max(2, radius // 3))
    for step in range(8):
        angle = math.radians(step * 45)
        inner = radius * 0.5
        outer = radius
        start = (cx + int(math.cos(angle) * inner), cy + int(math.sin(angle) * inner))
        end = (cx + int(math.cos(angle) * outer), cy + int(math.sin(angle) * outer))
        pygame.draw.line(screen, color, start, end, 2)


def _icon_bolt(cx, cy, radius, color):
    pygame.draw.lines(
        screen,
        color,
        False,
        (
            (cx + radius // 5, cy - radius),
            (cx - radius // 2, cy + radius // 8),
            (cx, cy + radius // 8),
            (cx - radius // 5, cy + radius),
            (cx + radius // 2, cy - radius // 8),
            (cx, cy - radius // 8),
        ),
        2,
    )


def _icon_target(cx, cy, radius, color):
    pygame.draw.circle(screen, color, (cx, cy), radius, 2)
    pygame.draw.circle(screen, color, (cx, cy), max(2, radius // 3))


def _icon_book(cx, cy, radius, color):
    left = (cx - radius, cy - radius // 2)
    mid = (cx, cy - radius // 5)
    right = (cx + radius, cy - radius // 2)
    foot_l = (cx - radius, cy + radius // 2)
    foot_m = (cx, cy + radius // 3)
    foot_r = (cx + radius, cy + radius // 2)
    pygame.draw.lines(screen, color, False, (foot_l, left, mid, foot_m, foot_l), 2)
    pygame.draw.lines(screen, color, False, (foot_r, right, mid, foot_m, foot_r), 2)


def _icon_relax(cx, cy, radius, color):
    pygame.draw.arc(
        screen,
        color,
        (cx - radius, cy - radius // 2, radius * 2, radius),
        math.radians(200),
        math.radians(340),
        2,
    )
    pygame.draw.circle(screen, color, (cx - radius // 3, cy - radius // 3), max(2, radius // 5))
    pygame.draw.line(screen, color, (cx - radius, cy + radius // 2), (cx + radius, cy + radius // 2), 2)


def _icon_moon(cx, cy, radius, color):
    pygame.draw.arc(
        screen,
        color,
        (cx - radius, cy - radius, radius * 2, radius * 2),
        math.radians(40),
        math.radians(320),
        2,
    )


def _icon_dim(cx, cy, radius, color):
    pygame.draw.circle(screen, color, (cx, cy - 1), max(3, radius // 2), 2)
    pygame.draw.line(screen, color, (cx - radius, cy + radius // 2), (cx + radius // 3, cy + radius // 2), 2)


def _icon_off(cx, cy, radius, color):
    pygame.draw.circle(screen, color, (cx, cy), radius, 2)
    pygame.draw.line(
        screen,
        color,
        (cx - radius, cy + radius),
        (cx + radius, cy - radius),
        2,
    )


def _icon_star(cx, cy, radius, color):
    points = []
    for step in range(10):
        angle = math.radians(-90 + step * 36)
        dist = radius if step % 2 == 0 else radius // 2
        points.append((cx + int(math.cos(angle) * dist), cy + int(math.sin(angle) * dist)))
    pygame.draw.polygon(screen, color, points)


_ICONS = {
    "bright": _icon_sun,
    "energize": _icon_bolt,
    "concentrate": _icon_target,
    "read": _icon_book,
    "relax": _icon_relax,
    "nightlight": _icon_moon,
    "dimmed": _icon_dim,
    "all off": _icon_off,
}


def _note(text, seconds=4.5):
    state.voice_line = text
    state.voice_until = time.time() + seconds


_custom_mtime = None


def load_custom():
    global _custom, _custom_mtime
    try:
        mtime = os.path.getmtime(CUSTOM_PATH)
    except OSError:
        mtime = None
    if _custom is not None and mtime == _custom_mtime:
        return _custom
    try:
        with open(CUSTOM_PATH, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        items = raw.get("presets", raw if isinstance(raw, list) else [])
        _custom = [item for item in items if isinstance(item, dict) and item.get("name")]
    except (OSError, json.JSONDecodeError):
        _custom = []
    _custom_mtime = mtime
    return _custom


def _write_custom(items):
    global _custom, _custom_mtime
    _custom = list(items)
    tmp = CUSTOM_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"presets": _custom}, handle, indent=2)
    os.replace(tmp, CUSTOM_PATH)
    try:
        _custom_mtime = os.path.getmtime(CUSTOM_PATH)
    except OSError:
        _custom_mtime = None


def _paint(body):
    import colorsys

    on = bool(body.get("on"))
    bri = int(body.get("bri") or 0) if on else 0
    color = None
    if on and body.get("xy") and len(body["xy"]) == 2:
        from screen.lights import xy_to_rgb

        color = xy_to_rgb(float(body["xy"][0]), float(body["xy"][1]))
    elif on and "hue" in body:
        hue = int(body.get("hue") or 0) % 65536
        sat = min(int(body.get("sat") or 254), 254) / 254
        red, green, blue = colorsys.hsv_to_rgb(hue / 65536, sat, 1)
        color = (int(red * 255), int(green * 255), int(blue * 255))
    return on, bri, color


def _remember(lid, body):
    state.light_state[str(lid)] = _paint(body)


def apply_custom(name):
    """Send a saved console preset to the bridge. False if the name is not one."""
    entry = next((item for item in load_custom() if item["name"] == name), None)
    if entry is None:
        return False
    lights = dict(entry.get("lights") or {})

    def work():
        from bridge.hue import set_light

        for lid, body in lights.items():
            _remember(lid, body)
            try:
                set_light(str(lid), **body)
            except Exception:
                print("Preset recall failed")
        state.preset = name

    for lid, body in lights.items():
        _remember(lid, body)
    state.preset = name
    threading.Thread(target=work, daemon=True).start()
    return True


def _snapshot():
    from bridge.hue import get_lights

    saved = {}
    for lid, data in get_lights().items():
        bulb = data.get("state") or {}
        body = {"on": bool(bulb.get("on"))}
        if body["on"] and "bri" in bulb:
            body["bri"] = int(bulb["bri"])
        if body["on"]:
            mode = bulb.get("colormode")
            if mode == "xy" and bulb.get("xy"):
                body["xy"] = [float(bulb["xy"][0]), float(bulb["xy"][1])]
            elif mode == "hs" and "hue" in bulb:
                body["hue"] = int(bulb["hue"])
                body["sat"] = int(bulb.get("sat") or 254)
            elif mode == "ct" and "ct" in bulb:
                body["ct"] = int(bulb["ct"])
        saved[str(lid)] = body
    return saved


def toggle_maker():
    """Bottom-left tab. Opens the preset editor, or closes it."""
    global panel
    state.presets_open = False
    state.selected = None
    panel = None if panel in ("list", "edit") else "list"


def close_maker_panel():
    global panel
    if panel in ("list", "edit"):
        panel = None


def cancel_flow():
    global flow, panel
    was = flow
    flow = None
    state.voice_mode = ""
    state.preset_heard = ""
    if was == "renaming":
        panel = "edit"


def _begin_name(listening, renaming=False):
    global panel, flow
    if not listening:
        _note("Turn Jarvis on in Settings")
        return
    panel = None
    flow = "renaming" if renaming else "naming"
    state.voice_mode = "preset_name"
    state.preset_heard = ""
    _note("Say a new name" if renaming else "Say a name", seconds=12)


def save_capture():
    global flow
    name = draft_name.strip()
    if not name or flow != "capture":
        return
    flow = None

    def work():
        try:
            lights = _snapshot()
        except Exception:
            print("Preset save failed")
            _note("The lights did not answer")
            return
        items = [item for item in load_custom() if item["name"] != name]
        items.append({"name": name, "lights": lights})
        try:
            _write_custom(items)
        except OSError:
            print("Preset save failed")
            _note("Could not save")
            return
        state.preset = name
        _note(f"Saved {name}")

    _note("Saving")
    threading.Thread(target=work, daemon=True).start()


def _rename(old, new):
    if not old or not new or old == new:
        return
    items = [item for item in load_custom() if item["name"] != new]
    for item in items:
        if item["name"] == old:
            item["name"] = new
            break
    _write_custom(items)
    if state.preset == old:
        state.preset = new


def _delete(name):
    global panel, edit_name
    try:
        _write_custom([item for item in load_custom() if item["name"] != name])
    except OSError:
        _note("Could not delete")
        return
    if state.preset == name:
        state.preset = None
    edit_name = ""
    panel = "list"


def _begin_relight():
    global panel, flow, draft_name
    name = edit_name
    if not apply_custom(name):
        _note("That preset is missing")
        return
    draft_name = name
    panel = None
    flow = "capture"
    _note("Set the lights, then save", seconds=6)


def poll_spoken_name():
    """Take a name Jarvis just heard for a new or renamed preset."""
    global flow, draft_name, edit_name, panel
    if flow not in ("naming", "renaming") or not state.preset_heard:
        return
    heard = state.preset_heard
    state.preset_heard = ""
    state.voice_mode = ""
    if flow == "naming":
        draft_name = heard
        edit_name = ""
        flow = "capture"
        _note(heard)
        return
    try:
        _rename(edit_name, heard)
    except OSError:
        _note("Could not rename")
        flow = None
        panel = "edit"
        return
    edit_name = heard
    draft_name = heard
    flow = None
    panel = "edit"
    _note(heard)


def _button(rect, label, ink=TEXT_WHITE):
    pygame.draw.rect(screen, (28, 34, 44), rect, border_radius=8)
    pygame.draw.rect(screen, (70, 76, 88), rect, 2, border_radius=8)
    font = font_room if rect.h >= 36 else font_bri
    text = font.render(label, True, ink)
    screen.blit(text, (rect.centerx - text.get_width() // 2, rect.centery - text.get_height() // 2))


def draw_maker():
    if panel == "list":
        _draw_maker_list()
    elif panel == "edit":
        _draw_maker_edit()


def _draw_maker_list():
    pygame.draw.rect(screen, (8, 10, 16), MAKER, border_radius=8)
    pygame.draw.rect(screen, ROOM_BORDER, MAKER, 2, border_radius=8)
    title = font_room.render("Make a preset", True, TEXT_WHITE)
    screen.blit(title, (MAKER.x + 12, MAKER.y + 10))
    pygame.draw.rect(screen, (60, 64, 78), MAKER_CLOSE, border_radius=6)
    close = font_bri.render("Close", True, TEXT_WHITE)
    screen.blit(close, (MAKER_CLOSE.centerx - close.get_width() // 2, MAKER_CLOSE.y + 6))
    items = [{"name": "New"}] + [{"name": item["name"]} for item in load_custom()]
    font = font_room if len(items) <= 6 else font_bri
    for rect, name in _fit(items, MAKER.y + 48, MAKER.bottom - 8):
        if name == "New":
            pygame.draw.rect(screen, (24, 48, 40), rect, border_radius=8)
            pygame.draw.rect(screen, TEXT_GREEN, rect, 2, border_radius=8)
        else:
            pygame.draw.rect(screen, (70, 76, 88), rect, 2, border_radius=8)
        label = font.render(name, True, TEXT_WHITE)
        screen.blit(label, (rect.x + 12, rect.centery - label.get_height() // 2))


def _draw_maker_edit():
    pygame.draw.rect(screen, (8, 10, 16), MAKER, border_radius=8)
    pygame.draw.rect(screen, ROOM_BORDER, MAKER, 2, border_radius=8)
    title = font_room.render(edit_name[:18] or "Preset", True, TEXT_WHITE)
    screen.blit(title, (MAKER.x + 12, MAKER.y + 10))
    pygame.draw.rect(screen, (60, 64, 78), MAKER_CLOSE, border_radius=6)
    close = font_bri.render("Close", True, TEXT_WHITE)
    screen.blit(close, (MAKER_CLOSE.centerx - close.get_width() // 2, MAKER_CLOSE.y + 6))
    labels = ("Change lights", "Rename", "Delete")
    top = MAKER.y + 56
    for index, label in enumerate(labels):
        rect = pygame.Rect(28, top + index * 48, 264, 40)
        ink = (220, 90, 90) if label == "Delete" else TEXT_WHITE
        _button(rect, label, ink)


def draw_maker_banner():
    """Name prompt or Save while the lights are being arranged."""
    global _banner_hits
    _banner_hits = []
    if panel in ("list", "edit") or flow not in ("naming", "renaming", "capture"):
        return
    left = 82
    rect = pygame.Rect(left, HEIGHT - 92, WIDTH - left - 8, 34)
    pygame.draw.rect(screen, (12, 22, 32), rect, border_radius=16)
    pygame.draw.rect(screen, (80, 170, 230), rect, 1, border_radius=16)
    if flow == "capture":
        label = font_bri.render(draft_name[:14], True, TEXT_WHITE)
        screen.blit(label, (rect.x + 10, rect.centery - label.get_height() // 2))
        save = pygame.Rect(rect.right - 96, rect.y + 4, 46, 26)
        cancel = pygame.Rect(rect.right - 46, rect.y + 4, 40, 26)
        _button(save, "Save", TEXT_GREEN)
        _button(cancel, "No", TEXT_GREY)
        _banner_hits.append((save, "save"))
        _banner_hits.append((cancel, "cancel"))
        return
    prompt = "Say a new name" if flow == "renaming" else "Say a name"
    label = font_bri.render(prompt, True, TEXT_WHITE)
    screen.blit(label, (rect.x + 10, rect.centery - label.get_height() // 2))
    cancel = pygame.Rect(rect.right - 46, rect.y + 4, 40, 26)
    _button(cancel, "No", TEXT_GREY)
    _banner_hits.append((cancel, "cancel"))


def handle_maker_tap(px, py, listening):
    """Editor taps. True when the tap should not reach the rooms."""
    global panel, edit_name
    if panel is None and flow in ("naming", "renaming", "capture"):
        for rect, action in _banner_hits:
            if rect.collidepoint(px, py):
                if action == "save":
                    save_capture()
                else:
                    cancel_flow()
                return True
    if panel == "list":
        if MAKER_CLOSE.inflate(8, 8).collidepoint(px, py):
            panel = None
            return True
        items = [{"name": "New"}] + [{"name": item["name"]} for item in load_custom()]
        for rect, name in _fit(items, MAKER.y + 48, MAKER.bottom - 8):
            if rect.collidepoint(px, py):
                if name == "New":
                    _begin_name(listening, renaming=False)
                else:
                    edit_name = name
                    panel = "edit"
                return True
        if not MAKER.collidepoint(px, py):
            panel = None
        return True
    if panel == "edit":
        if MAKER_CLOSE.inflate(8, 8).collidepoint(px, py):
            panel = "list"
            return True
        top = MAKER.y + 56
        choices = ("lights", "rename", "delete")
        for index, action in enumerate(choices):
            rect = pygame.Rect(28, top + index * 48, 264, 40)
            if rect.collidepoint(px, py):
                if action == "lights":
                    _begin_relight()
                elif action == "rename":
                    _begin_name(listening, renaming=True)
                else:
                    _delete(edit_name)
                return True
        if not MAKER.collidepoint(px, py):
            panel = "list"
        return True
    return False
