"""Floor plans opened from the Office and Bedroom boxes."""

import pygame

from screen import state
from screen.lights import draw_aura, draw_lamp
from screen.panel import ON_YELLOW, TEXT_GREY, TEXT_WHITE, WALL, font_bri, font_room, screen

# Office sketch: rectangle, doorway on the left, two circles on a desk.
OFFICE_DOTS = {
    "14": (148, 126),
    "15": (196, 126),
}

# Bedroom sketch. Left circle is Luciana's candle, right circle is Dirk's.
BEDROOM_DOTS = {
    "12": (84, 114),
    "13": (262, 114),
}

# Living room outline. Hue color lamp 2 is the bottom-right dot. Circle 4 (left of
# it) is the Meross plug. Circles 1–3 stay empty outlines until they are wired.
LIVING_DOTS = {
    "17": (241, 378),
}

# Living outline circles, top to bottom / left to right: 1–4. Circle 4 is the Meross plug.
LIVING_OUTLINE = (
    None,  # 1 — still empty (DoHome area)
    None,  # 2
    None,  # 3
    "meross",  # 4 — left of Hue color lamp 2
)
MEROSS_RADIUS = 12

# Same fractions as draw_living() for hit tests and labels.
_LIVING_BOX = (36, 292, 84, 400)


def living_outline_centers():
    left, right, top, bottom = _LIVING_BOX
    width = right - left
    height = bottom - top

    def x_at(fraction):
        return int(round(left + fraction * width))

    def y_at(fraction):
        return int(round(top + fraction * height))

    return (
        (x_at(0.46) + 22, y_at(0.08)),
        (x_at(0.16), y_at(0.40)),
        (x_at(0.82), y_at(0.42)),
        (x_at(0.55), y_at(0.93)),
    )


def _segment(points):
    pygame.draw.lines(screen, WALL, False, points, 2)


def draw_office():
    title = font_room.render("Office", True, (230, 230, 230))
    screen.blit(title, (16, 46))

    left, right, top, bottom = 48, 292, 82, 408
    pygame.draw.line(screen, WALL, (left, top), (right, top), 2)
    pygame.draw.line(screen, WALL, (right, top), (right, bottom), 2)
    pygame.draw.line(screen, WALL, (right, bottom), (left, bottom), 2)
    # Doorway: a gap in the left wall, below the desk.
    pygame.draw.line(screen, WALL, (left, bottom), (left, 272), 2)
    pygame.draw.line(screen, WALL, (left, 236), (left, top), 2)

    _segment(((100, 142), (248, 142), (248, 220), (100, 220), (100, 142)))

    draw_lamp("14", OFFICE_DOTS["14"], 28, off_dim=True, label_at=(112, 118), radius=16)
    draw_lamp("15", OFFICE_DOTS["15"], 28, off_dim=True, label_at=(216, 118), radius=16)


