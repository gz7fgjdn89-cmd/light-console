import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bridge.hue import get_lights

if __name__ == "__main__":
    lights = get_lights()
    for lid, data in lights.items():
        state = data["state"]
        print(f"{lid}: {data['name']}  on={state.get('on')}  bri={state.get('bri')}  reachable={state.get('reachable')}")
