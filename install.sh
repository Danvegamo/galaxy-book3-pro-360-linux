#!/usr/bin/env bash
# Installs the parts you choose. It shows every command and asks before running them.
#
#   ./install.sh                     asks which parts you want
#   ./install.sh camera power        installs only those parts
#   ./install.sh --dry-run camera    prints the commands and changes nothing
#   ./install.sh --undo camera       removes that part
#   ./install.sh --list              shows the parts
#
# Other options: --yes (don't ask), --no-packages (don't install packages),
#                --any-model (skip the laptop check)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

PARTS=(camera power trackpad accents)
dry=0 yes=0 undo=0 packages=1 any=0 chosen=()

usage() { sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
note() { printf '    note: %s\n' "$*"; }
title() { printf '\n==> %s\n' "$*"; }
run() {
  printf '    $ %s\n' "$*"
  [[ $dry == 1 ]] || "$@"
}
root() { if [[ $EUID -eq 0 ]]; then run "$@"; else run sudo "$@"; fi; }
ask() {
  [[ $yes == 1 || $dry == 1 ]] && return 0
  local answer
  read -r -p "$1 [y/N] " answer </dev/tty || return 1
  [[ $answer == [yY]* ]]
}

describe() {
  case $1 in
    camera)   echo "Camera driver with the 26 MHz clock and the right rotation" ;;
    power)    echo "Intel devices can sleep, quiet power saver, 28 W limit in long tasks" ;;
    trackpad) echo "Ignores edge taps and touches while typing, right-click zone" ;;
    accents)  echo "Hold a letter and tap Space to get its accent" ;;
  esac
}

for arg in "$@"; do
  case $arg in
    --dry-run) dry=1 ;;
    --yes|-y) yes=1 ;;
    --undo) undo=1 ;;
    --no-packages) packages=0 ;;
    --any-model) any=1 ;;
    --list) for p in "${PARTS[@]}"; do printf '%-10s %s\n' "$p" "$(describe "$p")"; done; exit ;;
    --help|-h) usage; exit ;;
    all) chosen=("${PARTS[@]}") ;;
    camera|power|trackpad|accents) chosen+=("$arg") ;;
    *) usage; die "I don't know '$arg'" ;;
  esac
done

# --- distro -----------------------------------------------------------------
os_id='' os_like='' os_name='unknown'
if [[ -r /etc/os-release ]]; then
  os_id=$(. /etc/os-release; echo "${ID:-}")
  os_like=$(. /etc/os-release; echo "${ID_LIKE:-}")
  os_name=$(. /etc/os-release; echo "${PRETTY_NAME:-$ID}")
fi
case " $os_id $os_like " in
  *" arch "*)                    family=arch ;;
  *" fedora "*)                  family=fedora ;;
  *" debian "*|*" ubuntu "*)     family=debian ;;
  *suse*)                        family=suse ;;
  *)                             family=other ;;
esac
# Bazzite, Silverblue and similar: /usr is read-only and packages are layered.
[[ -e /run/ostree-booted ]] && family=other

headers() {
  local base=/usr/lib/modules/$(uname -r)/pkgbase
  case $family in
    arch)   if [[ -r $base ]]; then echo "$(<"$base")-headers"; else echo linux-headers; fi ;;
    fedora) echo "kernel-devel-$(uname -r)" ;;
    debian) echo "linux-headers-$(uname -r)" ;;
    suse)   if [[ $(uname -r) == *-default ]]; then echo kernel-default-devel; else echo kernel-devel; fi ;;
  esac
}
packages_for() {
  case $family:$1 in
    arch:camera)     echo "dkms $(headers) libcamera libcamera-tools pipewire-libcamera" ;;
    fedora:camera)   echo "dkms $(headers) libcamera libcamera-tools libcamera-ipa pipewire-plugin-libcamera" ;;
    debian:camera)   echo "dkms $(headers) libcamera-tools libcamera-ipa pipewire-libcamera" ;;
    suse:camera)     echo "dkms $(headers) libcamera-cam libcamera-ipa" ;;
    *:power)         echo "tuned tuned-ppd" ;;
    arch:trackpad|arch:accents) echo "python-evdev" ;;
    *:trackpad|*:accents)       echo "python3-evdev" ;;
  esac
}
install_packages() {
  local list=()
  read -ra list <<<"$(packages_for "$1")"
  [[ $packages == 1 && ${#list[@]} -gt 0 ]] || return 0
  # shellcheck disable=SC2054
  case $family in
    arch)   root pacman -S --needed --noconfirm "${list[@]}" ;;
    fedora) root dnf install -y --allowerasing "${list[@]}" ;;
    debian) root apt-get update; root apt-get install -y "${list[@]}" ;;
    suse)   root zypper --non-interactive install "${list[@]}" ;;
    other)  note "I don't know how to install packages here. You need the equivalent of: ${list[*]}" ;;
  esac
}

