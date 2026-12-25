#!/usr/bin/env python3
import time
import board
import adafruit_bitbangio as bitbangio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

# Software I2C: SDA = GPIO5 (pin 29), SCL = GPIO6 (pin 31).
# bitbangio.I2C takes SCL first, then SDA.
i2c = bitbangio.I2C(board.D6, board.D5)
ads = ADS.ADS1115(i2c, address=0x48)
chan = AnalogIn(ads, 0)

print("Slider on A0 – move it. Ctrl+C to stop.")
try:
    while True:
        print(f"Raw: {chan.value:5d}  Voltage: {chan.voltage:.3f} V")
        time.sleep(0.2)
except KeyboardInterrupt:
    print("Stopped.")