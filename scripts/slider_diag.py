#!/usr/bin/env python3
"""ADS1115 software-I2C diagnostic for Light Console."""

import signal
import time
import board
import adafruit_bitbangio as bitbangio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

def try_bus(scl_pin, sda_pin, label):
    print(f"\nTrying {label} (SCL={scl_pin}, SDA={sda_pin})...", flush=True)
    try:
        i2c = bitbangio.I2C(scl_pin, sda_pin)
        print("  I2C bus created", flush=True)
        i2c.try_lock()
        found = i2c.scan()
        i2c.unlock()
        print(f"  Scan: {[hex(a) for a in found]}", flush=True)
        ads = ADS.ADS1115(i2c, address=0x48)
        print("  ADS1115 created (ACK at 0x48)", flush=True)
        chan = AnalogIn(ads, 0)
        print("  AnalogIn created on channel 0", flush=True)

        def timeout_handler(signum, frame):
            raise TimeoutError("ADC read timed out")

        signal.signal(signal.SIGALRM, timeout_handler)
        for _ in range(3):
            signal.alarm(3)
            raw = chan.value
            volts = chan.voltage
            signal.alarm(0)
            print(f"  Raw: {raw:5d}  Voltage: {volts:.3f} V", flush=True)
            time.sleep(0.3)
        print("  SUCCESS â€“ device answered.")
        return True
    except Exception as e:
        try:
            signal.alarm(0)
        except Exception:
            pass
        print(f"  FAILED: {e}", flush=True)
        return False

print("=== ADS1115 software I2C diagnostic ===", flush=True)
print("Expected wiring:", flush=True)
print("  SDA â†’ pin 29 (GPIO5)", flush=True)
print("  SCL â†’ pin 31 (GPIO6)", flush=True)
print("  VDD â†’ 3.3 V", flush=True)
print("  GND â†’ GND", flush=True)
print("  ADDR â†’ GND", flush=True)

ok = try_bus(board.D6, board.D5, "normal (SCL=GPIO6, SDA=GPIO5)")
if not ok:
    ok = try_bus(board.D5, board.D6, "swapped (SCL=GPIO5, SDA=GPIO6)")

if not ok:
    print("\nBoth orders failed. Hardware check list:", flush=True)
    print("1. Power off Pi", flush=True)
    print("2. Reseat every wire (VDD, GND, SDA, SCL, ADDR)", flush=True)
    print("3. Confirm ADDR is tied to GND", flush=True)
    print("4. Confirm VDD is on 3.3 V", flush=True)
    print("5. Optional: temporarily move to hardware I2C", flush=True)
    print("   SDA â†’ pin 3, SCL â†’ pin 5, then run i2cdetect -y 1", flush=True)
else:
    print("\nUse the working pin order in the real slider script.", flush=True)
