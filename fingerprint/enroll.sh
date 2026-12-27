#!/usr/bin/env bash
# Enrolls a finger and checks that the reader really kept it.
# Usage: fingerprint/enroll.sh [finger]     (default: right-index-finger)
# Run it as your user, not with sudo, from a terminal on the laptop itself.
set -uo pipefail
finger=${1:-right-index-finger}
me=$(id -un)

say() { printf '\n\033[1m%s\033[0m\n' "$1"; }
fail() { printf '\n\033[31m%s\033[0m\n' "$1" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "Run this without sudo: the finger has to belong to your user."
command -v fprintd-enroll >/dev/null || fail "fprintd is not installed."
grep -qx 1c7a /sys/bus/usb/devices/*/idVendor 2>/dev/null || fail "I can't see the Egis reader (1c7a:05a1)."
systemctl show fprintd -p Environment | grep -q sdcp ||
  say "Warning: fprintd is not using the SDCP library. The reader will probably forget the finger. See fingerprint/README.md."

say "1 of 3 - Enrolling $finger"
echo "First your password: a window asks for it and closes after about 25 seconds."
echo "Then touch the reader and lift, about 10 times. Move the finger a little each time."
[ -t 0 ] && read -rp "Press Enter when you are ready. "
fprintd-enroll -f "$finger" "$me" || fail "The finger was not enrolled. If it says 'duplicate', run: fprintd-delete $me"

say "2 of 3 - Checking it"
echo "Touch the reader once more with the same finger."
ok=0
for _ in 1 2 3; do
  out=$(fprintd-verify -f "$finger" "$me" 2>&1); echo "$out"
  case "$out" in *verify-match*) ok=1; break ;; *"not found on the devices storage"*) break ;; esac
  echo "No match. Try again."
done

say "3 of 3 - Checking that the reader kept it"
out=$(fprintd-list "$me" 2>&1); echo "$out"
case "$out" in *"$finger"*) ;; *) fail "The reader forgot the finger. fprintd is probably using a library without SDCP." ;; esac
[ "$ok" = 1 ] || fail "The finger is saved but it didn't match. Run this again and cover more of the fingertip."
say "Done. Lock the screen and touch the reader to try it."
