#!/usr/bin/env python3
"""
Light Console – starter display
Draws on Waveshare 3.5" (480x320) via framebuffer.
"""

import os
import time
import pygame

# This SDL build has no fbcon driver. Draw offscreen, then copy RGB565
# pixels to the Waveshare panel (fb_ili9486 on /dev/fb0, 480x320, 16-bit).
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

FB_DEVICE = "/dev/fb0"
WIDTH, HEIGHT = 480, 320

pygame.init()
screen = pygame.Surface((WIDTH, HEIGHT))
font = pygame.font.Font(None, 28)
small = pygame.font.Font(None, 22)
fb = os.open(FB_DEVICE, os.O_WRONLY)

# Placeholder values (will come from pots / Hue later)
room = "Living Room"
bank = 1
levels = [40, 65, 20, 80]  # 0-100 for the four sliders
hue_ok = True

def draw():
    screen.fill((20, 20, 30))  # dark background

    # Top bar
    pygame.draw.rect(screen, (40, 40, 60), (0, 0, 480, 36))
    title = font.render(f"{room}  ·  Bank {bank}", True, (220, 220, 230))
    screen.blit(title, (12, 6))
    status = "Hue OK" if hue_ok else "Hue ..."
    st = small.render(status, True, (80, 200, 120) if hue_ok else (200, 80, 80))
    screen.blit(st, (380, 8))

    # Four level bars
    for i, lvl in enumerate(levels):
        y = 60 + i * 55
        # label
        lab = small.render(f"Slider {i+1}", True, (180, 180, 190))
        screen.blit(lab, (16, y))
        # bar background
        pygame.draw.rect(screen, (50, 50, 70), (120, y, 300, 22))
        # bar fill
        w = int(300 * (lvl / 100))
        pygame.draw.rect(screen, (70, 140, 220), (120, y, w, 22))
        # value
        val = small.render(f"{lvl}%", True, (220, 220, 230))
        screen.blit(val, (430, y))

    # Bottom status
    pygame.draw.rect(screen, (40, 40, 60), (0, 290, 480, 30))
    bot = small.render("Light Console  ·  ready", True, (160, 160, 170))
    screen.blit(bot, (12, 296))

    frame = screen.convert(16)
    os.lseek(fb, 0, os.SEEK_SET)
    os.write(fb, frame.get_buffer().raw)

print("Drawing on Waveshare... Ctrl+C to stop")
try:
    while True:
        draw()
        time.sleep(0.1)
except KeyboardInterrupt:
    pass
finally:
    os.close(fb)
    pygame.quit()