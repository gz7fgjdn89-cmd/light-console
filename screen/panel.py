"""Portrait surface and the Waveshare framebuffer.

SDL on this Pi has no fbcon driver, so pygame.display never reaches the
panel. Draw into memory, then write 16-bit pixels to /dev/fb0.
"""

import os

import pygame

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

# Portrait layout. The panel memory is 480x320, so the picture is rotated
# to cover every pixel instead of sitting in the middle with empty sides.
WIDTH, HEIGHT = 320, 480
FB_W, FB_H = 480, 320
FB_DEVICE = "/dev/fb0"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

BG = (15, 18, 28)
BAR = (25, 28, 38)
LINE = (90, 90, 90)
TEXT_GREY = (160, 160, 160)
TEXT_GREEN = (80, 220, 120)
TEXT_WHITE = (230, 230, 230)
ROOM_BORDER = (100, 140, 200)
OFFLINE = (220, 80, 80)
ON_YELLOW = (235, 190, 40)
WALL = (225, 228, 232)

pygame.init()
screen = pygame.Surface((WIDTH, HEIGHT))
font_status = pygame.font.Font(FONT, 18)
font_room = pygame.font.Font(FONT, 18)
font_bri = pygame.font.Font(FONT, 12)
fb = os.open(FB_DEVICE, os.O_WRONLY)


def present():
    """Turn the portrait surface so it sits right-way up on the panel."""
    panel = pygame.transform.rotate(screen, 270)
    frame = panel.convert(16)
    os.lseek(fb, 0, os.SEEK_SET)
    os.write(fb, frame.get_buffer().raw)
