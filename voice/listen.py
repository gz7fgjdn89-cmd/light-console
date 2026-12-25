"""Listen for the wake word, then a light command."""

import array
import json
import os
import re
import threading
import time

from screen import state
from voice.commands import (
    apply_command,
    follow_up,
    load_phrases,
    match_preset,
    parse,
    parse_target,
    preset_names,
    recall_preset,
    wake_aliases,
)

HERE = os.path.dirname(__file__)
SMALL_MODEL = os.path.join(HERE, "vosk-model-small-en-us-0.15")
CLEAR_MODEL = os.path.join(HERE, "vosk-model-en-us-0.22-lgraph")
MODEL = CLEAR_MODEL if os.path.isdir(CLEAR_MODEL) else SMALL_MODEL


def wake_phrase():
    return (getattr(state, "wake_word", None) or "Jarvis").strip().lower() or "jarvis"


def find_wake(lowered):
    text = lowered or ""
    for alias in sorted(wake_aliases(), key=len, reverse=True):
        if alias and alias in text:
            return alias
    return None


def _say(text, on_activity, seconds=4.5):
    state.voice_line = text
    state.voice_until = time.time() + seconds
    if on_activity:
        on_activity()


MIC_HINTS = ("inmp441", "ics43432", "voicehat", "googlevoice", "i2s")


def _downsample(pcm, rate):
    if rate == 16000:
        return pcm
    samples = array.array("h")
    samples.frombytes(pcm)
    # 48 kHz is exactly 3 samples per 16 kHz sample. Average them so the
    # microphone keeps the voice instead of picking every third point.
    if rate % 16000 == 0:
        factor = rate // 16000
        out = array.array("h")
        for index in range(0, len(samples) - factor + 1, factor):
            chunk = samples[index:index + factor]
            out.append(int(sum(chunk) / factor))
        return out.tobytes()
    step = rate / 16000
    out = array.array("h")
    pos = 0.0
    last = len(samples) - 1
    while int(pos) <= last:
        out.append(samples[int(pos)])
        pos += step
    return out.tobytes()


