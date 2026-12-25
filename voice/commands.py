"""Turn a spoken command into Hue updates."""

import json
import os
import re

from screen import state

PHRASES_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "voice_phrases.json")
_phrases = {}
_phrases_mtime = None

ROOMS = {
    "living": ("4", "9"),
    "bedroom": ("12", "13"),
    "office": ("14", "15"),
}
LABELS = {
    "living": "Living room",
    "bedroom": "Bedroom",
    "office": "Office",
    "all": "All lights",
    "lamp": "Ferdis lamp",
}
# Hue hues, 0-65535. Names people actually say.
COLORS = {
    "red": 0,
    "orange": 5000,
    "yellow": 14000,
    "green": 25600,
    "cyan": 36000,
    "blue": 46920,
    "purple": 50000,
    "violet": 50000,
    "pink": 56000,
    "magenta": 56000,
}
# Longer phrases first so "color lamp 2" wins over a room word.
# The speech model cannot spell Ferdis, so the names it actually writes are
# listed too: thirties, furries, ferris, and color lamp.
LIGHT_ALIASES = (
    (("ferdis", "lamp"), ("17",), "Ferdis lamp"),
    (("ferdi", "lamp"), ("17",), "Ferdis lamp"),
    (("freddie", "lamp"), ("17",), "Ferdis lamp"),
    (("ferdinand", "lamp"), ("17",), "Ferdis lamp"),
    (("ferris", "lamp"), ("17",), "Ferdis lamp"),
    (("thirties", "lamp"), ("17",), "Ferdis lamp"),
    (("thirties", "light"), ("17",), "Ferdis lamp"),
    (("furries", "lamp"), ("17",), "Ferdis lamp"),
    (("furries", "light"), ("17",), "Ferdis lamp"),
    (("ferdis",), ("17",), "Ferdis lamp"),
    (("ferdi",), ("17",), "Ferdis lamp"),
    (("freddie",), ("17",), "Ferdis lamp"),
    (("ferdinand",), ("17",), "Ferdis lamp"),
    (("ferris",), ("17",), "Ferdis lamp"),
    (("thirties",), ("17",), "Ferdis lamp"),
    (("furries",), ("17",), "Ferdis lamp"),
    (("color", "lamp", "2"), ("17",), "Ferdis lamp"),
    (("colour", "lamp", "2"), ("17",), "Ferdis lamp"),
    (("color", "lamp", "to"), ("17",), "Ferdis lamp"),
    (("colour", "lamp", "to"), ("17",), "Ferdis lamp"),
    (("color", "lamp", "too"), ("17",), "Ferdis lamp"),
    (("lamp", "2"), ("17",), "Ferdis lamp"),
    (("color", "lamp"), ("17",), "Ferdis lamp"),
    (("colour", "lamp"), ("17",), "Ferdis lamp"),
    (("color", "lamp", "3"), ("9",), "Color lamp 3"),
    (("colour", "lamp", "3"), ("9",), "Color lamp 3"),
    (("lamp", "3"), ("9",), "Color lamp 3"),
    (("white", "lamp"), ("4",), "White lamp"),
    (("candle", "window"), ("11",), "Candle window"),
    (("luciana",), ("12",), "Luciana"),
    (("dirk",), ("13",), "Dirk"),
    (("office", "2"), ("15",), "Office 2"),
    (("play", "2"), ("15",), "Office 2"),
    (("moon",), ("16",), "Moon"),
)
NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
}


def wake_aliases():
    """Wake word, plus the nearby words the microphone model writes instead."""
    phrase = (getattr(state, "wake_word", None) or "Jarvis").strip().lower() or "jarvis"
    aliases = [phrase]
    if phrase == "jarvis":
        aliases.extend(("jervis", "travis", "drivers"))
    return aliases


def _wake_skip():
    skip = set()
    for alias in wake_aliases():
        skip.update(re.findall(r"[a-z0-9]+", alias))
    skip.add("hey")
    return skip


def _repair_words(words):
    """Fix hearings this microphone model repeats: read for red, of for off."""
    fixed = []
    for index, word in enumerate(words):
        if word == "read":
            word = "red"
        elif word == "of" and index == len(words) - 1:
            word = "off"
        fixed.append(word)
    return fixed


