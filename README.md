# Linux on the Samsung Galaxy Book3 Pro 360 (NP960QFG)

These are the drivers, settings and small tools I use to run CachyOS as the only system on my Galaxy Book3 Pro 360. They cover the camera, the battery, the trackpad, accents and the fingerprint reader.

I tested this on one laptop. Other Galaxy Book models may need different values, so check your hardware first.

## My setup

| Part | Detail |
|---|---|
| Laptop | Samsung Galaxy Book3 Pro 360, 960QFG, BIOS P07ALN.260.240415.SH |
| CPU and RAM | Intel Core i7-1360P, 16 GB |
| Distro | CachyOS (Arch based), KDE Plasma 6.8.4 on Wayland |
| Kernels | linux-cachyos 7.4.0, linux-cachyos-lts 6.18.68 |
| Disk | btrfs on LUKS, Limine, snapper snapshots |
| Power | tuned 2.29.0 with tuned-ppd, thermald 2.5.13, intel-lpmd 0.1.2 |
| Camera | libcamera 0.7.2, pipewire-libcamera 1.6.12 |

Hardware IDs, so you can compare:

| Device | ID |
|---|---|
| GPU | `8086:a7a0` |
| Camera (IPU6 + OV02C10) | `8086:a75d`, `OVTI02C1` |
| Wi-Fi | `8086:51f1` |
| Audio (ALC298) | `8086:51ca`, SSID `144d:c1ca` |
| Trackpad | `IMG4100:00 4D49:4150` |
| Touch screen / S Pen | `GXTP7936` / `WCOM016A` |
| Fingerprint reader | `1c7a:05a1` |

## What works

- **With no changes:** the kernel detects the touch screen and the S Pen, and applies its own speaker fix for this model. Samsung's four power modes are there too.
- **With the files in this repo:** camera, quieter power saver, trackpad zones, no cursor jumps while typing, and accents.
- **Partly checked:** the fingerprint reader is detected with a patched library. I haven't tested enrolling and logging in again after my last changes.
- **Not working:** the fan speed can't be read. The CPU also rarely reaches its deepest sleep states (C8/C10), and I don't know why yet.
- **Not tested:** battery drain during sleep, S Pen pressure, and a boot with the newest 7.4.0-6 kernel. The camera module does build for it.

Get the files first. All the commands below run from this folder:

```bash
git clone https://github.com/Danvegamo/galaxy-book3-pro-360-linux
cd galaxy-book3-pro-360-linux
```

## Camera

The kernel driver only accepts a 19.2 MHz clock, and this laptop gives the sensor 26 MHz. You have this problem if you see:

```
ov02c10 i2c-OVTI02C1:00: error -EINVAL: external clock 26000000 is not supported
```

The 26 MHz fix comes from [samsung-galaxy-book-linux-fixes](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes). I added two things: a `rotation` option, because the sensor is mounted upside down here, and support for kernel 7.4. You can see only my changes in [`changes-from-upstream-fix.patch`](camera/changes-from-upstream-fix.patch).

You need `dkms`, your kernel headers, `libcamera`, `libcamera-tools` and `pipewire-libcamera`. If Secure Boot is on, you also have to sign the module.

```bash
sudo cp -r camera/ov02c10-1.0 /usr/src/
sudo dkms install ov02c10/1.0
sudo install -Dm644 camera/ov02c10.conf /etc/modprobe.d/ov02c10.conf
sudo install -Dm644 camera/ov02c10.yaml /etc/libcamera/ipa/simple/ov02c10.yaml
install -Dm644 camera/50-camera-names.conf ~/.config/wireplumber/wireplumber.conf.d/50-camera-names.conf
sudo modprobe -r ov02c10; sudo modprobe ov02c10
systemctl --user restart wireplumber
cam -l
```

`cam -l` should list one internal front camera. In Brave or Chrome, turn on `chrome://flags/#enable-webrtc-pipewire-camera` if the camera doesn't show up.

After each kernel update, run `dkms status`. Kernel 7.4 broke this module once, and pacman only showed a warning.

To undo it: `sudo dkms remove ov02c10/1.0 --all`, delete the files you copied, and restart.

## Battery and heat

| Situation | Power use |
|---|---|
| Light use, power saver, 40 % brightness | median 7.2 W (5.9 to 8.8) |
| Quiet moments | 3.8 to 6.3 W |
| One app redrawing its window all the time | up to 11.6 W |
| Copying files | 14.9 W |