class _VoiceCleaner:
    """Cut fan rumble and lift a quiet voice before recognition."""

    def __init__(self):
        self.prev_x = 0
        self.prev_y = 0

    def clean(self, pcm):
        samples = array.array("h")
        samples.frombytes(pcm[: len(pcm) // 2 * 2])
        if not samples:
            return pcm
        cleaned = array.array("h")
        # First-order high-pass, about 120 Hz at 16 kHz.
        alpha = 0.95
        for sample in samples:
            high = int(alpha * (self.prev_y + sample - self.prev_x))
            self.prev_x = sample
            if high > 32767:
                high = 32767
            elif high < -32768:
                high = -32768
            self.prev_y = high
            cleaned.append(high)
        # A fixed lift. Scaling every quiet block would also lift the fan.
        for index, sample in enumerate(cleaned):
            value = int(sample * 3)
            if value > 32767:
                value = 32767
            elif value < -32768:
                value = -32768
            cleaned[index] = value
        return cleaned.tobytes()


_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _percent_words():
    words = list(_ONES) + ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred"]
    for ten in _TENS[2:]:
        for one in _ONES[1:10]:
            words.append(f"{ten} {one}")
    return words


def command_grammar():
    """Phrases the console expects, so the model stops guessing unrelated words."""
    from voice.start import START_LEADS

    phrases = set(wake_aliases())
    phrases.add("[unk]")
    for alias in wake_aliases():
        for lead in START_LEADS:
            phrases.add(f"{lead} {alias}")
            phrases.add(f"{alias} {lead}")
    targets = (
        "bedroom", "bedroom lights", "bedroom light",
        "office", "office lights", "office light",
        "living room", "living room lights", "living room light",
        "all lights", "lights",
        "plug", "living room lamp", "living room plug",
        "freddie lamp", "ferdinand lamp", "ferris lamp",
        "thirties lamp", "thirties light", "furries lamp", "color lamp",
        "color lamp two", "color lamp to", "colour lamp",
    )
    actions = ["on", "off", "turn on", "turn off"]
    for loose in (
        "dimmer", "darker", "brighter", "lighter", "softer", "lower",
        "happier", "happy", "sad", "sadder",
        "warmer", "warm", "colder", "cooler", "cool", "cozy",
        "much dimmer", "much brighter", "a bit dimmer", "a bit brighter",
        "too bright", "too dark", "too warm", "too cold",
        "make it dimmer", "make it brighter", "make it warmer", "make it colder",
    ):
        actions.append(loose)
    for color in ("red", "blue", "green", "yellow", "orange", "purple", "pink", "cyan", "white"):
        actions.extend((color, f"to {color}", f"{color} please"))
    for number in _percent_words():
        actions.extend((f"{number} percent", f"to {number} percent"))
    for target in targets:
        phrases.add(target)
        for action in actions:
            phrases.add(f"{target} {action}")
    base = [phrase for phrase in phrases if phrase != "[unk]"]
    for alias in wake_aliases():
        for phrase in base:
            if phrase == alias or phrase.startswith(alias + " "):
                continue
            phrases.add(f"{alias} {phrase}")
    for sentence in load_phrases():
        phrases.add(sentence)
        for alias in wake_aliases():
            phrases.add(f"{alias} {sentence}")
    for name in preset_names():
        spoken = " ".join(re.findall(r"[a-z0-9]+", name.lower()))
        if not spoken:
            continue
        phrases.add(spoken)
        phrases.add(f"turn on {spoken}")
        phrases.add(f"turn on the {spoken}")
        for alias in wake_aliases():
            phrases.add(f"{alias} {spoken}")
            phrases.add(f"{alias} turn on {spoken}")
    follow_bits = []
    for loose in (
        "dimmer", "darker", "brighter", "lighter", "happier", "sad",
        "warmer", "colder", "cooler", "much dimmer", "much brighter",
        "a bit dimmer", "a bit brighter", "too bright", "too dark",
    ):
        follow_bits.extend((loose, f"and {loose}", f"actually {loose}", f"make it {loose}"))
    for color in ("red", "blue", "green", "yellow", "orange", "purple", "pink", "cyan", "white"):
        follow_bits.extend((color, f"and {color}", f"actually {color}"))
    for number in _percent_words():
        follow_bits.extend((
            f"{number} percent",
            f"actually {number} percent",
            f"maybe {number} percent",
            f"actually {number}",
        ))
    for target in targets:
        for bit in ("red", "blue", "fifty percent", "seventy five percent", "off", "on"):
            follow_bits.append(f"actually {target} to {bit}")
            follow_bits.append(f"actually {target} {bit}")
    phrases.update(follow_bits)
    return json.dumps(sorted(phrases))


def _pick_input(sd):
    """Prefer the INMP441 I2S card when the Pi can see it."""
    devices = sd.query_devices()
    chosen = None
    for index, device in enumerate(devices):
        if int(device.get("max_input_channels") or 0) < 1:
            continue
        name = str(device.get("name") or "").lower()
        if any(hint in name for hint in MIC_HINTS):
            chosen = index
            break
        if chosen is None:
            chosen = index
    if chosen is None:
        raise RuntimeError("Error querying device -1")
    return sd.query_devices(chosen)


def _left_channel(pcm, channels, sample_width):
    if channels <= 1:
        return pcm
    frame = sample_width * channels
    out = bytearray()
    for offset in range(0, len(pcm) - frame + 1, frame):
        out.extend(pcm[offset:offset + sample_width])
    return bytes(out)


def _to_int16(pcm, dtype):
    if dtype == "int16":
        return pcm
    if dtype == "int32":
        samples = array.array("i")
        samples.frombytes(pcm[: len(pcm) // 4 * 4])
        out = array.array("h")
        for sample in samples:
            # INMP441 samples sit in the top bits of a 32-bit I2S word.
            value = sample >> 16
            if value > 32767:
                value = 32767
            elif value < -32768:
                value = -32768
            out.append(value)
        return out.tobytes()
    raise RuntimeError(f"Unsupported microphone sample format {dtype}")


def _capture_settings(device):
    import sounddevice as sd

    channels = 2 if int(device.get("max_input_channels") or 1) >= 2 else 1
    name = str(device.get("name") or "").lower()
    rates = [48000, 44100, 32000, 16000]
    if not any(hint in name for hint in MIC_HINTS):
        rates.insert(0, int(device.get("default_samplerate") or 48000))
    # ICS43432 / INMP441 expose 32-bit frames, not 16-bit.
    dtypes = ("int32", "int16")
    last_error = None
    for rate in rates:
        if rate < 16000:
            continue
        for dtype in dtypes:
            try:
                sd.check_input_settings(
                    device=device["index"],
                    channels=channels,
                    samplerate=rate,
                    dtype=dtype,
                )
                return channels, rate, dtype
            except Exception as exc:
                last_error = exc
    raise RuntimeError(last_error or "Microphone format not supported")


def _clean_name(text):
    """A preset name spoken after the editor asks for one."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = {
        "hey", "the", "a", "an", "name", "call",
        "it", "called", "preset", "is", "to", "this",
    }
    skip.update(wake_phrase().split())
    skip.update(wake_aliases())
    kept = [word for word in words if word not in skip]
    if not kept:
        return ""
    return " ".join(part.capitalize() for part in kept[:4])


def _clean_wake(text):
    """The new wake word spoken after the pen is tapped."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    skip = {"hey", "the", "a", "an", "please", "wake", "word", "is", "to", "call", "me", "name"}
    kept = [word for word in words if word not in skip]
    if not kept:
        return ""
    return " ".join(kept[:3])


def _level(pcm):
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    if not samples:
        return 0.0
    rms = (sum(sample * sample for sample in samples) / len(samples)) ** 0.5
    return max(0.0, min(1.0, (rms - 180) / 2200))


_pending = None
_last = None
FOLLOW_S = 4
_pending_fresh = False


def _follow_deadline():
    return time.time() + FOLLOW_S


def _apply_heard_preset(name, on_activity, fresh=True, waiting=0):
    global _pending, _last
    _pending = None
    _last = {"preset": name}
    _say(recall_preset(name), on_activity)
    if fresh:
        return _follow_deadline()
    return waiting


def _handle(text, waiting, on_activity):
    """Return the new waiting deadline. 0 means not waiting.

    After one command, listen for 4 seconds without the wake word.
    A follow-up in that window does not start the 4 seconds again.
    """
    global _pending, _last, _pending_fresh
    lowered = (text or "").lower()
    if state.voice_mode == "preset_name":
        name = _clean_name(lowered)
        if not name:
            _say("Say the name again", on_activity)
            return 0
        state.preset_heard = name
        state.voice_mode = ""
        _say(name, on_activity)
        return 0
    if state.voice_mode == "wake_word":
        word = _clean_wake(lowered)
        if not word:
            _say("Say the new wake word", on_activity, seconds=8)
            return 0
        state.wake_heard = word
        state.voice_mode = ""
        return 0
    if not state.console_awake:
        from voice.start import is_start_phrase

        if is_start_phrase(lowered):
            state.start_request = True
        return 0
    wake = find_wake(lowered)
    fresh = bool(wake) or not waiting
    if wake is None and not waiting:
        preset = match_preset(lowered)
        if preset:
            return _apply_heard_preset(preset, on_activity, fresh=True)
        return 0
    if wake:
        spoken = lowered.split(wake, 1)[1]
    else:
        spoken = lowered
    preset = match_preset(spoken if wake else lowered)
    if preset and not (waiting and _pending):
        return _apply_heard_preset(preset, on_activity, fresh=fresh, waiting=waiting)
    command = None
    if waiting and _last and not _pending:
        command = follow_up(spoken, _last)
    if command is None:
        command = parse(spoken)
    answered_pending = False
    if command is None and waiting and _pending:
        target = parse_target(spoken)
        if target and target.get("plug") and (_pending.get("on") or _pending.get("off")):
            command = {"plug": True, "on": _pending.get("on"), "off": _pending.get("off")}
            answered_pending = True
        elif target and not target.get("plug"):
            command = dict(_pending)
            command.pop("needs_target", None)
            command.update(target)
            answered_pending = True
    if command is None:
        if waiting and _pending:
            _say("Which light?", on_activity, seconds=FOLLOW_S)
            return _follow_deadline()
        if waiting and _last:
            _say("I didn't catch that", on_activity)
            return waiting
        _say("I didn't catch that", on_activity)
        return 0
    if command.get("needs_target"):
        _pending = command
        _pending_fresh = fresh or _pending_fresh
        _say("Which light?", on_activity, seconds=FOLLOW_S)
        return _follow_deadline()
    if command.get("wait"):
        _pending = None
        _pending_fresh = True
        _say("Yes?", on_activity, seconds=FOLLOW_S)
        return _follow_deadline()
    opened_fresh = fresh or _pending_fresh or (answered_pending and _pending_fresh)
    _pending = None
    _pending_fresh = False
    _last = command
    _say(apply_command(command), on_activity)
    if opened_fresh:
        return _follow_deadline()
    return waiting


def _session(enabled, on_activity):
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model

    device = _pick_input(sd)
    channels, rate, dtype = _capture_settings(device)
    sample_width = 4 if dtype == "int32" else 2
    block = max(800, int(rate * 0.25))
    model = Model(MODEL)
    cleaner = _VoiceCleaner()
    grammar_key = None
    rec = None
    waiting = 0
    load_phrases(force=True)
    with sd.RawInputStream(
        samplerate=rate,
        channels=channels,
        dtype=dtype,
        blocksize=block,
        device=device["index"],
    ) as stream:
        print(f"{state.wake_word or 'Jarvis'} is listening on {device['name']}.")
        print("Edit spoken sentences in voice_phrases.json.")
        while enabled():
            if waiting and time.time() > waiting:
                waiting = 0
            free_speech = state.voice_mode in ("wake_word", "preset_name")
            phrases_path = os.path.join(os.path.dirname(HERE), "voice_phrases.json")
            phrases_mtime = os.path.getmtime(phrases_path) if os.path.exists(phrases_path) else 0
            key = ("free",) if free_speech else ("grammar", wake_phrase(), phrases_mtime, tuple(preset_names()))
            if rec is None or key != grammar_key:
                if free_speech:
                    rec = KaldiRecognizer(model, 16000)
                else:
                    rec = KaldiRecognizer(model, 16000, command_grammar())
                grammar_key = key
            data, _overflow = stream.read(block)
            pcm = _left_channel(bytes(data), channels, sample_width)
            pcm = _to_int16(pcm, dtype)
            pcm = _downsample(pcm, rate)
            level = _level(pcm)
            pcm = cleaner.clean(pcm)
            state.voice_energy = max(state.voice_energy, level)
            # Room conversation must not stop the fan. Quiet the fan only
            # while Jarvis is being addressed, or during the one follow-up.
            if waiting:
                state.speech_until = max(state.speech_until, waiting)
            if not rec.AcceptWaveform(pcm):
                partial = json.loads(rec.PartialResult()).get("partial") or ""
                if partial:
                    state.voice_energy = max(state.voice_energy, 0.72)
                    addressed = find_wake(partial.lower()) or state.voice_mode in ("wake_word", "preset_name")
                    if not addressed and not state.console_awake:
                        from voice.start import is_start_phrase

                        addressed = is_start_phrase(partial.lower())
                    if addressed or waiting:
                        state.speech_until = time.time() + 1.8
                continue
            heard = json.loads(rec.Result()).get("text", "")
            if not heard:
                continue
            print(f"Heard: {heard}")
            addressed = bool(find_wake(heard.lower())) or bool(waiting) or state.voice_mode in ("wake_word", "preset_name")
            if not addressed and not state.console_awake:
                from voice.start import is_start_phrase

                addressed = is_start_phrase(heard.lower())
            if addressed:
                state.speech_until = time.time() + 1.8
            waiting = _handle(heard, waiting, on_activity)
            if waiting:
                state.speech_until = max(state.speech_until, waiting)


def start_listener(enabled, on_activity):
    """Background listener. enabled() is the Settings switch."""

    def loop():
        announced = False
        while True:
            if not enabled():
                announced = False
                time.sleep(0.3)
                continue
            if not os.path.isdir(MODEL):
                if not announced:
                    _say("Voice model missing", on_activity)
                    announced = True
                time.sleep(3)
                continue
            try:
                load_phrases()
                _session(enabled, on_activity)
                announced = False
            except Exception as exc:
                if not announced:
                    print(f"Microphone: {exc}")
                    _say("No microphone", on_activity)
                    announced = True
                time.sleep(3)

    threading.Thread(target=loop, name="jarvis", daemon=True).start()
