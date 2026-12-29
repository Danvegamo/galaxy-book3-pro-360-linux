# Linux on the Samsung Galaxy Book3 Pro 360

Drivers, power settings and small tools that make Linux work well on the Galaxy Book3 Pro 360 (NP960QFG): camera, battery, trackpad and accents. My KDE desktop is here too, if you want it.

![My desktop: KDE Plasma with a top bar, a dock, the file manager and a terminal](docs/images/desktop.webp)

**[Open the interactive guide](https://danvegamo.github.io/galaxy-book3-pro-360-linux/)** to choose your distro and parts, copy the exact commands and estimate your battery time.

[Quick start](#quick-start) · [What you get](#what-you-get) · [Distros](#distros) · [Battery](#battery) · [Desktop](#desktop) · [Other models](#other-galaxy-book-models) · [Credits](#credits)

## Quick start

```bash
git clone https://github.com/Danvegamo/galaxy-book3-pro-360-linux
cd galaxy-book3-pro-360-linux
./install.sh --dry-run all    # shows every command, changes nothing
./install.sh                  # asks which parts you want
```

The installer shows each command and asks before it runs it. To remove a part: `./install.sh --undo camera`.

> [!IMPORTANT]
> This changes kernel modules and power settings, and it comes with no warranty. Take a snapshot first. If Secure Boot is on, you also have to sign the camera module.

## What you get

| Part | What it fixes | Install | By hand |
|---|---|---|---|
| Camera | The kernel rejects its 26 MHz clock, and the image comes out upside down | `./install.sh camera` | [camera](camera/README.md) |
| Power | Intel devices that never sleep, and the fan in power saver | `./install.sh power` | [power](power/README.md) |
| Trackpad | Accidental touches on a very big trackpad, and cursor jumps while typing | `./install.sh trackpad` | [trackpad](trackpad/README.md) |
| Accents | Hold a letter and tap Space to get `á`, `ñ` or `ü`. Works on any laptop | `./install.sh accents` | [quick-accent](quick-accent/README.md) |
| Fingerprint | The reader needs a patched library | Only by hand | [fingerprint](fingerprint/README.md) |
| Desktop | Colors, bars and a pill with battery and network speed | `desktop/apply.sh` | [desktop](desktop/README.md) |

The touch screen, the S Pen, the speakers and Samsung's four power modes already work with a recent kernel. You don't need anything from here for those.

<details>
<summary><b>What doesn't work yet, and what I haven't tested</b></summary>

- The fan speed can't be read.
- The CPU rarely reaches its deepest sleep states (C8 and C10). I don't know why yet.
- The fingerprint reader works and unlocks the screen, but it forgot my finger once, right after I used Windows. [What to do](fingerprint/README.md#it-stopped-recognizing-my-finger).
- I haven't measured battery drain during sleep or tested S Pen pressure.
- The clean camera hasn't been tested in a real video call, or when the laptop sleeps during a call.

</details>

<details>
<summary><b>My exact setup and hardware IDs, so you can compare</b></summary>

| Part | Detail |
|---|---|
| Laptop | Samsung Galaxy Book3 Pro 360, 960QFG, BIOS P07ALN.260.240415.SH |
| CPU and RAM | Intel Core i7-1360P, 16 GB |
| Distro | CachyOS (Arch based), KDE Plasma 6.8.4 on Wayland |
| Kernels | linux-cachyos 7.4.0, linux-cachyos-lts 6.18.68 |
| Disk | btrfs on LUKS, Limine, snapper snapshots |
| Power | tuned 2.29.0 with tuned-ppd, thermald 2.5.13, intel-lpmd 0.1.2 |
| Camera software | libcamera 0.7.2, pipewire-libcamera 1.6.12 |

| Device | ID |
|---|---|
| GPU | `8086:a7a0` |
| Camera (IPU6 + OV02C10) | `8086:a75d`, `OVTI02C1` |
| Wi-Fi | `8086:51f1` |
| Audio (ALC298) | `8086:51ca`, SSID `144d:c1ca` |
| Trackpad | `IMG4100:00 4D49:4150` |
| Touch screen and S Pen | `GXTP7936` and `WCOM016A` |
| Fingerprint reader | `1c7a:05a1` |

</details>

## Distros

I use CachyOS every day, and that's the only one I've tested on the real laptop. For the others I ran the installer in a clean container: it installed the packages, built the camera module, and removed everything again.

| Distro | Kernel headers used | Installer and camera build | On the real laptop |
|---|---|---|---|
| CachyOS | 7.4.0 | Yes | Yes |
| Arch Linux | 7.3.11 | Yes | Not tested |
| Fedora 45 | 7.3.11 | Yes | Not tested |
| Fedora 43 | 7.3.6 | Yes | Not tested |
| Debian testing | 7.3.9 | Yes | Not tested |
| Ubuntu 26.04 | 7.0.0 | Yes | Not tested |
| openSUSE Tumbleweed | 7.3.10 | Yes | Not tested |

On other distros the installer tells you which packages you need. It doesn't support Fedora Silverblue or Bazzite, because their system is read-only.

## Battery

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/battery-dark.svg">
  <img src="docs/images/battery-light.svg" width="640" alt="Hours from 90 % to empty: light use 9.1, normal days 7.3, an app that never stops redrawing 5.7, copying files 4.4">
</picture>

In a normal week I get about 7 hours from 90 %, and about 9 with light use. I calculated these hours from the power I measured, and I haven't done a full discharge test. The battery holds 72.9 Wh after 338 cycles.

The biggest difference came from apps that never rest. With one window redrawing all the time, the battery would last more than three hours less than with light use. I didn't measure each setting alone, so I can't say how much each one saves.

To measure your own laptop, unplug it and run:

```bash
python3 power/battery-check.py
```

The settings and the numbers are in [power](power/README.md).

## Desktop

![The pill: battery and time left, CPU, RAM, watts, temperature, download and upload speed](docs/images/battery-pill.webp)

It works on any distro with KDE Plasma 6. It only changes your user, it never asks for sudo, and `--undo` restores what you had.

```bash
cd desktop
./apply.sh             # colors, icons, font and the pill
./apply.sh --panels    # also replaces your panels with my top bar and dock
./apply.sh --undo
```

<details>
<summary><b>More pictures</b></summary>

Before, with Plasma as it comes:

![Plasma with its default theme](docs/images/before.webp)

After:

![Empty desktop with the top bar and the dock](docs/images/desktop-empty.webp)

The menu:

![Application menu](docs/images/launcher.webp)

The colors in System Settings:

![System Settings with the color scheme](docs/images/colors.webp)

</details>

These pictures come from a clean demo session, and the numbers in the pill are an example. The packages it uses are in [desktop](desktop/README.md).

## Other Galaxy Book models

Start with [samsung-galaxy-book-linux-fixes](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes). It covers many more models than mine, with fixes for speakers and webcam.

My installer stops if your laptop isn't a 960QFG, except for the accents. `--any-model` skips that check, but read what each part does first. The rotation, the trackpad sizes and the 28 W limit are for this laptop.

If you try it on another model or distro, [tell me how it went](https://github.com/Danvegamo/galaxy-book3-pro-360-linux/issues/new/choose).

## Credits

Most of the hard work here was done by other people first.

| Project | What I use from it | What I added |
|---|---|---|
| Linux kernel, Intel | The `ov02c10` camera driver | |
| [Andycodeman/samsung-galaxy-book-linux-fixes](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes) | The 26 MHz clock fix for that driver | A `rotation` option and support for kernel 7.4 |
| [joshuagrisham/samsung-galaxybook-extras](https://github.com/joshuagrisham/samsung-galaxybook-extras) | Samsung's power modes and charge limit, now in the kernel | A profile that uses the quiet mode for power saver |
| [itAlex240/libfprint-egismoc-sdcp](https://github.com/itAlex240/libfprint-egismoc-sdcp) | The fingerprint driver | |
| Darkly, Klassy, Panel Colorizer, Papirus, Bibata, Inter | The desktop is built on them | Colors, layout, pill and wallpaper |

Andycodeman's repo also has its own fix for the upside-down camera (`ipu-bridge-fix`). It corrects the rotation in another kernel module. Mine does it inside the camera driver, so you only need one of the two.

I wrote the trackpad service, the accents tool, the pill, the installer and this guide with help from Claude.

## License

GPL-2.0, except `camera/ov02c10.yaml`, which is CC0-1.0. See [LICENSE](LICENSE).

David Vega, [davidvega.org](https://davidvega.org)
