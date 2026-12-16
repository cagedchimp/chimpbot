# ChimpBot quality-of-life macros (branch `qol-macros`)

Built 16 Dec 2026 on top of `can-toolhead-ebb`. Nothing here is live on the
printer until it is installed with the steps below.

## What changes

| File | What it does |
|---|---|
| `config/chimpbot_settings.cfg` | All tunables in one place (`_CHIMP`): material temps, chamber target, soak cap, park spot, load length. Mainsail's `_CLIENT_VARIABLE` (park front-centre on pause, park rear on cancel, 12 h pause timeout, LED hooks). `[gcode_arcs]` moved here from `kiauh_macros.cfg`. |
| `config/print_start_end.cfg` | New `PRINT_START` / `PRINT_END` (see below). `START_PRINT` / `END_PRINT` kept as aliases. |
| `config/filament_macros.cfg` | `LOAD_FILAMENT` / `UNLOAD_FILAMENT` with material presets and a tip-forming unload, `PURGE_MORE`, `M701` / `M702`, and `M600` with a Mainsail dialog (Load, Purge more, Unload again, Resume). |
| `config/quality_of_life.cfg` | `PREHEAT MATERIAL=ABS`, `COOLDOWN`, `PARK_FRONT`, `CG28`, lights off 15 min after a print, and a startup routine. |
| `config/sb_leds.cfg` | Stealthburner LED states: `STATUS_IDLE`, `_HOMING`, `_HEATING`, `_LEVELING`, `_MESHING`, `_CLEANING`, `_PRINTING`, `_DONE`, `_PAUSED`, `_ERROR`, `_OFF`. |
| `config/printer.cfg` | Includes the files above; drops `kiauh_macros.cfg` (its PAUSE/RESUME/CANCEL overrode Mainsail's, and its `LOAD_FILAMENT` ran a bed mesh) and `Chamber_Lighting.conf` (SKR pin); old `PRINT_START`/`PRINT_END` removed; bed mesh travels at Z5 instead of Z10. |
| `config/ebb-sb2209.cfg` | Extruder driver settings moved here from `printer.cfg`. |
| `config/nozzle_scrub.cfg` | Purges into the bucket from 200 °C, so PLA and PETG purge too. |

### PRINT_START, step by step

1. LEDs and lights on, home only if needed.
2. Bed to temperature. For ABS, ASA, PC and nylon the Nevermore starts, and the
   print waits for the chamber sensor to reach `CHAMBER` (default 45 °C), one
   minute at a time, for at most 20 minutes. `SOAK=0` skips it, `SOAK=10` forces 10 min.
3. Nozzle at 150 °C (Tap-safe), wipe, QGL, home Z, adaptive bed mesh.
4. Heat to print temperature over the purge bucket, scrub, purge line in front of the parts.

## Slicer setup

Start gcode (OrcaSlicer):

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer] CHAMBER=[chamber_temperature] MATERIAL=[filament_type]
```

End gcode: `PRINT_END`. Turn on **Label objects** (adaptive mesh and purge use it).

## Install (on the Pi)

`deploy_qol.sh` in this folder does it: it backs up the live config to
`~/printer_data/config/backup-pre-qol-<date>/`, copies the new files, applies
the `printer.cfg` / `ebb-sb2209.cfg` / `nozzle_scrub.cfg` edits to the live
files, then restarts Klipper. To roll back, copy the backup folder's files
back and restart.

## Test checklist (empty bed, someone at the printer)

- [ ] Klipper restarts to Ready; LEDs go blue and the console says "ChimpBot ready".
- [ ] `STATUS_PRINTING`, `STATUS_HEATING`, `STATUS_OFF` change the LEDs.
- [ ] `PREHEAT MATERIAL=PLA`, then `COOLDOWN`.
- [ ] `LOAD_FILAMENT MATERIAL=PLA`: plastic just starts coming out before the purge. If not, change `variable_load_length`.
- [ ] `UNLOAD_FILAMENT`: the tip comes out clean and pointed.
- [ ] A short PLA print with the new start gcode: watch each `ChimpBot:` step in the console.
- [ ] During that print: `M600` from the console. The dialog appears; Load, Purge more and Resume work.
- [ ] Cancel a print: it parks at the back, heaters off, LEDs to idle.
- [ ] An ABS print: Nevermore on, chamber wait shows progress, the filter runs 10 min after the print.
