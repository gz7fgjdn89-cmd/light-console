#!/usr/bin/env python3
"""Bounded EC11 dial diagnostic. GPIO12/13 inputs only. Does not touch pin 34."""
import time
from gpiozero import DigitalInputDevice

# ENC A = physical pin 32 / GPIO12
# ENC B = physical pin 33 / GPIO13
# ENC C = physical pin 34 = GND â€” never configure or drive it
PIN_A = 12
PIN_B = 13
DURATION = 18.0

a = DigitalInputDevice(PIN_A, pull_up=True)
b = DigitalInputDevice(PIN_B, pull_up=True)


def level(dev):
    # Raw electrical level: pin.state is True when the line is HIGH
    return 1 if dev.pin.state else 0


print("=== EC11 dial diagnostic ===", flush=True)
print("GPIO12 (pin 32 ENC A) and GPIO13 (pin 33 ENC B) as inputs with pull-ups.", flush=True)
print("Pin 34 (ENC C / GND) is not configured or driven.", flush=True)

la, lb = level(a), level(b)
print(f"Initial levels: A(GPIO12)={la}  B(GPIO13)={lb}  (1=HIGH, 0=LOW)", flush=True)
print(f"Turn the dial now. Listening for {int(DURATION)} seconds...", flush=True)

a_edges = 0
b_edges = 0
t0 = time.monotonic()
while True:
    now = time.monotonic()
    if now - t0 >= DURATION:
        break
    na, nb = level(a), level(b)
    if na != la:
        a_edges += 1
        print(f"  {now - t0:6.3f}s  A {la}->{na}  B={nb}", flush=True)
        la = na
    if nb != lb:
        b_edges += 1
        print(f"  {now - t0:6.3f}s  B {lb}->{nb}  A={na}", flush=True)
        lb = nb
    time.sleep(0.002)

print(f"Done. A edges={a_edges}  B edges={b_edges}", flush=True)
print(f"Final levels: A(GPIO12)={level(a)}  B(GPIO13)={level(b)}", flush=True)
if a_edges or b_edges:
    print("Lines changed: dial appears electrically connected to GPIO12/13.", flush=True)
else:
    print("No level changes seen. If the dial was turned, A/B may not be reaching GPIO12/13.", flush=True)

a.close()
b.close()