The first row is a short sample of 55 seconds. My battery holds 72.9 Wh of its original 73.9 Wh, after 337 cycles, and I stop charging at 90 %. At 7.2 W that works out to about 9 hours. That's a calculation, I haven't done a full discharge test.

I didn't measure each change alone, so I can't tell you how many watts each one saves. The biggest difference I measured came from apps that never stop working: one window redrawing all the time took it to 11.6 W.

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

## Trackpad

This laptop has a very big trackpad, so accidental touches are easy. This small service filters them:

- The right half of the bottom strip is right click, with a tap or a press.
- A still tap on the top or side edges is ignored.
- New touches are ignored while you type.
- Two-finger scroll and gestures work as usual.

It needs `python-evdev`. It reads the keyboard only to know when you press a key. It doesn't store what you type, and the service has no network access.

```bash
sudo install -Dm644 trackpad/trackpad_zones.py /usr/local/lib/trackpad-zones/trackpad_zones.py
sudo install -m644 trackpad/trackpad-zones.json /etc/trackpad-zones.json
sudo install -m644 trackpad/trackpad-zones.service /etc/systemd/system/
sudo systemctl enable --now trackpad-zones
```

Sizes are in millimeters in `/etc/trackpad-zones.json`. Restart the service after you change them. If you have another trackpad, change `TOUCHPAD` at the top of the script. To go back to normal: `sudo systemctl disable --now trackpad-zones`.

### If the cursor jumps while you type

Check if you use a tool that creates a virtual keyboard, like a key remapper. libinput pauses the trackpad when you type on the built-in keyboard, but it can treat a virtual one as an external USB keyboard. Then the pause never happens.

That was my problem. The fix was one argument, so the virtual keyboard says it's internal:

```python
UInput(name=NAME, bustype=e.BUS_I8042)
```

If you can't change the tool, add this to `/etc/libinput/local-overrides.quirks` with the name of your virtual keyboard, then log out and in:

```ini
[Virtual keyboard is internal]
MatchUdevType=keyboard
MatchName=your virtual keyboard name
AttrKeyboardIntegration=internal
```

## Accents with the space bar

I write in Spanish and English on a US keyboard, and I missed Quick Accent from PowerToys. Hold a letter and tap Space: `a` becomes `á`, then `à`, then `ä`. It also does `ñ`, `¿` and `¡`.

It needs `python-evdev` and the keyboard layout *English (US, intl., with AltGr dead keys)*. This program grabs your keyboards and has to see every key to work. It doesn't save anything and has no network access, but read the code before you install it.

```bash
sudo install -Dm644 quick-accent/quick-accent.py /usr/local/lib/quick-accent.py
sudo install -m644 quick-accent/quick-accent.service /etc/systemd/system/
sudo systemctl enable --now quick-accent
```

There's an optional mode where left Alt works like Command on a Mac for copy and paste. It's off by default, and you can turn it on in the service file.

## Fingerprint reader

The reader (`1c7a:05a1`) needs SDCP support that my distro's libfprint doesn't have. I built [libfprint-egismoc-sdcp](https://github.com/itAlex240/libfprint-egismoc-sdcp) at commit `3042c86`, put the library in `/opt/libfprint-sdcp/lib`, and pointed only fprintd to it:

```bash
sudo install -Dm644 fingerprint/sdcp.conf /etc/systemd/system/fprintd.service.d/sdcp.conf
sudo systemctl daemon-reload
sudo systemctl restart fprintd
fprintd-enroll
```

I don't include the compiled library here. It's third-party code that handles your login and your distro won't update it, so review it and build it yourself. To undo it, delete `sdcp.conf` and run the second and third commands again.

## Credits and license

- `ov02c10.c` is the Linux kernel driver (Intel), with the 26 MHz fix from [Andycodeman/samsung-galaxy-book-linux-fixes](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes) and my changes.
- The Samsung power modes come from [Joshua Grisham](https://github.com/joshuagrisham/samsung-galaxybook-extras)'s driver, now in the kernel.
- The fingerprint driver is by [itAlex240](https://github.com/itAlex240/libfprint-egismoc-sdcp).
- I wrote the scripts and this guide with help from Claude.

Everything is GPL-2.0, except `camera/ov02c10.yaml`, which is CC0-1.0. There's no warranty: these files change kernel modules and power settings, so have a snapshot ready.

If something is different on your Galaxy Book, open an issue with your model and the output of `lspci -nn`. Remove serial numbers first.

David Vega, [davidvega.org](https://davidvega.org)
