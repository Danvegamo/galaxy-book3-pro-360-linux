#!/usr/bin/env python3
"""quick-accent: PowerToys-style Quick Accent for Linux (Wayland/X11), using the Space key.

Hold a letter and tap Space to get its accent; each extra Space moves to the next one
(a -> á -> à -> ä). Shift gives capitals. ? + Space = ¿, ! + Space = ¡.

How: it grabs the physical keyboards (evdev) and forwards them through a virtual one (uinput).
Accents are typed with AltGr from the "us altgr-intl" layout, so that layout must be active:
English (US, intl., with AltGr dead keys).
If the process dies, the kernel releases the keyboards and they work again.
"""
import os, sys, time, struct, selectors
from evdev import InputDevice, UInput, ecodes as e, list_devices

NAME = "quick-accent virtual keyboard"
RA, GRAVE = e.KEY_RIGHTALT, e.KEY_GRAVE
SHIFTS = {e.KEY_LEFTSHIFT, e.KEY_RIGHTSHIFT}
HOLD_MS = int(os.environ.get("QA_HOLD_MS", "300"))  # like the PowerToys input delay
BLOCKERS = {e.KEY_LEFTCTRL, e.KEY_RIGHTCTRL, e.KEY_LEFTALT, e.KEY_RIGHTALT,
            e.KEY_LEFTMETA, e.KEY_RIGHTMETA}

# Each variant is a list of steps (key, drop_shift). Steps with RA also hold AltGr.
def ag(k, noshift=False): return [("RA", k, noshift)]
def grave(k): return [("RA", GRAVE, True), ("", k, False)]

VARIANTS = {
    e.KEY_A: [ag(e.KEY_A), grave(e.KEY_A), ag(e.KEY_Q)],      # á à ä
    e.KEY_E: [ag(e.KEY_E), grave(e.KEY_E)],                   # é è
    e.KEY_I: [ag(e.KEY_I), grave(e.KEY_I)],                   # í ì
    e.KEY_O: [ag(e.KEY_O), grave(e.KEY_O), ag(e.KEY_P)],      # ó ò ö
    e.KEY_U: [ag(e.KEY_U), grave(e.KEY_U), ag(e.KEY_Y)],      # ú ù ü
    e.KEY_N: [ag(e.KEY_N)],                                   # ñ
    e.KEY_C: [ag(e.KEY_COMMA)],                               # ç
}
SHIFTED = {  # only with Shift: ? -> ¿ (Shift dropped), ! -> ¡ (Shift kept)
    e.KEY_SLASH: [ag(e.KEY_SLASH, noshift=True)],
    e.KEY_1: [ag(e.KEY_1)],
}

# Optional Command layer (QA_CMD_LAYER=1): left Alt + C/V/X/Z/A/S act as copy, paste, etc.
# Copy and paste go out as Ctrl+Insert and Shift+Insert, so they do not interrupt a terminal program.
CMD_LAYER = os.environ.get("QA_CMD_LAYER") == "1"
CMD = e.KEY_LEFTALT
CMD_KEYS = {e.KEY_C, e.KEY_V, e.KEY_X, e.KEY_Z, e.KEY_A, e.KEY_S}
CMD_OFF = {e.KEY_LEFTCTRL, e.KEY_RIGHTCTRL, e.KEY_RIGHTALT, e.KEY_LEFTMETA, e.KEY_RIGHTMETA}


