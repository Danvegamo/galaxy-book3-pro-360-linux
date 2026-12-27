# Desktop theme

My KDE Plasma 6 desktop: dark warm colors, one orange accent, a floating top bar and a small dock. It works on any distro with Plasma 6, and it doesn't depend on the laptop. [Back to the main page](../README.md).

![Desktop with the top bar, the dock and two windows](../docs/images/desktop.webp)

## Packages

The script skips what you don't have, so you can start with just the colors.

| Package | What it does | On Arch or CachyOS |
|---|---|---|
| [Darkly](https://github.com/Bali10050/darkly) | Style of buttons and menus | AUR, `darkly` |
| [Klassy](https://github.com/paulmcauley/klassy) | Window borders and title bars | AUR, `klassy` |
| [Panel Colorizer](https://github.com/luisbocanegra/plasma-panel-colorizer) | The rounded islands of the bars | AUR, `plasma6-applets-panel-colorizer` |
| [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) | Icons | `papirus-icon-theme` |
| [Bibata](https://github.com/ful1e5/Bibata_Cursor) | Cursor | CachyOS or AUR, `bibata-cursor-theme` |
| [Inter](https://rsms.me/inter/) | Font | `inter-font` |

On other distros, follow each project's own instructions.

## Apply it

Run it as your normal user, from this folder. It never asks for sudo.

```bash
./apply.sh             # colors, window style, icons, cursor, font, wallpaper and the pill
./apply.sh --panels    # the same, plus the top bar and the dock
./apply.sh --undo      # back to what you had
```

> [!WARNING]
> `--panels` replaces your current panels. The script saves your settings the first time, in `~/.local/state/galaxybook-desktop/before`, and `--undo` restores them.

I tested `--panels` and `--undo` in a clean Plasma 6.8.4 session on CachyOS. I haven't tested other Plasma versions.

## The pill

![Pill with battery, CPU, RAM, watts, temperature and network speed](../docs/images/battery-pill.webp)

It's a Plasma widget. From left to right: battery and time left, CPU and RAM, watts and temperature, and download and upload speed. The numbers in this picture are an example.

The time left uses a moving average, so it doesn't jump on every reading. The network speed is the average since the last reading, every 8 seconds on battery and every 4 plugged in. It only counts real network cards, so a VPN doesn't count twice.

You can use it alone, without the theme:

```bash
kpackagetool6 -t Plasma/Applet -i battery-pill
```

Then right click your panel, choose *Add Widgets* and look for *Battery Pill*.

## Terminal

`theme/ghostty.conf` is my [Ghostty](https://ghostty.org) config, with the Catppuccin Mocha colors and JetBrainsMono Nerd Font. The script doesn't install it. Copy it to `~/.config/ghostty/config` if you want it.

## License

The colors, the scripts and the pill are GPL-2.0. The wallpaper is a pattern I made, and you can use it under the same license. The packages in the table belong to their authors and keep their own licenses. I don't include any of them here.