# --- laptop -----------------------------------------------------------------
dmi() { cat "/sys/class/dmi/id/$1" 2>/dev/null || true; }
model=$(dmi product_name)
check_model() {
  if [[ $model == *960QFG* ]]; then
    echo "Laptop: $model, the one this was made for."
    return
  fi
  echo "Laptop: ${model:-unknown}. This was made for the Galaxy Book3 Pro 360 (960QFG)."
  [[ $any == 1 || $dry == 1 || $undo == 1 ]] && return
  echo "The camera rotation, the power limit and the trackpad size may be wrong for yours."
  [[ "${chosen[*]}" == accents ]] && return   # this part doesn't depend on the laptop
  die "Read the README first. If you still want to go on, add --any-model"
}

restart_wireplumber() {
  if [[ $EUID -ne 0 ]] && systemctl --user is-active wireplumber >/dev/null 2>&1; then
    run systemctl --user restart wireplumber
  fi
}

# --- camera -----------------------------------------------------------------
camera_install() {
  local src=/usr/src/ov02c10-1.0
  # An older copy has to leave DKMS first, or it keeps the old build.
  if command -v dkms >/dev/null && [[ -n $(dkms status ov02c10/1.0 2>/dev/null) ]]; then
    root dkms remove ov02c10/1.0 --all
  fi
  root install -d "$src"
  root install -m644 camera/ov02c10-1.0/ov02c10.c camera/ov02c10-1.0/Makefile camera/ov02c10-1.0/dkms.conf "$src/"
  root dkms install ov02c10/1.0
  root install -Dm644 camera/ov02c10.conf /etc/modprobe.d/ov02c10.conf
  root install -Dm644 camera/ov02c10.yaml /etc/libcamera/ipa/simple/ov02c10.yaml
  run install -Dm644 camera/50-camera-names.conf "$HOME/.config/wireplumber/wireplumber.conf.d/50-camera-names.conf"
  if command -v mokutil >/dev/null && mokutil --sb-state 2>/dev/null | grep -q enabled; then
    note "Secure Boot is on. Enroll the DKMS key (mokutil --import) or the module won't load."
  fi
  note "Restart to load the driver, then check it with: cam -l"
}
camera_undo() {
  if command -v dkms >/dev/null && [[ -n $(dkms status ov02c10/1.0 2>/dev/null) ]]; then
    root dkms remove ov02c10/1.0 --all
  fi
  root rm -rf /usr/src/ov02c10-1.0
  root rm -f /etc/modprobe.d/ov02c10.conf /etc/libcamera/ipa/simple/ov02c10.yaml
  run rm -f "$HOME/.config/wireplumber/wireplumber.conf.d/50-camera-names.conf"
  restart_wireplumber
  note "Restart to go back to your kernel's driver."
}

