#!/usr/bin/env python3
"""Paint the Waveshare panel black when the Pi shuts down.

The backlight LEDs on the 3.5 inch RPi LCD (A) are wired straight to 3.3 V,
so they stay lit while the Pi still supplies power. Black pixels make the
picture dark.

Do not unbind fb_ili9486 here. On this kernel, removing that driver races
with its deferred refresh and faults the kernel. Shutdown then stalls on a
white panel until the one-minute hardware watchdog reboots the Pi.

The ILI9486 driver also has no blank callback, so the controller cannot be
put to sleep while the driver still owns the SPI bus. Pass --restore to
put the text console back after a live test.
"""

import os
import sys
import time

SPI_DEV = "/sys/bus/spi/devices/spi0.0"
FB_DRIVER = "/sys/bus/spi/drivers/fb_ili9486"
SPIDEV_DRIVER = "/sys/bus/spi/drivers/spidev"
FB = "/dev/fb0"
# 480 x 320 x 16-bit, matching the panel framebuffer.
FB_BYTES = 480 * 320 * 2
VTCONSOLE_DIR = "/sys/class/vtconsole"


def write_sysfs(path, value):
    with open(path, "w", encoding="ascii") as handle:
        handle.write(value)


def driver_name():
    link = os.path.join(SPI_DEV, "driver")
    if not os.path.islink(link):
        return ""
    return os.path.basename(os.path.realpath(link))


def framebuffer_console():
    try:
        names = os.listdir(VTCONSOLE_DIR)
    except OSError:
        return ""
    for name in sorted(names):
        path = os.path.join(VTCONSOLE_DIR, name)
        try:
            with open(os.path.join(path, "name"), encoding="ascii") as handle:
                label = handle.read()
        except OSError:
            continue
        if "frame buffer" in label:
            return os.path.join(path, "bind")
    return ""


def set_framebuffer_console(bound):
    path = framebuffer_console()
    if not path:
        return
    try:
        write_sysfs(path, "1" if bound else "0")
    except OSError as exc:
        state = "restore" if bound else "detach"
        print(f"blank-panel: console {state} failed: {exc}", file=sys.stderr)


def paint_black():
    if not os.path.exists(FB):
        return False
    try:
        with open(FB, "wb", buffering=0) as handle:
            handle.write(b"\x00" * FB_BYTES)
    except OSError as exc:
        print(f"blank-panel: framebuffer write failed: {exc}", file=sys.stderr)
        return False
    return True


def blank():
    # Stop shutdown text from drawing over the black picture.
    set_framebuffer_console(False)
    painted = paint_black()
    # Give the driver one refresh so the black frame reaches the panel.
    time.sleep(0.1)
    if painted:
        print("blank-panel: panel painted black")
    else:
        print("blank-panel: panel was not painted", file=sys.stderr)


def restore():
    # Recover a panel left unbound by the old shutdown script.
    if driver_name() == "spidev":
        write_sysfs(os.path.join(SPIDEV_DRIVER, "unbind"), "spi0.0")
        time.sleep(0.05)
    if driver_name() != "fb_ili9486":
        write_sysfs(os.path.join(SPI_DEV, "driver_override"), "\n")
        write_sysfs(os.path.join(FB_DRIVER, "bind"), "spi0.0")
    for _ in range(20):
        if os.path.exists(FB):
            set_framebuffer_console(True)
            print("blank-panel: panel driver restored")
            return
        time.sleep(0.1)
    raise RuntimeError("framebuffer did not return after restore")


def main():
    if os.geteuid() != 0:
        print("blank-panel: run as root", file=sys.stderr)
        return 1
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "--restore":
            restore()
        else:
            blank()
    except Exception as exc:
        print(f"blank-panel: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
