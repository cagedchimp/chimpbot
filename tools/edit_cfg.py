import re, sys
root = sys.argv[1]
p = root + "/config/printer.cfg"
s = open(p, encoding="utf-8").read()

def must(old, new, count=1):
    global s
    if s.count(old) != count:
        raise SystemExit("expected %d of %r, found %d" % (count, old[:60], s.count(old)))
    s = s.replace(old, new)

# 1. includes: drop KIAUH macros and the old SKR lighting file, add ChimpBot macros
must("[include kiauh_macros.cfg]\n",
     "#[include kiauh_macros.cfg]  # replaced by the ChimpBot macro files below (Dec 2026)\n"
     "[include chimpbot_settings.cfg]\n"
     "[include sb_leds.cfg]\n"
     "[include print_start_end.cfg]\n"
     "[include filament_macros.cfg]\n"
     "[include quality_of_life.cfg]\n")
must("[include Chamber_Lighting.conf]\n",
     "#[include Chamber_Lighting.conf]  # SKR-era duplicate; caselight is defined below\n")

# 2. stale extruder driver block (the EBB file now owns it)
old_tmc = ("[tmc2209 extruder]\n#uart_pin: PE1\ninterpolate: false\nrun_current: 0.5\n"
           "sense_resistor: 0.110\nstealthchop_threshold: 0\n")
must(old_tmc, "## [tmc2209 extruder] moved to ebb-sb2209.cfg (Dec 2026)\n")

# 3. remove the old PRINT_START / PRINT_END (now in print_start_end.cfg)
a = s.index("[gcode_macro PRINT_START]\n")
b = s.index("#####################################################################\n#  Chamber thermistor")
s = s[:a] + "## PRINT_START and PRINT_END live in print_start_end.cfg (Dec 2026)\n\n" + s[b:]

# 4. Tap mesh: travel lower between points
must("[bed_mesh]\nspeed: 500\nhorizontal_move_z: 10\n", "[bed_mesh]\nspeed: 500\nhorizontal_move_z: 5\n")
open(p, "w", encoding="utf-8", newline="\n").write(s)

# EBB file: extruder driver settings
e = root + "/config/ebb-sb2209.cfg"
t = open(e, encoding="utf-8").read()
old = "[tmc2209 extruder]\nuart_pin: EBBCan:gpio20\n"
assert t.count(old) == 1
t = t.replace(old, old + "interpolate: false\nrun_current: 0.5\nsense_resistor: 0.110\nstealthchop_threshold: 0\n")
open(e, "w", encoding="utf-8", newline="\n").write(t)

# nozzle scrub: purge into the bucket for PLA/PETG too
n = root + "/config/nozzle_scrub.cfg"
u = open(n, encoding="utf-8").read()
u2 = re.sub(r"variable_purge_temp_min:\s*240", "variable_purge_temp_min:      200", u)
assert u2 != u
open(n, "w", encoding="utf-8", newline="\n").write(u2)
print("ok")
