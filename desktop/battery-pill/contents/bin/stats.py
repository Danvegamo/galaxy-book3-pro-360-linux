#!/usr/bin/env python3
"""Prints one line of JSON with battery, CPU, RAM, temperature and network counters. Reads only /proc and /sys."""
import glob
import json
import os
import time


def text(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def num(path, default=0):
    try:
        return int(text(path))
    except ValueError:
        return default


def cpu_percent():
    def snap():
        v = [int(x) for x in text("/proc/stat").split("\n")[0].split()[1:]]
        return sum(v), v[3] + v[4]
    total1, idle1 = snap()
    time.sleep(0.12)
    total2, idle2 = snap()
    return round(100 * (1 - (idle2 - idle1) / max(1, total2 - total1)))


def ram():
    info = {}
    for line in text("/proc/meminfo").split("\n"):
        key, value = line.split(":", 1)
        info[key] = int(value.split()[0])
    total, used = info["MemTotal"], info["MemTotal"] - info["MemAvailable"]
    return {"ram_pct": round(100 * used / total), "ram_gib": round(used / 2**20, 1),
            "ram_total_gib": round(total / 2**20)}


def cpu_temp():
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if text(h + "/name") in ("coretemp", "k10temp", "zenpower"):
            return round(num(h + "/temp1_input") / 1000)
    return 0


def battery():
    found = [b for b in glob.glob("/sys/class/power_supply/*")
             if text(b + "/type") == "Battery" and text(b + "/scope") != "Device"]
    if not found:
        return {}
    b = found[0]
    if os.path.exists(b + "/charge_now"):
        volts = num(b + "/voltage_now") / 1e6
        now, full = (num(b + "/charge_" + k) / 1e6 * volts for k in ("now", "full"))
        watts = abs(num(b + "/current_now")) / 1e6 * volts
    else:
        now, full = (num(b + "/energy_" + k) / 1e6 for k in ("now", "full"))
        watts = abs(num(b + "/power_now")) / 1e6
    status = text(b + "/status")
    limit = num(b + "/charge_control_end_threshold", 100) or 100
    minutes = 0
    if watts > 0.5 and status == "Discharging":
        minutes = round(60 * now / watts)
    elif watts > 0.5 and status == "Charging":
        minutes = round(60 * max(0, full * limit / 100 - now) / watts)
    return {"bat_pct": num(b + "/capacity"), "bat_status": status, "bat_w": round(watts, 1),
            "bat_min": minutes, "bat_limit": limit}


def network():
    """Bytes received and sent since boot. Only real network cards: VPNs and containers would count twice."""
    down = up = 0
    for card in glob.glob("/sys/class/net/*"):
        if os.path.exists(card + "/device"):
            down += num(card + "/statistics/rx_bytes")
            up += num(card + "/statistics/tx_bytes")
    return {"net_down": down, "net_up": up, "net_at": time.monotonic()}


print(json.dumps({"cpu": cpu_percent(), "temp": cpu_temp(), **ram(), **battery(), **network()}))
