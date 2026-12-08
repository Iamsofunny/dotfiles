#!/usr/bin/env python3
# ----------------------------------------------------------------------------
# WAYBAR CPU MODULE
# ----------------------------------------------------------------------------
# Bar:     overall usage % only.
# Tooltip: overall usage, CPU temperature, per-core usage (2 columns).
#
# Runs as one long-lived process and prints a JSON line per second, so Waybar
# just reads the stream: no process spawn per update, no state file on disk.
# Everything comes from /proc/stat and a hwmon temp file -- no psutil needed.
# ----------------------------------------------------------------------------

import glob
import json
import time

INTERVAL = 1.0          # seconds between updates
ICON = "\uf2db"         # nf-fa-microchip, shown after the percentage
HWMON_NAME = "k10temp"  # AMD CPU temps; use "coretemp" on Intel
HWMON_FILE = "temp1_input"


def hwmon_path(name, filename):
    """Find a hwmon dir by its `name` (indices like hwmon5 are not stable)."""
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            with open(f"{d}/name") as f:
                if f.read().strip() == name:
                    return f"{d}/{filename}"
        except OSError:
            continue
    return None


def read_stat():
    """(busy, total) ticks for the whole CPU plus one pair per logical core."""
    with open("/proc/stat") as f:
        rows = [line.split() for line in f if line.startswith("cpu")]
    samples = []
    for row in rows:
        ticks = [int(v) for v in row[1:9]]  # user..steal
        idle = ticks[3] + ticks[4]          # idle + iowait
        samples.append((sum(ticks) - idle, sum(ticks)))
    return samples[0], samples[1:]


def pct(prev, cur):
    dtotal = cur[1] - prev[1]
    return 100.0 * (cur[0] - prev[0]) / dtotal if dtotal > 0 else 0.0


TEMP_PATH = hwmon_path(HWMON_NAME, HWMON_FILE)


def temperature():
    if TEMP_PATH is None:
        return None
    try:
        with open(TEMP_PATH) as f:
            return int(f.read().strip()) / 1000.0
    except (OSError, ValueError):
        return None


def tooltip(usage, cores, temp):
    head = f"Util {usage:4.0f}%"
    if temp is not None:
        head += f"   Temp {temp:4.0f}°C"

    # Two columns of per-core numbers, split evenly.
    half = (len(cores) + 1) // 2
    left, right = cores[:half], cores[half:]
    lines = [head]
    for i in range(max(len(left), len(right))):
        cells = [
            f"C{i + col * half:02d} {chunk[i]:4.0f}%"
            for col, chunk in enumerate((left, right))
            if i < len(chunk)
        ]
        lines.append("   ".join(cells))
    return "\n".join(lines)


def main():
    prev_total, prev_cores = read_stat()
    time.sleep(INTERVAL)  # first update needs a real delta

    while True:
        total, cores = read_stat()
        usage = pct(prev_total, total)
        per_core = [pct(p, c) for p, c in zip(prev_cores, cores)]
        prev_total, prev_cores = total, cores

        print(json.dumps({
            "text": f"{usage:.0f}% {ICON} ",
            "tooltip": tooltip(usage, per_core, temperature()),
        }), flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
