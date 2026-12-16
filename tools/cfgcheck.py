"""Offline check of a Klipper config tree: includes, duplicate keys, macro
templates (syntax), variable_ literals, and render tests of the new macros
against a mock printer state. Run with the klippy-env python."""
import ast, configparser, glob, io, os, re, sys
import jinja2

cfgdir = sys.argv[1]
env = jinja2.Environment('{%', '%}', '{', '}',
                         extensions=['jinja2.ext.do', 'jinja2.ext.loopcontrols'])
errors = []

def read_tree(path, seen):
    path = os.path.normpath(path)
    if path in seen:
        return ""
    seen.add(path)
    data = open(path, encoding="utf-8", errors="replace").read()
    data = data.split("#*# <---------------------- SAVE_CONFIG")[0]
    out = []
    for line in data.splitlines():
        m = re.match(r"^\[include\s+(.*?)\s*\]\s*(#.*)?$", line)
        if m:
            for inc in sorted(glob.glob(os.path.join(os.path.dirname(path), m.group(1)))):
                out.append(read_tree(inc, seen))
            continue
        out.append(line)
    return "\n".join(out) + "\n"

seen = set()
text = read_tree(os.path.join(cfgdir, "printer.cfg"), seen)
print("files read:", ", ".join(os.path.basename(x) for x in sorted(seen)))

# Klipper merges repeated sections; parse section by section the same way
cp = configparser.RawConfigParser(strict=False, inline_comment_prefixes=('#', ';'))
try:
    cp.read_string(text)
except Exception as e:
    errors.append("parse: %s" % e)

macros = {}
for sec in cp.sections():
    if sec.startswith("gcode_macro "):
        name = sec.split(None, 1)[1]
        macros[name.upper()] = sec
        g = cp.get(sec, "gcode", fallback="")
        try:
            env.from_string(g)
        except Exception as e:
            errors.append("template %s: %s" % (sec, e))
        for k, v in cp.items(sec):
            if k.startswith("variable_"):
                try:
                    ast.literal_eval(v)
                except Exception as e:
                    errors.append("variable %s.%s: %s" % (sec, k, e))
    if sec.startswith("delayed_gcode "):
        try:
            env.from_string(cp.get(sec, "gcode", fallback=""))
        except Exception as e:
            errors.append("template %s: %s" % (sec, e))

print("macros:", len(macros))

# ---- render tests with a mock printer -------------------------------------
def mvars(name):
    sec = macros[name.upper()]
    return {k[len("variable_"):]: ast.literal_eval(v) for k, v in cp.items(sec)
            if k.startswith("variable_")}

class Obj(dict):
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)

def O(d):
    if isinstance(d, dict):
        return Obj({k: O(v) for k, v in d.items()})
    if isinstance(d, list):
        return [O(x) for x in d]
    return d

def printer_state(objects, chamber=30.0):
    st = {
        "toolhead": {"axis_maximum": {"x": 350.0, "y": 350.0, "z": 330.0},
                     "position": {"x": 175.0, "y": 175.0, "z": 10.0}, "homed_axes": "xyz",
                     "extruder": "extruder"},
        "extruder": {"target": 0.0, "temperature": 25.0, "can_extrude": True},
        "temperature_sensor chamber": {"temperature": chamber},
        "fan_generic Nevermore": {"speed": 1.0},
        "pause_resume": {"is_paused": False},
        "print_stats": {"state": "standby"},
        "exclude_object": {"objects": objects},
        "neopixel sb_leds": {},
    }
    for n in macros:
        st["gcode_macro " + n] = mvars(n)
        st["gcode_macro " + n.lower()] = mvars(n)
    # Klipper lookups are by exact config name; add the as-written names
    for n, sec in macros.items():
        st[sec] = mvars(n)
    return O(st)

def render(name, params=None, printer=None):
    sec = macros[name.upper()]
    t = env.from_string(cp.get(sec, "gcode"))
    ctx = dict(mvars(name))
    ctx.update(printer=printer, params=params or {}, rawparams=" ".join(
        "%s=%s" % kv for kv in (params or {}).items()))
    out = t.render(ctx)
    return [l.strip() for l in out.splitlines() if l.strip()]

objs = [O({"name": "A", "polygon": [[120.0, 140.0], [180.0, 140.0], [180.0, 200.0], [120.0, 200.0]]}),
        O({"name": "B", "polygon": [[60.0, 90.0], [90.0, 90.0], [90.0, 110.0], [60.0, 110.0]]})]
tests = [
    ("PRINT_START", {"BED": "105", "EXTRUDER": "255", "CHAMBER": "0", "MATERIAL": "ABS"}, objs, 30.0),
    ("PRINT_START", {"BED": "60", "EXTRUDER": "210", "MATERIAL": "PLA"}, objs, 30.0),
    ("_SOAK_STEP", {"TARGET": "45"}, objs, 30.0),
    ("_SOAK_STEP", {"TARGET": "45"}, objs, 50.0),
    ("_ADAPTIVE_PURGE", {}, objs, 30.0),
    ("_ADAPTIVE_PURGE", {}, [], 30.0),
    ("PRINT_END", {}, objs, 30.0),
    ("_SB_SET", {"STATE": "printing"}, objs, 30.0),
    ("_SB_SET", {"STATE": "bogus"}, objs, 30.0),
    ("LOAD_FILAMENT", {"MATERIAL": "PETG"}, objs, 30.0),
    ("UNLOAD_FILAMENT", {}, objs, 30.0),
    ("M600", {}, objs, 30.0),
    ("PREHEAT", {"MATERIAL": "ABS"}, objs, 30.0),
    ("_PARK_OVER_BUCKET", {}, objs, 30.0),
    ("_CHIMP_AFTER_PRINT", {}, objs, 30.0),
]
for name, params, ob, ch in tests:
    try:
        out = render(name, params, printer_state(ob, ch))
        print("--- %s %s -> %d lines" % (name, params, len(out)))
        for l in out[:60]:
            print("    " + l)
    except Exception as e:
        errors.append("render %s %s: %r" % (name, params, e))

# ---- every command used by the new macros must exist -------------------------
builtin = set("""G0 G1 G4 G28 G90 G91 G92 M83 M82 M104 M109 M140 M190 M106 M107 M400 M117
SET_LED SET_PIN SET_FAN_SPEED SET_DISPLAY_TEXT RESPOND SAVE_GCODE_STATE RESTORE_GCODE_STATE
TURN_OFF_HEATERS BED_MESH_CLEAR BED_MESH_CALIBRATE QUAD_GANTRY_LEVEL CLEAR_PAUSE SET_GCODE_OFFSET
UPDATE_DELAYED_GCODE SET_IDLE_TIMEOUT PAUSE RESUME CANCEL_PRINT""".split())
newfiles = ["chimpbot_settings.cfg", "sb_leds.cfg", "print_start_end.cfg",
            "filament_macros.cfg", "quality_of_life.cfg"]
for f in newfiles:
    for line in open(os.path.join(cfgdir, f), encoding="utf-8"):
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("[") or s.startswith("{%") or ":" in s.split(" ")[0]:
            continue
        if line[0] not in " \t":
            continue
        cmd = re.sub(r"\{.*?\}", "", s).split()
        if not cmd:
            continue
        c = cmd[0].upper()
        if c.startswith("VARIABLE_") or c in ("DESCRIPTION",):
            continue
        if c not in builtin and c not in macros:
            errors.append("%s: unknown command %s  (%s)" % (f, c, s[:60]))

print()
print("ERRORS:" if errors else "NO ERRORS")
for e in errors:
    print("  " + e)
