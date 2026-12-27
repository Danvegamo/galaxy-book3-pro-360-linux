#!/usr/bin/env python3
"""Trackpad zones for the Galaxy Book3 Pro 360.

Grabs the real trackpad and exposes a filtered virtual one:
- Right zone (right half of the bottom strip): click or tap = right click.
- Top and side edges: a still tap is ignored; if the finger moves, it works as usual.
- While typing: a new touch is ignored. When you stop, a finger that moves takes over again.
  Only the time of each key press is used; what you type is never stored.
- Everything else passes through. If this program exits, the real trackpad comes back.
"""
import argparse, json, os, select, sys, time

TOUCHPAD = 'IMG4100:00 4D49:4150 Touchpad'  # see: sudo libinput list-devices
EV_KEY, EV_ABS, EV_MSC = 1, 3, 4
SLOT, MT_X, MT_Y, MT_ID = 47, 53, 54, 57
BTN_LEFT, BTN_RIGHT, BTN_TOUCH = 272, 273, 330
TOOLS = {1: 325, 2: 333, 3: 334, 4: 335, 5: 328}
AJUSTES = dict(right_from=0.50, right_height_mm=28, edge_top_mm=7, edge_side_mm=6,
               move_right_mm=1.0, move_edge_mm=3.0, tap_max_ms=250,
               key_ms=250, typing_ms=600, move_typing_mm=5.0)
MODIFICADORES = {29, 42, 54, 56, 97, 100, 125, 126}

MOVER = dict(derecha='move_right_mm', borde='move_edge_mm', escribir='move_typing_mm')


class Filtro:
    """Takes frames [(type, code, value)] and returns (pad events, mouse events)."""

    def __init__(self, xmax, ymax, rx, ry, aj=None):
        self.a = {**AJUSTES, **(aj or {})}
        self.xmax, self.ymax, self.rx, self.ry = xmax, ymax, rx, ry
        self.dedos, self.slot, self.vistos = {}, 0, {}
        self.boton = None
        self.tecla, self.pausa = float('-inf'), 0

    def teclea(self, t):
        # A single key blocks briefly; one key after another means typing.
        self.pausa = self.a['typing_ms' if t - self.tecla < 0.6 else 'key_ms'] / 1000
        self.tecla = t

    def escribiendo(self, t):
        return t - self.tecla < self.pausa

    def zona(self, x, y):
        a = self.a
        if x >= self.xmax * a['right_from'] and y >= self.ymax - a['right_height_mm'] * self.ry:
            return 'derecha'
        lado = a['edge_side_mm'] * self.rx
        if y <= a['edge_top_mm'] * self.ry or x <= lado or x >= self.xmax - lado:
            return 'borde'
        return None

    def cuadro(self, evs, t):
        pad, mouse, boton, nuevos = [], [], None, set()
        for ty, c, v in evs:
            if ty == EV_ABS and c == SLOT:
                self.slot = v
            elif ty == EV_ABS and c == MT_ID:
                if v >= 0:
                    self.dedos[self.slot] = dict(id=v, x=0, y=0, t=t, solo=not self.dedos)
                    nuevos.add(self.slot)
                elif self.slot in self.dedos:
                    d = self.dedos.pop(self.slot)
                    if (d.get('ret') == 'derecha' and d['solo'] and not d.get('clic')
                            and (t - d['t']) * 1000 <= self.a['tap_max_ms']):
                        mouse += [(BTN_RIGHT, 1), (BTN_RIGHT, 0)]
            elif ty == EV_ABS and c in (MT_X, MT_Y) and self.slot in self.dedos:
                self.dedos[self.slot]['x' if c == MT_X else 'y'] = v
            elif ty == EV_KEY and c == BTN_LEFT:
                boton = v
        for s in nuevos & set(self.dedos):
            d = self.dedos[s]
            d['x0'], d['y0'] = d['x'], d['y']
            d['ret'] = 'escribir' if self.escribiendo(t) else self.zona(d['x'], d['y'])
        if len(self.dedos) > 1:
            # Two or more fingers: leave it to the system (scroll, two-finger click, gestures).
            for d in self.dedos.values():
                d['solo'] = False
                if d.get('ret') != 'escribir':
                    d['ret'] = None
        for d in self.dedos.values():
            if d.get('ret') == 'escribir' and self.escribiendo(t):
                d['x0'], d['y0'] = d['x'], d['y']
            elif d.get('ret'):
                m = max(abs(d['x'] - d['x0']) / self.rx, abs(d['y'] - d['y0']) / self.ry)
                if m >= self.a[MOVER[d['ret']]]:
                    d['ret'] = None
        if (boton == 1 and self.dedos and self.escribiendo(t)
                and all(d.get('ret') == 'escribir' for d in self.dedos.values())):
            boton = None  # the palm pressed the trackpad while typing
        if boton == 1 and not self.boton:
            bajo = max(self.dedos.values(), key=lambda d: d['y'], default=None)
            if bajo and self.zona(bajo['x'], bajo['y']) == 'derecha':
                self.boton, bajo['clic'] = 'der', True
                mouse.append((BTN_RIGHT, 1))
            else:
                self.boton = 'izq'
                for d in self.dedos.values():
                    d['ret'] = None
        # The virtual pad only sees fingers that are not held back.
        ver = {s: d for s, d in self.dedos.items() if not d.get('ret')}
        for s, i in list(self.vistos.items()):
            if s not in ver or ver[s]['id'] != i:
                pad += [(EV_ABS, SLOT, s), (EV_ABS, MT_ID, -1)]
                del self.vistos[s]
        for s, d in ver.items():
            pad.append((EV_ABS, SLOT, s))
            if s not in self.vistos:
                pad.append((EV_ABS, MT_ID, d['id']))
                self.vistos[s] = d['id']
            pad += [(EV_ABS, MT_X, d['x']), (EV_ABS, MT_Y, d['y'])]
        n = len(ver)
        for k, c in TOOLS.items():
            pad.append((EV_KEY, c, int(min(n, 5) == k)))
        pad.append((EV_KEY, BTN_TOUCH, int(n > 0)))
        if ver:
            d = ver[min(ver)]
            pad += [(EV_ABS, 0, d['x']), (EV_ABS, 1, d['y'])]
        if boton == 1 and self.boton == 'izq':
            pad.append((EV_KEY, BTN_LEFT, 1))
        elif boton == 0 and self.boton:
            if self.boton == 'der':
                mouse.append((BTN_RIGHT, 0))
            else:
                pad.append((EV_KEY, BTN_LEFT, 0))
            self.boton = None
        return pad, mouse


