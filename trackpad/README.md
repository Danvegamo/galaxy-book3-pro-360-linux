# Trackpad

The short way is `./install.sh trackpad`. Below is the same thing by hand, step by step.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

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

## If the cursor jumps while you type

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