def _normalize(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = _wake_skip()
    words = [word for word in words if word not in skip]
    words = _repair_words(words)
    return " ".join(words)


def load_phrases(force=False):
    """Read voice_phrases.json. Reload when the file changes."""
    global _phrases, _phrases_mtime
    try:
        mtime = os.path.getmtime(PHRASES_PATH)
    except OSError:
        _phrases = {}
        _phrases_mtime = None
        return _phrases
    if not force and _phrases_mtime == mtime:
        return _phrases
    try:
        with open(PHRASES_PATH, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"Voice phrases not loaded: {exc}")
        _phrases = {}
        _phrases_mtime = mtime
        return _phrases
    loaded = {}
    if isinstance(raw, dict):
        items = raw.get("phrases", raw)
        if isinstance(items, dict):
            for sentence, action in items.items():
                if not isinstance(sentence, str) or sentence.startswith("_"):
                    continue
                key = _normalize(sentence)
                if key:
                    loaded[key] = action
    _phrases = loaded
    _phrases_mtime = mtime
    return _phrases


def _command_from_action(action):
    if isinstance(action, str):
        return _parse_builtin(action)
    if not isinstance(action, dict):
        return None
    if action.get("plug"):
        turn_off = bool(action.get("off"))
        turn_on = bool(action.get("on")) and not turn_off
        if turn_off or turn_on:
            return {"plug": True, "off": turn_off, "on": turn_on}
        return None
    room = action.get("room", "all")
    if room not in LABELS:
        return None
    turn_off = bool(action.get("off"))
    turn_on = bool(action.get("on")) and not turn_off
    percent = action.get("percent")
    if percent is not None:
        try:
            percent = max(0, min(100, int(percent)))
        except (TypeError, ValueError):
            percent = None
    color = action.get("color")
    if color not in COLORS and color != "white":
        color = None
    ids = action.get("ids")
    if isinstance(ids, list) and ids:
        ids = tuple(str(lid) for lid in ids)
    if percent == 0:
        turn_off = True
        percent = None
        turn_on = False
    if not turn_off and not turn_on and percent is None and color is None:
        return None
    command = {
        "room": room,
        "off": turn_off,
        "on": turn_on,
        "percent": percent,
        "color": color,
    }
    if ids:
        command["ids"] = ids
        command["label"] = action.get("label") or room
    return command


def parse_target(text):
    """Read only which light or room was named."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = _wake_skip()
    words = [word for word in words if word not in skip]
    words = _repair_words(words)
    for alias, lids, alias_label in LIGHT_ALIASES:
        if _contains_words(words, alias):
            return {"room": "lamp", "ids": lids, "label": alias_label}
    if "living" in words or "livingroom" in words:
        return {"room": "living"}
    if "bedroom" in words or "bed" in words:
        return {"room": "bedroom"}
    if "office" in words:
        return {"room": "office"}
    if "all" in words or "everything" in words or "lights" in words:
        return {"room": "all"}
    if "plug" in words or "outlet" in words or "socket" in words:
        return {"plug": True}
    return None


FOLLOW_FILLERS = {
    "actually", "maybe", "and", "also", "instead", "rather", "no",
    "wait", "sorry", "just", "please", "make", "it", "now",
}
PRESET_FILLERS = {
    "turn", "on", "the", "preset", "please", "recall", "scene",
    "activate", "start", "set",
}


def preset_names():
    """Hue scenes and presets saved on this console, including ones just added."""
    from screen.presets import load_custom, refresh_presets

    if not state.scenes:
        refresh_presets()
    names = []
    for item in load_custom():
        name = str(item.get("name") or "").strip()
        if name:
            names.append(name)
    for item in state.scenes:
        name = str(item.get("name") or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _spoken_words(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = _wake_skip()
    return [word for word in words if word not in skip]


def match_preset(text):
    """A preset name, alone or after turn on. None if this is not that."""
    words = [word for word in _spoken_words(text) if word not in PRESET_FILLERS]
    if not words:
        return None
    spoken = " ".join(words)
    compact = spoken.replace(" ", "")
    for name in sorted(preset_names(), key=len, reverse=True):
        key = " ".join(re.findall(r"[a-z0-9]+", name.lower()))
        if not key:
            continue
        if spoken == key or compact == key.replace(" ", ""):
            return name
        if key == "nightlight" and spoken in ("night light", "nightlight"):
            return name
    return None


def recall_preset(name):
    """Turn a preset on and return the line to show."""
    from screen.presets import apply_preset

    apply_preset(name)
    if state.preset == name:
        return name
    return "That preset did not answer"


def _has_setting(command):
    if not command:
        return False
    return bool(
        command.get("off")
        or command.get("on")
        or command.get("percent") is not None
        or command.get("color")
        or command.get("plug")
        or command.get("nudge")
    )


def _specific_target(command):
    if not command or command.get("preset") or command.get("plug"):
        return False
    return command.get("room") in ("living", "bedroom", "office", "lamp")


def follow_up(text, last):
    """A correction in the few seconds after a command, with no wake word."""
    words = [word for word in _spoken_words(text) if word not in FOLLOW_FILLERS]
    spoken = " ".join(words)
    if not spoken:
        return None
    command = parse(spoken)
    if command and not command.get("needs_target") and not command.get("wait"):
        return command
    target = parse_target(spoken)
    setting = command if command and command.get("needs_target") else None
    if target and setting:
        merged = dict(setting)
        merged.pop("needs_target", None)
        merged.update(target)
        return merged
    if target and _has_setting(last) and not last.get("preset") and not last.get("plug"):
        merged = {
            "room": last.get("room") or "lamp",
            "off": bool(last.get("off")),
            "on": bool(last.get("on")),
            "percent": last.get("percent"),
            "color": last.get("color"),
            "nudge": last.get("nudge"),
            "steps": last.get("steps") or 1,
        }
        merged.update(target)
        return merged
    if setting and _specific_target(last):
        merged = dict(setting)
        merged.pop("needs_target", None)
        merged["room"] = last.get("room")
        if last.get("ids"):
            merged["ids"] = last.get("ids")
            merged["label"] = last.get("label")
        return merged
    if setting:
        return setting
    return None


def parse(text):
    """Read a custom sentence, or a built-in room, on/off, percent, or color."""
    spoken = _normalize(text)
    if not spoken:
        return {"wait": True}
    custom = load_phrases().get(spoken)
    if custom is not None:
        command = _command_from_action(custom)
        if command is not None:
            return command
    return _parse_builtin(text)


def _parse_builtin(text):
    """Read a room, on/off, a percent, or a color. None if it is not a command."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = _wake_skip()
    words = [word for word in words if word not in skip]
    words = _repair_words(words)
    if not words:
        return {"wait": True}
    phrase = " ".join(words)

    room = None
    ids = None
    label = None
    matched_alias = None
    for alias, lids, alias_label in LIGHT_ALIASES:
        if _contains_words(words, alias):
            ids = lids
            label = alias_label
            room = "lamp"
            matched_alias = alias
            break
    if ids is None:
        if "living" in words or "livingroom" in words:
            room = "living"
        elif "bedroom" in words or "bed" in words:
            room = "bedroom"
        elif "office" in words:
            room = "office"
        elif "all" in words or "everything" in words or "lights" in words:
            room = "all"

    color = next((name for name in COLORS if name in words), None)
    if "white" in words and "lamp" not in words:
        color = "white"

    percent_words = _without_alias(words, matched_alias)
    percent = _spoken_percent(percent_words, " ".join(percent_words))
    if percent is None and "half" in words:
        percent = 50
    elif percent is None and ("dim" in words or "dimness" in words):
        percent = 30

    nudge = _nudge_from_words(words)
    steps = 2 if ("much" in words or "lot" in words) else 1

    compact = phrase.replace(" ", "")
    plug = (
        "plug" in words
        or "outlet" in words
        or "socket" in words
        or "livingplug" in compact
    )

    turn_off = "off" in words
    turn_on = "on" in words and not turn_off
    if percent == 0:
        turn_off = True
        percent = None
        turn_on = False

    if plug and (turn_off or turn_on) and color is None and percent is None and nudge is None:
        return {"plug": True, "off": turn_off, "on": turn_on}

    if not turn_off and not turn_on and percent is None and color is None and nudge is None:
        return None
    if room is None:
        # The action was heard, but not which light. Ask, then use the next answer.
        return {
            "needs_target": True,
            "off": turn_off,
            "on": turn_on,
            "percent": percent,
            "color": color,
            "nudge": nudge,
            "steps": steps,
        }
    command = {
        "room": room,
        "off": turn_off,
        "on": turn_on,
        "percent": percent,
        "color": color,
        "nudge": nudge,
        "steps": steps,
    }
    if ids is not None:
        command["ids"] = ids
        command["label"] = label
    return command


def _nudge_from_words(words):
    """Loose changes: dimmer, happier, warmer, and the other ways people say them."""
    spoken = set(words)
    if spoken & {"happier", "happy", "cheerful"}:
        return "happier"
    if spoken & {"sadder", "sad", "gloomy"}:
        return "sadder"
    if "too" in spoken and "cold" in spoken:
        return "warmer"
    if "too" in spoken and "warm" in spoken:
        return "colder"
    if spoken & {"warmer", "warm", "cozy"}:
        return "warmer"
    if spoken & {"colder", "cooler", "cool", "cold"}:
        return "colder"
    if spoken & {"brighter", "brighten", "lighter"} or ("more" in spoken and "bright" in spoken):
        return "brighter"
    if "too" in spoken and "dark" in spoken:
        return "brighter"
    if spoken & {"dimmer", "darker", "darken", "lower", "softer"} or ("less" in spoken and "bright" in spoken):
        return "dimmer"
    if "too" in spoken and "bright" in spoken:
        return "dimmer"
    return None


def _without_alias(words, alias):
    """Lamp numbers such as 'lamp 2' are names, not brightness."""
    if not alias:
        return list(words)
    width = len(alias)
    for index in range(0, len(words) - width + 1):
        if tuple(words[index:index + width]) == alias:
            return words[:index] + words[index + width:]
    return list(words)


def _contains_words(words, alias):
    width = len(alias)
    for index in range(0, len(words) - width + 1):
        if tuple(words[index:index + width]) == alias:
            return True
    return False


def _spoken_percent(words, phrase):
    """A brightness from 0 to 100, as digits or spoken number words."""
    match = re.search(r"\b(\d{1,3})\b", phrase)
    if match:
        return max(0, min(100, int(match.group(1))))
    for index, word in enumerate(words):
        if word not in NUMBER_WORDS:
            continue
        value = NUMBER_WORDS[word]
        nxt = words[index + 1] if index + 1 < len(words) else ""
        if word in ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"):
            if nxt in NUMBER_WORDS and NUMBER_WORDS[nxt] < 10:
                value += NUMBER_WORDS[nxt]
        elif word == "hundred" or (word == "one" and nxt == "hundred"):
            value = 100
        return max(0, min(100, value))
    return None


def _ids(room):
    if room == "all":
        return None
    if room == "lamp":
        return ()
    return ROOMS[room]


def _color_ids(ids):
    caps = state.light_caps
    if not caps:
        return list(ids)
    return [lid for lid in ids if caps.get(lid, {}).get("color")]


def _remember(lid, on, bri=None, hue=None):
    prev = state.light_state.get(lid, (False, 0, None))
    kept = bri if bri is not None else prev[1]
    state.light_state[lid] = (on, kept if on else prev[1], prev[2])
    if hue is not None and state.selected == lid:
        state.menu_bri = max(1, kept)


def _apply_nudge(ids, nudge, steps):
    """Move brightness or warmth from where the lamps are now."""
    from bridge.hue import get_light, set_light

    targets = list(state.light_state) if ids is None else list(ids)
    steps = 2 if steps > 1 else 1
    changed = False
    for lid in targets:
        try:
            bulb = get_light(lid).get("state") or {}
        except Exception:
            prev = state.light_state.get(lid, (False, 80, None))
            bulb = {"on": prev[0], "bri": prev[1]}
        bri = int(bulb.get("bri") or 0)
        on = bool(bulb.get("on"))
        payload = {"on": True}
        want_bri = nudge in ("brighter", "dimmer", "happier", "sadder")
        want_warm = nudge in ("warmer", "colder", "happier", "sadder")
        if want_bri:
            if not on or bri <= 0:
                bri = 70
            delta = (80 if steps > 1 else 45) * (1 if nudge in ("brighter", "happier") else -1)
            bri = max(12, min(254, bri + delta))
            payload["bri"] = bri
        warmed = False
        if want_warm:
            direction = 1 if nudge in ("warmer", "happier") else -1
            if "ct" in bulb:
                ct = int(bulb.get("ct") or 366)
                payload["ct"] = max(153, min(500, ct + direction * (90 if steps > 1 else 55)))
                warmed = True
            elif "hue" in bulb or "xy" in bulb:
                # Color lamps without a white setting still move toward warm or cold.
                payload["hue"] = 7000 if direction > 0 else 46920
                payload["sat"] = 160
                warmed = True
        if want_warm and not want_bri and not warmed:
            continue
        if len(payload) == 1:
            continue
        set_light(lid, **payload)
        _remember(lid, True, payload.get("bri", bri if on else bri))
        changed = True
    return changed


def apply_command(command):
    """Change the lamps and return the line to show on screen."""
    from bridge.hue import set_group, set_light, turn_all_off
    from bridge import meross

    if command.get("wait"):
        return "Yes?"
    if command.get("plug"):
        if command["off"]:
            if meross.set_on(False):
                return "Plug off"
            return "The plug did not answer"
        if command["on"]:
            if meross.set_on(True):
                return "Plug on"
            return "The plug did not answer"
        return "I didn't catch that"
    room = command["room"]
    ids = command.get("ids") or _ids(room)
    label = command.get("label") or LABELS.get(room, "Lights")
    parts = [label]

    try:
        if command["off"]:
            if ids is None:
                try:
                    if not meross.set_on(False):
                        print("Meross all lights off failed")
                except Exception as meross_exc:
                    print(f"Meross all lights off failed: {meross_exc}")
                turn_all_off()
                for lid in list(state.light_state):
                    _remember(lid, False)
            else:
                for lid in ids:
                    set_light(lid, on=False)
                    _remember(lid, False)
            parts.append("off")
        elif command["percent"] is not None:
            bri = max(1, int(round(command["percent"] / 100 * 254)))
            if ids is None:
                set_group(0, on=True, bri=bri)
                for lid in list(state.light_state):
                    _remember(lid, True, bri)
            else:
                for lid in ids:
                    set_light(lid, on=True, bri=bri)
                    _remember(lid, True, bri)
            parts.append(f"{command['percent']}%")
        elif command["on"]:
            if ids is None:
                set_group(0, on=True)
                for lid, prev in list(state.light_state.items()):
                    _remember(lid, True, prev[1])
            else:
                for lid in ids:
                    set_light(lid, on=True)
                    _remember(lid, True)
            parts.append("on")

        if command.get("nudge") and not command["off"]:
            changed = _apply_nudge(ids, command["nudge"], int(command.get("steps") or 1))
            if changed:
                parts.append(command["nudge"])
            else:
                parts.append("can't do that")

        if command["color"] and not command["off"]:
            targets = _color_ids(ids if ids is not None else tuple(state.light_state))
            if not targets and ids is not None:
                targets = _color_ids(ids)
            if not targets:
                parts.append("can't change color")
            else:
                if command["color"] == "white":
                    payload = {"on": True, "sat": 0}
                else:
                    payload = {"on": True, "hue": COLORS[command["color"]], "sat": 254}
                for lid in targets:
                    set_light(lid, **payload)
                    prev = state.light_state.get(lid, (False, 254, None))
                    _remember(lid, True, prev[1])
                parts.append(command["color"])
    except Exception as exc:
        print(f"Voice command failed: {exc}")
        return "The lights did not answer"

    if len(parts) == 1:
        return "I didn't catch that"
    return " ".join(parts)
