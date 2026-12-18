#!/usr/bin/env python3
"""Copy the active Spoolman spool into Klipper's _SPOOL macro variables.

Polls Moonraker for the active spool id, reads the spool from Spoolman,
and runs SET_GCODE_VARIABLE when Klipper's copy is out of date (for
example after a spool change or a Klipper restart). Standard library only.
"""
import json
import time
import urllib.request

MOONRAKER = "http://localhost:7125"
SPOOLMAN = "http://localhost:7912"
INTERVAL = 5


def get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def post_gcode(script):
    req = urllib.request.Request(
        MOONRAKER + "/printer/gcode/script",
        data=json.dumps({"script": script}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        r.read()


def base_of(material):
    m = (material or "").upper().strip()
    for ch in "+-_":
        m = m.replace(ch, " ")
    parts = m.split()
    return parts[0] if parts else ""


def lit(s):
    # Value for SET_GCODE_VARIABLE: a Python string literal, quoted for the gcode parser
    s = "".join(ch for ch in (s or "") if ch not in "\\\"';#*")
    return '"' + repr(s) + '"'


def wanted():
    sid = get(MOONRAKER + "/server/spoolman/spool_id")["result"].get("spool_id")
    if not sid:
        return {"id": 0, "name": "", "material": "", "base": ""}
    spool = get(SPOOLMAN + "/api/v1/spool/%d" % int(sid))
    fil = spool.get("filament", {})
    vendor = (fil.get("vendor") or {}).get("name", "")
    name = " ".join(x for x in (vendor, fil.get("name", "")) if x)
    mat = (fil.get("material") or "").strip()
    return {"id": int(sid), "name": name, "material": mat.upper(), "base": base_of(mat)}


def current():
    q = get(MOONRAKER + "/printer/objects/query?gcode_macro%20_SPOOL")
    st = q["result"]["status"].get("gcode_macro _SPOOL")
    if st is None:
        return None
    return {k: st.get(k) for k in ("id", "name", "material", "base")}


def main():
    while True:
        try:
            want = wanted()
            cur = current()
            if cur is not None and cur != want:
                lines = ["SET_GCODE_VARIABLE MACRO=_SPOOL VARIABLE=id VALUE=%d" % want["id"]]
                for k in ("name", "material", "base"):
                    lines.append("SET_GCODE_VARIABLE MACRO=_SPOOL VARIABLE=%s VALUE=%s" % (k, lit(want[k])))
                post_gcode("\n".join(lines))
                print("synced", want, flush=True)
        except Exception as e:  # Klipper or Spoolman not ready, network blip, etc.
            print("waiting:", e, flush=True)
            time.sleep(15)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
