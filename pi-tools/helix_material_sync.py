#!/usr/bin/env python3
"""Copy the material set on HelixScreen's spool card into Klipper's
loaded_material record (material.cfg), so PRINT_START's check uses it.
HelixScreen writes the card to Moonraker's database: namespace lane_data.
Waits while Klipper is busy (load, unload, print) so it never queues."""
import json, time, urllib.request, re

M = "http://localhost:7125"
POLL_S = 5

def get(path):
    with urllib.request.urlopen(M + path, timeout=5) as r:
        return json.load(r)["result"]

def screen_material():
    try:
        lanes = get("/server/database/item?namespace=lane_data")["value"]
    except Exception:
        return None
    for lane in lanes.values():
        if lane.get("writer") == "helixscreen" and lane.get("lane_name") == "bypass":
            return (lane.get("material") or lane.get("filament_type") or "").strip().upper()
    return None

def klipper_state():
    st = get("/printer/objects/query?save_variables&print_stats=state&idle_timeout=state")["status"]
    mat = str(st["save_variables"]["variables"].get("loaded_material", "")).upper()
    busy = (st["print_stats"]["state"] in ("printing", "paused")
            or st["idle_timeout"]["state"] == "Printing")
    return mat, busy

def send(script):
    req = urllib.request.Request(M + "/printer/gcode/script",
        data=json.dumps({"script": script}).encode(),
        headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30).read()

last = None
while True:
    try:
        sm = screen_material()
        if sm is not None and sm != last:
            if last is None or not re.fullmatch(r"[A-Z0-9+\-]{1,16}", sm):
                last = sm  # startup, or a cleared/odd value: just remember it
            else:
                km, busy = klipper_state()
                if sm == km:
                    last = sm
                elif not busy:
                    send("SET_MATERIAL MATERIAL=" + sm)
                    last = sm
    except Exception:
        pass
    time.sleep(POLL_S)
