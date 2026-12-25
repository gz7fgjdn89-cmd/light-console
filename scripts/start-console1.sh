#!/bin/bash
# Wait until the Waveshare panel is ready, then start Console 1 once.
set -e
for _ in $(seq 1 40); do
    if [ -r /dev/fb0 ] && [ -w /dev/fb0 ]; then
        break
    fi
    sleep 1
done
if [ ! -r /dev/fb0 ]; then
    echo "Console 1: /dev/fb0 is not ready" >&2
    exit 1
fi
cd /home/freddie/light-console
exec /usr/bin/python3 -u ui.py