class Core:
    def __init__(self, emit):
        self.emit = emit            # emit(code, value) + syn
        self.down = set()           # physical keys held down
        self.active = None          # held letter that has accents
        self.idx = -1
        self.space_eaten = False
        self.t_active = 0.0
        self.cmd = False            # Command layer on: apps see Ctrl instead of Alt
        self.eaten = set()          # keys already sent as another combination

    def command(self, code, value):
        """True if the Command layer already handled this event."""
        if not CMD_LAYER: return False
        if code in self.eaten:
            if value == 0: self.eaten.discard(code)
            return True
        if code == CMD:
            if not self.cmd: return False
            if value == 0:          # Alt is already released outside: only Ctrl is left
                self.cmd = False; self.emit(e.KEY_LEFTCTRL, 0)
            return True
        if value != 1 or code in SHIFTS: return False
        if code in CMD_KEYS and CMD in self.down and not (self.down & CMD_OFF):
            if not self.cmd:        # Ctrl goes in before Alt comes out, so menus do not open
                self.cmd = True
                self.emit(e.KEY_LEFTCTRL, 1); self.emit(CMD, 0)
            self.active, self.idx = None, -1
            if code in (e.KEY_C, e.KEY_V) and not (self.down & SHIFTS):
                if code == e.KEY_C:
                    self.tap(e.KEY_INSERT)
                else:
                    self.emit(e.KEY_LEFTCTRL, 0); self.emit(e.KEY_LEFTSHIFT, 1)
                    self.tap(e.KEY_INSERT)
                    self.emit(e.KEY_LEFTSHIFT, 0); self.emit(e.KEY_LEFTCTRL, 1)
                self.eaten.add(code)
                return True
            return False
        if self.cmd:                # another key (Tab, Space...): back to normal Alt
            self.cmd = False
            self.emit(CMD, 1); self.emit(e.KEY_LEFTCTRL, 0)
        return False

    def variants(self, code):
        if code in VARIANTS: return VARIANTS[code]
        if code in SHIFTED and self.down & SHIFTS: return SHIFTED[code]
        return None

    def tap(self, code):
        self.emit(code, 1); self.emit(code, 0)

    def type_variant(self, steps):
        shifts = self.down & SHIFTS
        for mod, code, noshift in steps:
            if noshift:
                for s in shifts: self.emit(s, 0)
            if mod == "RA": self.emit(RA, 1)
            self.tap(code)
            if mod == "RA": self.emit(RA, 0)
            if noshift:
                for s in shifts: self.emit(s, 1)

    def handle(self, code, value, t=None):
        t = time.monotonic() if t is None else t
        if value == 1: self.down.add(code)
        elif value == 0: self.down.discard(code)

        if self.command(code, value): return

        if code == e.KEY_SPACE:
            held = (t - self.t_active) * 1000 >= HOLD_MS
            if value == 1 and self.active is not None and (held or self.idx >= 0):
                vs = self.variants(self.active)
                if vs:
                    self.tap(e.KEY_BACKSPACE)   # deletes the letter or the previous accent
                    self.idx = (self.idx + 1) % len(vs)
                    self.type_variant(vs[self.idx])
                    self.space_eaten = True
                    return
            if self.space_eaten and value in (0, 2):
                if value == 0: self.space_eaten = False
                return
            self.emit(code, value); return

        if code == self.active:
            if value == 2: return                      # no auto-repeat while choosing
            if value == 0: self.active, self.idx = None, -1
            return                                     # the letter was already typed on press

        if value == 1:
            if self.variants(code) and not (self.down & BLOCKERS):
                # On Wayland the app repeats a key while it stays pressed on the virtual keyboard.
                # So the letter is sent as a full press and release, and held only here.
                self.active, self.idx, self.t_active = code, -1, t
                self.tap(code); return
            elif code not in SHIFTS:
                self.active, self.idx = None, -1
        self.emit(code, value)


MOUSE_WORDS = ("mouse", "master", "anywhere", "trackball", "touchpad", "trackpad", "vertical", "lift", "pen", "stylus")
# Virtual keyboards from other apps are not grabbed, or keys would be doubled.
VIRTUAL_WORDS = ("rustdesk", "vicinae", "uinput", "virtual")


def is_keyboard(dev):
    # Logitech hidpp keyboards (MX Keys) declare REL and BTN_LEFT like a mouse:
    # they are told apart by name. Anything that is not a key is passed through.
    keys = dev.capabilities().get(e.EV_KEY, [])
    name = dev.name.lower()
    return (not name.startswith("quick-accent") and e.KEY_A in keys and e.KEY_SPACE in keys
            and not any(w in name for w in MOUSE_WORDS + VIRTUAL_WORDS))


def main():
    ui = UInput(name=NAME, bustype=e.BUS_I8042)  # internal bus: libinput pauses the trackpad while typing
    sel = selectors.DefaultSelector()
    devs = {}

    def emit(code, value):
        ui.write(e.EV_KEY, code, value); ui.syn()
    core = Core(emit)
    sel.register(ui.fd, selectors.EVENT_READ, "ui")

    def rescan():
        for path in list_devices():
            if path in devs: continue
            try:
                d = InputDevice(path)
                if not is_keyboard(d): d.close(); continue
                caps = d.capabilities()
                d.pt = None
                if e.EV_REL in caps or e.EV_ABS in caps:   # forward what is not a key
                    d.pt = UInput.from_device(d, name="quick-accent passthrough")
                d.grab()
                devs[path] = d
                sel.register(d.fd, selectors.EVENT_READ, path)
                print(f"keyboard: {d.name} ({path})", flush=True)
            except OSError:
                pass

    rescan(); last = time.monotonic()
    while True:
        for key, _ in sel.select(timeout=2):
            if key.data == "ui":       # LEDs (Caps Lock) from the compositor -> physical keyboards
                try:
                    data = os.read(ui.fd, 24 * 16)
                except (BlockingIOError, OSError):
                    continue
                for off in range(0, len(data) - 23, 24):
                    _, _, typ, code, val = struct.unpack("llHHi", data[off:off + 24])
                    if typ == e.EV_LED:
                        for d in devs.values():
                            try: d.set_led(code, val)
                            except OSError: pass
                continue
            d = devs.get(key.data)
            try:
                for ev in d.read():
                    if ev.type == e.EV_KEY and ev.code < e.BTN_MISC:
                        core.handle(ev.code, ev.value, ev.timestamp())
                    elif d.pt is not None and ev.type != e.EV_LED:
                        d.pt.write(ev.type, ev.code, ev.value)
            except OSError:            # keyboard unplugged
                sel.unregister(d.fd); devs.pop(key.data, None)
                try:
                    if d.pt is not None: d.pt.close()
                    d.close()
                except OSError: pass
        if time.monotonic() - last > 3:
            rescan(); last = time.monotonic()


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: sys.exit(0)