def draw_bedroom():
    title = font_room.render("Bedroom", True, (230, 230, 230))
    screen.blit(title, (16, 46))

    left, right, top, bottom = 36, 300, 78, 408
    width = right - left
    height = bottom - top

    def x_at(fraction):
        return int(round(left + fraction * width))

    def y_at(fraction):
        return int(round(top + fraction * height))

    pygame.draw.line(screen, WALL, (left, top), (right, top), 2)
    pygame.draw.line(screen, WALL, (left, top), (left, bottom), 2)
    pygame.draw.line(screen, WALL, (left, bottom), (right, bottom), 2)
    # Doorway: the right wall stops short of the floor.
    pygame.draw.line(screen, WALL, (right, top), (right, y_at(0.86)), 2)

    # Luciana's candle sits in the left cupboard. The cupboard's right side runs down to the bed.
    _segment(((x_at(0.07), top), (x_at(0.07), y_at(0.20)), (x_at(0.30), y_at(0.20))))
    pygame.draw.line(screen, WALL, (x_at(0.30), top), (x_at(0.30), y_at(0.55)), 2)

    # Stepped wall along the left side of the room.
    _segment((
        (left, y_at(0.34)),
        (x_at(0.11), y_at(0.34)),
        (x_at(0.11), y_at(0.66)),
        (x_at(0.20), y_at(0.66)),
        (x_at(0.20), y_at(0.96)),
    ))

    # Bed between the two lamps: headboard, both sides, and the foot.
    # The left side is the wall that already runs down from the ceiling.
    pygame.draw.line(screen, WALL, (x_at(0.30), y_at(0.26)), (x_at(0.68), y_at(0.26)), 2)
    pygame.draw.line(screen, WALL, (x_at(0.68), y_at(0.26)), (x_at(0.68), y_at(0.55)), 2)
    pygame.draw.line(screen, WALL, (x_at(0.30), y_at(0.55)), (x_at(0.68), y_at(0.55)), 2)
    _segment((
        (x_at(0.36), y_at(0.32)),
        (x_at(0.62), y_at(0.32)),
        (x_at(0.62), y_at(0.40)),
        (x_at(0.36), y_at(0.40)),
        (x_at(0.36), y_at(0.32)),
    ))

    # Dirk's candle sits in the top-right cupboard.
    _segment(((x_at(0.76), top), (x_at(0.76), y_at(0.20)), (right, y_at(0.20))))

    # Closet on the right wall, between the bed and the doorway.
    _segment((
        (x_at(0.80), y_at(0.46)),
        (right, y_at(0.46)),
        (right, y_at(0.72)),
        (x_at(0.80), y_at(0.72)),
        (x_at(0.80), y_at(0.46)),
    ))

    # Small stand on the floor, with a short tab on top.
    _segment((
        (x_at(0.40), y_at(0.80)),
        (x_at(0.58), y_at(0.80)),
        (x_at(0.58), y_at(0.94)),
        (x_at(0.40), y_at(0.94)),
        (x_at(0.40), y_at(0.80)),
    ))
    _segment((
        (x_at(0.45), y_at(0.80)),
        (x_at(0.45), y_at(0.75)),
        (x_at(0.53), y_at(0.75)),
        (x_at(0.53), y_at(0.80)),
    ))

    draw_lamp("12", BEDROOM_DOTS["12"], 22, off_dim=True, label_at=(52, 96), radius=14)
    draw_lamp("13", BEDROOM_DOTS["13"], 22, off_dim=True, label_at=(214, 96), radius=14)


def _off_circle(center, radius=12):
    """A lamp that is not on the Hue bridge. Outline only, always off."""
    pygame.draw.circle(screen, (255, 255, 255), center, radius, 2)


def draw_living():
    title = font_room.render("Living", True, (230, 230, 230))
    screen.blit(title, (16, 46))

    left, right, top, bottom = 36, 292, 84, 400
    width = right - left
    height = bottom - top

    def x_at(fraction):
        return int(round(left + fraction * width))

    def y_at(fraction):
        return int(round(top + fraction * height))

    # Stepped outline: the left side comes in part way down.
    _segment((
        (left, top),
        (right, top),
        (right, bottom),
        (x_at(0.28), bottom),
        (x_at(0.28), y_at(0.48)),
        (left, y_at(0.48)),
        (left, top),
    ))
    # Wall dropping from the ceiling. DoHome sits just to the right of it.
    pygame.draw.line(screen, WALL, (x_at(0.46), top), (x_at(0.46), y_at(0.58)), 2)

    centers = (
        (x_at(0.46) + 22, y_at(0.08)),
        (x_at(0.16), y_at(0.40)),
        (x_at(0.82), y_at(0.42)),
        (x_at(0.55), y_at(0.93)),
    )
    for index, center in enumerate(centers):
        if LIVING_OUTLINE[index] == "meross":
            _draw_meross_plug(center, MEROSS_RADIUS)
        else:
            _off_circle(center)
    draw_lamp("17", LIVING_DOTS["17"], 18, off_dim=True, label_at=(258, 368), radius=12)


def draw_meross_plug(center, radius, spread=16, label=True):
    """On/off-only Meross plug. Used on the floor plan and the home Living card."""
    on = state.meross_on
    if on:
        draw_aura(center, 200, spread, ON_YELLOW)
        pygame.draw.circle(screen, ON_YELLOW, center, radius)
    else:
        pygame.draw.circle(screen, (42, 46, 54), center, radius)
        pygame.draw.circle(screen, (110, 114, 124), center, radius, 2)
    if not label:
        return
    if not state.meross_online:
        word = "…"
        ink = TEXT_GREY
    elif not on:
        word = "off"
        ink = TEXT_GREY
    else:
        word = "on"
        ink = TEXT_WHITE
    text = font_bri.render(word, True, ink)
    screen.blit(text, (center[0] - text.get_width() // 2, center[1] + radius + 4))


def _draw_meross_plug(center, radius):
    draw_meross_plug(center, radius)
