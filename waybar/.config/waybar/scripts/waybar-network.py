#!/usr/bin/env python3
# ----------------------------------------------------------------------------
# WAYBAR NETWORK MODULE
# ----------------------------------------------------------------------------
# Bar:     just the state icon (wifi / ethernet / disconnected), fixed width.
# Tooltip: SSID + signal, IP, and up/down rates with totals.
#
# Replaces the native "network" module so the rates can live in the same
# tooltip. One long-lived process prints a JSON line per second (Waybar reads
# the stream); rates come from /sys/class/net counters, the slower-changing
# details (SSID, IP) are cached so we don't spawn a command every second.
# ----------------------------------------------------------------------------

import glob
import json
import re
import subprocess
import time

INTERVAL = 1.0          # seconds between bar updates
DETAIL_TTL = 10.0       # seconds between SSID/IP refreshes

ICON_WIFI = "\U000f0928"
ICON_ETHERNET = "\U000f0200"
ICON_DISCONNECTED = "\U000f092d"
UP = "\uf062"           # nf-fa-arrow-up
DOWN = "\uf063"         # nf-fa-arrow-down
UNITS = ("B", "K", "M", "G", "T")


def human(n):
    """Compact rate/size: 950B, 4.2K, 340K, 1.2M, 12M."""
    n = float(n)
    for unit in UNITS:
        if n < 1000 or unit == UNITS[-1]:
            if unit == "B" or n >= 10:
                return f"{n:.0f}{unit}"
            return f"{n:.1f}{unit}"
        n /= 1000


def default_iface():
    """Interface with the default route (lowest metric), else any up iface."""
    try:
        with open("/proc/net/route") as f:
            next(f)
            best = None
            for line in f:
                parts = line.split()
                if len(parts) < 8:
                    continue
                dest, mask, metric = parts[1], parts[7], int(parts[6])
                if dest == "00000000" and mask == "00000000":
                    if best is None or metric < best[0]:
                        best = (metric, parts[0])
        if best:
            return best[1]
    except OSError:
        pass

    for d in sorted(glob.glob("/sys/class/net/*")):
        iface = d.rsplit("/", 1)[-1]
        try:
            with open(f"{d}/operstate") as f:
                if iface != "lo" and f.read().strip() == "up":
                    return iface
        except OSError:
            continue
    return None


def counters(iface):
    try:
        with open(f"/sys/class/net/{iface}/statistics/rx_bytes") as f:
            rx = int(f.read())
        with open(f"/sys/class/net/{iface}/statistics/tx_bytes") as f:
            tx = int(f.read())
        return rx, tx
    except OSError:
        return None


def is_wireless(iface):
    return glob.glob(f"/sys/class/net/{iface}/wireless") != []


def ssid(iface):
    try:
        out = subprocess.run(
            ["nmcli", "-t", "-f", "GENERAL.CONNECTION", "device", "show", iface],
            capture_output=True, text=True, timeout=2,
        ).stdout
        value = out.strip().split(":", 1)[-1].replace("\\:", ":")
        return value or None
    except (OSError, subprocess.SubprocessError):
        return None


def signal_percent(iface):
    """/proc/net/wireless link quality for the interface, as a percentage."""
    try:
        with open("/proc/net/wireless") as f:
            next(f)
            next(f)
            for line in f:
                name, rest = line.split(":", 1)
                if name.strip() != iface:
                    continue
                quality = float(rest.split()[1].rstrip("."))
                return min(round(quality * 100 / 70), 100)
    except (OSError, ValueError, IndexError):
        pass
    return None


def ipv4(iface):
    try:
        out = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "dev", iface],
            capture_output=True, text=True, timeout=2,
        ).stdout
        m = re.search(r"inet (\S+)", out)
        return m.group(1) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def main():
    iface = default_iface()
    prev = counters(iface) if iface else None
    prev_t = time.monotonic()
    detail, detail_iface, detail_t = None, None, 0.0
    time.sleep(INTERVAL)  # first update needs a real delta

    while True:
        now_t = time.monotonic()
        dt = max(now_t - prev_t, 1e-3)
        prev_t = now_t

        cur_iface = default_iface()
        cur = counters(cur_iface) if cur_iface else None

        if cur is None or cur_iface != iface or prev is None:
            up_rate = down_rate = 0.0
        else:  # counters are monotonic per interface, but clamp on reset
            up_rate = max(cur[1] - prev[1], 0) / dt
            down_rate = max(cur[0] - prev[0], 0) / dt
        iface, prev = cur_iface, cur

        if iface is None:
            text = ICON_DISCONNECTED
            tooltip = "Disconnected"
        else:
            wireless = is_wireless(iface)
            text = ICON_WIFI if wireless else ICON_ETHERNET

            if iface != detail_iface or now_t - detail_t > DETAIL_TTL:
                detail = (
                    (ssid(iface), signal_percent(iface)) if wireless else (None, None),
                    ipv4(iface),
                )
                detail_iface, detail_t = iface, now_t
            (net_name, signal), addr = detail

            head = []
            if net_name:
                head.append(f"{net_name}  {signal}%" if signal else net_name)
            head.append(addr or iface)

            tooltip = "\n".join(head + [
                f"{UP} {human(up_rate)}/s    total {human(cur[1])}",
                f"{DOWN} {human(down_rate)}/s    total {human(cur[0])}",
            ])

        print(json.dumps({
            "text": text,
            "tooltip": tooltip,
            "class": "disconnected" if iface is None
                     else ("wifi" if is_wireless(iface) else "ethernet"),
        }), flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
