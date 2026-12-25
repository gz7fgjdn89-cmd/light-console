import requests
from bridge.config import BRIDGE_IP, API_KEY

BASE = f"http://{BRIDGE_IP}/api/{API_KEY}"

def get_lights():
    r = requests.get(f"{BASE}/lights", timeout=5)
    r.raise_for_status()
    return r.json()

def get_light(light_id):
    r = requests.get(f"{BASE}/lights/{light_id}", timeout=5)
    r.raise_for_status()
    return r.json()

def set_light(light_id, **state):
    """Send on/off, brightness, or color to one lamp."""
    r = requests.put(f"{BASE}/lights/{light_id}/state", json=state, timeout=5)
    r.raise_for_status()
    return r.json()

def get_scenes():
    r = requests.get(f"{BASE}/scenes", timeout=5)
    r.raise_for_status()
    return r.json()

def set_group(group_id, **body):
    """Send one action to a Hue group. Group 0 is every lamp."""
    r = requests.put(f"{BASE}/groups/{group_id}/action", json=body, timeout=5)
    r.raise_for_status()
    return r.json()

def turn_all_off():
    """Switch off every lamp on the bridge."""
    return set_group(0, on=False)

def recall_scene(group_id, scene_id):
    """Play one Hue scene in the room it belongs to."""
    r = requests.put(
        f"{BASE}/groups/{group_id}/action",
        json={"scene": scene_id},
        timeout=5,
    )
    r.raise_for_status()
    return r.json()