# --- power ------------------------------------------------------------------
power_install() {
  root install -Dm644 power/60-intel-runtime-pm.rules /etc/udev/rules.d/60-intel-runtime-pm.rules
  root install -Dm644 power/samsung-quiet/tuned.conf /etc/tuned/profiles/samsung-quiet/tuned.conf
  if [[ -r /etc/tuned/ppd.conf || $dry == 1 ]]; then
    [[ -e /etc/tuned/ppd.conf.original ]] || root cp /etc/tuned/ppd.conf /etc/tuned/ppd.conf.original
    root sed -i 's/^power-saver=.*/power-saver=samsung-quiet/' /etc/tuned/ppd.conf
  else
    note "There is no /etc/tuned/ppd.conf, so power saver doesn't use Samsung's quiet mode."
  fi
  root install -Dm644 power/cpu-power-limit.service /etc/systemd/system/cpu-power-limit.service
  root systemctl daemon-reload
  root systemctl enable --now cpu-power-limit
  root systemctl enable --now tuned tuned-ppd
  root systemctl restart tuned tuned-ppd
  note "The udev rule starts working after a restart."
}
power_undo() {
  root systemctl disable --now cpu-power-limit
  root rm -f /etc/systemd/system/cpu-power-limit.service /etc/udev/rules.d/60-intel-runtime-pm.rules
  if [[ -e /etc/tuned/ppd.conf.original ]]; then
    root mv /etc/tuned/ppd.conf.original /etc/tuned/ppd.conf
  fi
  root rm -rf /etc/tuned/profiles/samsung-quiet
  root systemctl daemon-reload
  root systemctl restart tuned tuned-ppd
  note "Restart to clear the power limit. tuned stays installed."
}

# --- trackpad and accents ---------------------------------------------------
trackpad_install() {
  root install -Dm644 trackpad/trackpad_zones.py /usr/local/lib/trackpad-zones/trackpad_zones.py
  if [[ -e /etc/trackpad-zones.json ]]; then
    note "I kept your /etc/trackpad-zones.json"
  else
    root install -Dm644 trackpad/trackpad-zones.json /etc/trackpad-zones.json
  fi
  root install -Dm644 trackpad/trackpad-zones.service /etc/systemd/system/trackpad-zones.service
  root systemctl daemon-reload
  root systemctl enable trackpad-zones
  root systemctl restart trackpad-zones
}
trackpad_undo() {
  root systemctl disable --now trackpad-zones
  root rm -f /etc/systemd/system/trackpad-zones.service /etc/trackpad-zones.json
  root rm -rf /usr/local/lib/trackpad-zones
  root systemctl daemon-reload
}
accents_install() {
  root install -Dm644 quick-accent/quick-accent.py /usr/local/lib/quick-accent.py
  root install -Dm644 quick-accent/quick-accent.service /etc/systemd/system/quick-accent.service
  root systemctl daemon-reload
  root systemctl enable quick-accent
  root systemctl restart quick-accent
  note "Choose the layout: English (US, intl., with AltGr dead keys)."
}
accents_undo() {
  root systemctl disable --now quick-accent
  root rm -f /etc/systemd/system/quick-accent.service /usr/local/lib/quick-accent.py
  root systemctl daemon-reload
}

# --- main -------------------------------------------------------------------
echo "Distro: $os_name ($family)"
if [[ ${#chosen[@]} -eq 0 ]]; then
  [[ -t 0 ]] || { usage; die "Tell me which parts you want"; }
  for p in "${PARTS[@]}"; do
    read -r -p "$p: $(describe "$p"). Include it? [y/N] " answer
    [[ $answer == [yY]* ]] && chosen+=("$p")
  done
  [[ ${#chosen[@]} -gt 0 ]] || { echo "Nothing chosen."; exit; }
fi
check_model
if [[ $dry == 0 ]]; then
  verb=install; [[ $undo == 1 ]] && verb=remove
  echo "This will $verb: ${chosen[*]}. Add --dry-run to see the commands first."
  ask "Go on?" || { echo "Nothing changed."; exit; }
fi
for p in "${chosen[@]}"; do
  title "$p"
  if [[ $undo == 1 ]]; then
    "${p}_undo"
  else
    install_packages "$p"
    "${p}_install"
  fi
done
if [[ $dry == 1 ]]; then printf '\nDry run: nothing changed.\n'; else printf '\nDone.\n'; fi
