# Hardware

Raspberry Pi 5, Waveshare 3.5 inch RPi LCD (A), and 3.3 V logic only.

## Panel

The panel uses the `waveshare35a` overlay and draws to `/dev/fb0`.

| Signal | BCM | Header pin |
| --- | --- | --- |
| LCD CS | GPIO8 | 24 |
| MOSI | GPIO10 | 19 |
| SCLK | GPIO11 | 23 |
| DC | GPIO24 | 18 |
| Reset | GPIO25 | 22 |

Touch uses the ADS7846 on SPI.

The backlight LEDs are wired to 3.3 V, so software cannot switch them off. Shutdown paints the picture black.

## Sliders

ADS1115 on software I2C:

| Signal | BCM | Header pin |
| --- | --- | --- |
| SDA | GPIO5 | 29 |
| SCL | GPIO6 | 31 |

Slider 1 on A0 is disconnected because its reading does not stay stable. Sliders 2 to 4 use A1 to A3.

## Dial and buttons

| Control | BCM | Header pin |
| --- | --- | --- |
| Dial A | GPIO12 | 32 |
| Dial B | GPIO13 | 33 |
| Button 1 | GPIO21 | 40 |
| Button 2 | GPIO16 | 36 |

Dial pin 34 is ground. Do not drive it.

## Microphone

INMP441:

| Signal | BCM | Header pin |
| --- | --- | --- |
| Clock | GPIO18 | 12 |
| Word select | GPIO19 | 35 |
| Data | GPIO20 | 38 |

GPIO18 is the microphone clock. Do not reuse it.

## Fan

The Pi 5 fan header follows CPU temperature. At 80 C the fan runs at full speed until the Pi cools to 65 C. If it stays at 80 C for 10 minutes, the console shuts down.
