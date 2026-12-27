#!/usr/bin/env python3
"""Measures how much power your laptop uses on battery and how long it would last.

    python3 power/battery-check.py        one minute
    python3 power/battery-check.py 600    ten minutes

It only reads /sys. It needs no root and saves nothing.
"""
import statistics
import sys
import time
from pathlib import Path


def read(bat, name):
    try:
        return int((bat / name).read_text())
    except (OSError, ValueError):
        return None


def watts(bat):
    power = read(bat, "power_now")
    if power is None:  # some laptops report current instead
        amps, volts = read(bat, "current_now"), read(bat, "voltage_now")
        if amps is None or volts is None:
            return None
        return abs(amps) * volts / 1e12
    return abs(power) / 1e6


def energy(bat, which):
    """Wh. which is "now", "full" or "full_design"."""
    wh = read(bat, f"energy_{which}")
    if wh is not None:
        return wh / 1e6
    charge, volts = read(bat, f"charge_{which}"), read(bat, "voltage_min_design") or read(bat, "voltage_now")
    return charge * volts / 1e12 if charge and volts else None


def main(seconds=60, root="/sys/class/power_supply", step=2):
    bats = [b for b in sorted(Path(root).glob("*")) if (b / "type").exists()
            and (b / "type").read_text().strip() == "Battery" and energy(b, "full")]
    if not bats:
        sys.exit("I can't find a battery.")
    bat = bats[0]
    if (bat / "status").read_text().strip() != "Discharging":
        sys.exit("Unplug the charger first, wait a minute and run it again.")
    print(f"Measuring for {seconds} seconds. Use the laptop as you normally do.")
    samples, end = [], time.monotonic() + seconds
    while True:
        value = watts(bat)
        if value:
            samples.append(value)
        if time.monotonic() >= end:
            break
        time.sleep(step)
    if not samples:
        sys.exit("The battery doesn't report its power use.")
    mid, now, full, design = statistics.median(samples), energy(bat, "now"), energy(bat, "full"), energy(bat, "full_design")
    print(f"Power use:   {mid:.1f} W (from {min(samples):.1f} to {max(samples):.1f})")
    if design:
        print(f"Battery:     {full:.1f} Wh of {design:.1f} Wh when new ({100 * full / design:.0f} %)")
    print(f"Time left:   {now / mid:.1f} h")
    print(f"Full charge: {full / mid:.1f} h, or {0.9 * full / mid:.1f} h from 90 %")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
