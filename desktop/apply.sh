#!/usr/bin/env bash
# Applies the desktop theme for your user only. Never needs sudo.
#   ./apply.sh            colours, window style, icons, cursor, fonts and the battery pill
#   ./apply.sh --panels   the same, and replaces your panels with the top bar and the dock
#   ./apply.sh --undo     puts back the settings you had before the first run
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cfg="${XDG_CONFIG_HOME:-$HOME/.config}"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
backup="${XDG_STATE_HOME:-$HOME/.local/state}/galaxybook-desktop/before"
files=(kdeglobals kwinrc plasmarc kcminputrc darklyrc plasmashellrc plasma-org.kde.plasma.desktop-appletsrc klassy)

say() { printf '==> %s\n' "$*"; }
skip() { printf '    skipped: %s\n' "$*"; }
kw() { kwriteconfig6 "$@"; }
found() { local d; for d in "$data" /usr/share /usr/local/share; do [[ -e "$d/$1" ]] && return 0; done; return 1; }

stop_shell() { kquitapp6 plasmashell >/dev/null 2>&1 || true; sleep 2; }
start_shell() {
  systemctl --user restart plasma-plasmashell.service 2>/dev/null && return
  stop_shell
  setsid -f plasmashell >/dev/null 2>&1
}
reload() {
  "${QDBUS:-qdbus6}" org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
}

undo() {
  [[ -d "$backup" ]] || { echo "There is no backup in $backup" >&2; exit 1; }
  say "Restoring your settings"
  # Plasma writes its config on exit, so it has to be closed before the files change.
  stop_shell
  local f
  for f in "${files[@]}"; do
    rm -rf "${cfg:?}/$f"
    [[ -e "$backup/$f" ]] && cp -a "$backup/$f" "$cfg/$f"
  done
  rm -rf "$data/plasma/desktoptheme/klassy-dark-mesa" "$data/color-schemes/MesaEstudio.colors" \
         "$data/plasma/plasmoids/org.davidvega.batterypill" "$data/wallpapers/weave.png"
  mv "$backup" "$backup-restored-$(date +%Y%m%d-%H%M%S)"
  start_shell; reload
  say "Done. Log out and in to finish."
}

panels=0
case "${1:-}" in
  --undo) undo; exit ;;
  --panels) panels=1 ;;
  "") ;;
  *) sed -n '2,5p' "$0"; exit 2 ;;
esac

[[ $EUID -ne 0 ]] || { echo "Run this as your user, without sudo." >&2; exit 1; }
for c in kwriteconfig6 plasma-apply-colorscheme plasmashell; do
  command -v "$c" >/dev/null || { echo "Missing $c. This theme needs KDE Plasma 6." >&2; exit 1; }
done

if [[ ! -d "$backup" ]]; then
  say "Saving your settings in $backup"
  mkdir -p "$backup.tmp"
  for f in "${files[@]}"; do [[ -e "$cfg/$f" ]] && cp -a "$cfg/$f" "$backup.tmp/$f"; done
  mv "$backup.tmp" "$backup"
fi

say "Colours"
install -Dm644 "$here/theme/MesaEstudio.colors" "$data/color-schemes/MesaEstudio.colors"
kw --file kdeglobals --group General --key AccentColor --delete
plasma-apply-colorscheme MesaEstudio >/dev/null

if found plasma/desktoptheme/klassy-dark; then
  say "Plasma style (Klassy Dark with these colours)"
  style="$data/plasma/desktoptheme/klassy-dark-mesa"
  rm -rf "$style"; mkdir -p "$(dirname "$style")"
  for d in /usr/share /usr/local/share; do
    [[ -d "$d/plasma/desktoptheme/klassy-dark" ]] && { cp -a "$d/plasma/desktoptheme/klassy-dark" "$style"; break; }
  done
  chmod -R u+w "$style"
  install -m644 "$here/theme/MesaEstudio.colors" "$style/colors"
  sed -i -e 's/"Id": "klassy-dark"/"Id": "klassy-dark-mesa"/' \
         -e 's/"Name": "Klassy Dark"/"Name": "Klassy Dark Mesa"/' "$style/metadata.json"
  plasma-apply-desktoptheme klassy-dark-mesa >/dev/null || true
