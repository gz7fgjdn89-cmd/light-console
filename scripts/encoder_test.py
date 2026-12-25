#!/usr/bin/env python3
"""EC11 rotary encoder test – GPIO12 (A) and GPIO13 (B)."""

from gpiozero import RotaryEncoder
from signal import pause

encoder = RotaryEncoder(12, 13, max_steps=0)

def on_rotate():
    print(f"Steps: {encoder.steps}")

encoder.when_rotated = on_rotate

print("Encoder test running.")
print("Turn the dial slowly. You should see the number change.")
print("Ctrl+C to stop.\n")

try:
    pause()
except KeyboardInterrupt:
    print("\nStopped.")
