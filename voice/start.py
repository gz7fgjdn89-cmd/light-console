"""Start phrases that wake Console 1 from boot or sleep."""

import re

from voice.listen import wake_aliases, wake_phrase

# At least these spoken starts. The wake word can sit before or after the lead-in.
START_LEADS = (
    "good day",
    "goodday",
    "hi there",
    "lets get ready",
    "let us get ready",
    "start up",
    "startup",
    "hello",
    "wake up",
    "good morning",
    "good evening",
    "good afternoon",
    "i am ready",
    "im ready",
    "rise and shine",
    "time to start",
)


def _words(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def is_start_phrase(text):
    """True when the sentence is a start phrase, not the wake word alone."""
    words = _words(text)
    if not words:
        return False
    spoken = " ".join(words)
    aliases = wake_aliases()
    if not any(alias in spoken for alias in aliases):
        return False
    # Drop the wake word so "Jarvis start up" and "start up Jarvis" both match.
    rest = spoken
    for alias in sorted(aliases, key=len, reverse=True):
        rest = rest.replace(alias, " ")
    rest = " ".join(rest.split())
    if not rest:
        return False
    for lead in START_LEADS:
        if rest == lead or rest.startswith(lead + " ") or rest.endswith(" " + lead):
            return True
    return False


def start_examples():
    name = wake_phrase().capitalize()
    return (
        f"Good day {name}",
        f"Hi there {name}",
        f"Start up {name}",
    )
