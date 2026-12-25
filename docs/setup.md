# Pi setup

These steps match the Console 1 Pi. The project folder is `/home/freddie/light-console`.

## Packages

The console uses the system `python3`, not a virtual environment.

```bash
sudo apt install python3-pygame python3-requests python3-gpiozero python3-lgpio python3-spidev python3-pip
python3 -m pip install --user vosk sounddevice meross-iot
sudo python3 -m pip install adafruit-circuitpython-ads1x15 adafruit-circuitpython-bitbangio
```

## Secrets

```bash
mkdir -p ~/.config/light-console
cp config/hue.env.example ~/.config/light-console/hue.env
cp config/meross.env.example ~/.config/light-console/meross.env
chmod 600 ~/.config/light-console/hue.env ~/.config/light-console/meross.env
```

Edit both files with the real bridge address, Hue key, and Meross login.

## Overlays

```bash
sudo cp overlays/waveshare35a.dtbo /boot/firmware/overlays/
sudo cp overlays/inmp441-mic.dtbo /boot/firmware/overlays/
```

`/boot/firmware/config.txt` needs:

```
dtparam=spi=on
dtoverlay=waveshare35a
dtparam=i2c_arm=on
dtoverlay=inmp441-mic
```

The microphone overlay source is `overlays/inmp441-mic.dts`. Rebuild it with:

```bash
dtc -@ -I dts -O dtb -o overlays/inmp441-mic.dtbo overlays/inmp441-mic.dts
```

## Boot services

```bash
sudo cp systemd/console1.service /etc/systemd/system/
sudo cp systemd/panel-blank.service /etc/systemd/system/
sudo cp systemd/lightdm.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable console1.service panel-blank.service
```

`lightdm.service` is the Pi display manager unit with the graphics-device wait removed. Install it only on this Waveshare setup.

## Start and stop

Start now:

```bash
python3 ui.py
```

Or:

```bash
sudo systemctl start console1.service
```

The on-screen power button asks for confirmation, then shuts the Pi down. After a successful shutdown the panel goes dark and the Pi light turns red.