def teclados(abiertos, InputDevice, list_devices):
    """Opens new keyboards without grabbing them (including virtual ones)."""
    rutas = {d.path for d in abiertos.values()}
    for ruta in list_devices():
        if ruta in rutas:
            continue
        try:
            d = InputDevice(ruta)
        except OSError:
            continue
        if {30, 57} <= set(d.capabilities().get(EV_KEY, [])):
            abiertos[d.fd] = d
            print(f'Keyboard: {d.name}', flush=True)
        else:
            d.close()


def main():
    from evdev import InputDevice, UInput, ecodes, list_devices
    p = argparse.ArgumentParser()
    p.add_argument('--seconds', type=float, help='exit after N seconds (for testing)')
    p.add_argument('--config', default='/etc/trackpad-zones.json')
    o = p.parse_args()
    aj = json.load(open(o.config)) if os.path.exists(o.config) else {}
    if set(aj) - set(AJUSTES):
        sys.exit(f'Unknown settings: {set(aj) - set(AJUSTES)}')
    real = next((d for d in map(InputDevice, list_devices())
                 if d.name == TOUCHPAD and d.phys.startswith('i2c-')), None)
    if not real:
        sys.exit('Trackpad not found')
    X, Y = real.absinfo(MT_X), real.absinfo(MT_Y)
    f = Filtro(X.max, Y.max, X.resolution or 1, Y.resolution or 1, aj)
    caps = real.capabilities()
    caps.pop(0, None)
    pad = UInput(caps, name=real.name, vendor=real.info.vendor, product=real.info.product,
                 version=real.info.version, bustype=real.info.bustype, phys='trackpad-zones',
                 input_props=real.input_props())
    raton = UInput({EV_KEY: [BTN_LEFT, BTN_RIGHT], ecodes.EV_REL: [0, 1]}, name='Trackpad zones (right click)')
    # Grab only when the trackpad is idle, so no finger or click is left half done.
    while real.active_keys():
        time.sleep(0.05)
    real.grab()
    print(f'Active: {X.max}x{Y.max}, {X.resolution}/{Y.resolution} per mm, virtual {pad.device.path}, '
          f'virtual resolution {pad.device.absinfo(MT_X).resolution}', flush=True)
    fin, buf = time.time() + o.seconds if o.seconds else None, []
    tecl, mods, busca = {}, set(), 0
    while not fin or time.time() < fin:
        if time.time() >= busca:
            teclados(tecl, InputDevice, list_devices)
            busca = time.time() + 10
        listos = select.select([real, *tecl.values()], [], [], 1)[0]
        for d in listos:
            if d is real:
                continue
            try:
                for e in d.read():
                    if e.type != EV_KEY or e.code >= 0x100:
                        continue
                    if e.code in MODIFICADORES:
                        (mods.add if e.value else mods.discard)(e.code)
                    elif e.value == 1 and not mods - {42, 54}:
                        f.teclea(e.timestamp())
            except OSError:
                del tecl[d.fd]
                mods.clear()
        if real not in listos:
            continue
        for e in real.read():
            if e.type == 0 and e.code == 0:
                ps, ms = f.cuadro(buf, e.timestamp())
                buf = []
                for ev in ps:
                    pad.write(*ev)
                pad.syn()
                for c, v in ms:
                    raton.write(EV_KEY, c, v)
                    raton.syn()
            elif e.type == 0 and e.code == 3:
                sys.exit('Events were dropped: clean restart')
            elif e.type != EV_MSC:
                buf.append((e.type, e.code, e.value))


if __name__ == '__main__':
    main()
