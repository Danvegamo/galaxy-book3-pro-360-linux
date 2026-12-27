# Battery and heat

The short way is `./install.sh power`. Below is the same thing by hand, step by step.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

| Situation | Power use |
|---|---|
| Light use, power saver, 40 % brightness | median 7.2 W (5.9 to 8.8) |
| Quiet moments | 3.8 to 6.3 W |
| One app redrawing its window all the time | up to 11.6 W |
| Copying files | 14.9 W |

The first row is a short sample of 55 seconds. My battery holds 72.9 Wh of its original 73.9 Wh, after 338 cycles, and I stop charging at 90 %. At 7.2 W that works out to about 9 hours. That's a calculation, I haven't done a full discharge test.

I didn't measure each change alone, so I can't tell you how many watts each one saves. The biggest difference I measured came from apps that never stop working: one window redrawing all the time took it to 11.6 W.

Over a normal week it used more. From 21 to 27 December 2026, UPower recorded 5.5 hours on battery and 48.9 Wh, so the average was 8.95 W. From 90 % that's about 7.3 hours.

## Measure yours

Unplug the charger and run this. It only reads `/sys`, it needs no root and it saves nothing. It should work on any Linux laptop.

```bash
python3 power/battery-check.py        # one minute
python3 power/battery-check.py 600    # ten minutes
```

## What I changed

**1. Let Intel devices sleep.** This turns on runtime power management for the built-in Intel devices. It doesn't touch the NVMe drive.

```bash
sudo install -m644 power/60-intel-runtime-pm.rules /etc/udev/rules.d/
```

**2. Use Samsung's quiet mode for power saver.** There's an [open report](https://github.com/joshuagrisham/samsung-galaxybook-extras/issues/95) for this same model: going from `low-power` to `balanced` can leave the fan off, and the CPU gets to 92 °C. I haven't seen it on mine, but this profile avoids that switch. It needs `tuned` and `tuned-ppd`, which replace power-profiles-daemon.

```bash
sudo install -Dm644 power/samsung-quiet/tuned.conf /etc/tuned/profiles/samsung-quiet/tuned.conf
sudo cp /etc/tuned/ppd.conf /etc/tuned/ppd.conf.original
sudo sed -i 's/^power-saver=.*/power-saver=samsung-quiet/' /etc/tuned/ppd.conf
sudo systemctl restart tuned tuned-ppd
```

**3. Keep the CPU at 28 W in long tasks.** It sets the sustained limit (PL1) at boot and after sleep. Short bursts can still go higher. It only matters under heavy load.

```bash
sudo install -m644 power/cpu-power-limit.service /etc/systemd/system/
sudo systemctl enable --now cpu-power-limit
```

**4. Stop charging at 90 %.** KDE has this in System Settings, in the power section. To check it: `cat /sys/class/power_supply/*/charge_control_end_threshold`.

To undo 1 to 3: delete the udev rule, restore `ppd.conf.original`, disable `cpu-power-limit`, and restart.
