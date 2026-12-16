#!/bin/bash
# Install the qol-macros branch on the Pi. Run from a checkout of this branch:
#   bash deploy_qol.sh
# Backs up the live config first; prints how to roll back.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CFG=~/printer_data/config
BK="$CFG/backup-pre-qol-$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BK"
cp "$CFG"/printer.cfg "$CFG"/ebb-sb2209.cfg "$CFG"/nozzle_scrub.cfg "$BK"/
echo "Backed up to $BK"

for f in chimpbot_settings.cfg sb_leds.cfg print_start_end.cfg filament_macros.cfg quality_of_life.cfg; do
  cp "$HERE/config/$f" "$CFG/$f"
done

python3 "$HERE/tools/edit_cfg.py" "$(dirname "$CFG")"

curl -s -X POST http://localhost:7125/printer/restart > /dev/null
sleep 15
curl -s http://localhost:7125/printer/info | python3 -c "import sys,json; r=json.load(sys.stdin)['result']; print(r['state'], '-', r['state_message'])"
echo "Roll back: cp $BK/* $CFG/ && remove the five new .cfg files, then RESTART"