else
  skip "Plasma style, Klassy isn't installed"
fi

if command -v klassy-settings >/dev/null; then
  say "Window borders (Klassy)"
  klassy-settings -f -i "$here/theme/MesaEstudio.klpw" >/dev/null 2>&1 || true
  klassy-settings -w MesaEstudio >/dev/null 2>&1 || true
  kw --file kwinrc --group org.kde.kdecoration2 --key library org.kde.klassy
  kw --file kwinrc --group org.kde.kdecoration2 --key theme Klassy
  kw --file kwinrc --group org.kde.kdecoration2 --key ButtonsOnLeft ""
  kw --file kwinrc --group org.kde.kdecoration2 --key ButtonsOnRight IAX
else
  skip "window borders, Klassy isn't installed"
fi

if compgen -G "/usr/lib*/qt6/plugins/styles/darkly6.so" >/dev/null || compgen -G "/usr/lib/*/qt6/plugins/styles/darkly6.so" >/dev/null; then
  say "App style (Darkly)"
  install -m644 "$here/theme/darklyrc" "$cfg/darklyrc"
  kw --file kdeglobals --group KDE --key widgetStyle Darkly
else
  skip "app style, Darkly isn't installed"
fi

if found icons/Papirus-Dark; then
  say "Icons (Papirus Dark)"
  kw --file kdeglobals --group Icons --key Theme Papirus-Dark
else
  skip "icons, Papirus isn't installed"
fi
if found icons/Bibata-Modern-Amber; then
  say "Cursor (Bibata Modern Amber)"
  kw --file kcminputrc --group Mouse --key cursorSize 24
  plasma-apply-cursortheme Bibata-Modern-Amber >/dev/null || true
else
  skip "cursor, Bibata isn't installed"
fi

style='-1,5,400,0,0,0,0,0,0,0,0,0,0,1'
if [[ -n "$(fc-list 'Inter' family; fc-list 'Inter Variable' family)" ]]; then
  say "Interface font (Inter)"
  for k in font menuFont toolBarFont; do kw --file kdeglobals --group General --key "$k" "Inter,10,$style"; done
  kw --file kdeglobals --group General --key smallestReadableFont "Inter,8,$style"
else
  skip "interface font, Inter isn't installed"
fi
if [[ -n "$(fc-list 'IBM Plex Mono' family)" ]]; then
  kw --file kdeglobals --group General --key fixed "IBM Plex Mono,10,$style"
else
  skip "fixed font, IBM Plex Mono isn't installed"
fi

say "Blur"
kw --file kwinrc --group Plugins --key blurEnabled true
kw --file kwinrc --group Effect-blur --key BlurStrength 5
kw --file kwinrc --group Effect-blur --key NoiseStrength 1

say "Battery pill"
widget="$data/plasma/plasmoids/org.davidvega.batterypill"
rm -rf "$widget"; mkdir -p "$(dirname "$widget")"
cp -r "$here/battery-pill" "$widget"

say "Wallpaper"
install -Dm644 "$here/wallpaper/weave.png" "$data/wallpapers/weave.png"
plasma-apply-wallpaperimage "$data/wallpapers/weave.png" >/dev/null || true

reload
start_shell

if [[ $panels == 1 ]]; then
  say "Panels"
  for _ in $(seq 20); do
    "${QDBUS:-qdbus6}" org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "" >/dev/null 2>&1 && break
    sleep 0.5
  done
  "${QDBUS:-qdbus6}" org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$(cat "$here/panels/panels.js")"
else
  echo "    Your panels are the same. Add the Battery Pill widget by hand, or run ./apply.sh --panels"
fi
say "Done. Open apps change after you restart them. To go back: ./apply.sh --undo"
