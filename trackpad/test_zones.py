"""python3 test_zones.py [recording.tsv ...]"""
import sys
from trackpad_zones import *
M = 16
def nuevo(): return Filtro(145 * M, 102 * M, M, M)
def pon(s, i, x, y): return [(3, 47, s), (3, 57, i), (3, 53, int(x * M)), (3, 54, int(y * M))]
def mov(s, x, y): return [(3, 47, s), (3, 53, int(x * M)), (3, 54, int(y * M))]
def quita(s): return [(3, 47, s), (3, 57, -1)]
def corre(pasos, teclas=()):
    f = nuevo(); P, R = [], []
    for t in teclas: f.teclea(t)
    for t, e in pasos:
        p, m = f.cuadro(e, t); P += p; R += m
    assert not f.vistos and not f.boton
    return P, R
toca = lambda P: (3, 57, 1) in P
DER = [(273, 1), (273, 0)]
P, R = corre([(0, pon(0, 1, 40, 50)), (.1, quita(0))]); assert toca(P) and not R            # normal tap
P, R = corre([(0, pon(0, 1, 110, 90)), (.1, quita(0))]); assert not toca(P) and R == DER    # right tap
P, R = corre([(0, pon(0, 1, 110, 90)), (.6, quita(0))]); assert not toca(P) and not R       # resting finger
P, R = corre([(0, pon(0, 1, 110, 90)), (.1, mov(0, 105, 80)), (.2, quita(0))]); assert toca(P) and not R
P, R = corre([(0, pon(0, 1, 60, 2)), (.1, quita(0))]); assert not toca(P) and not R         # edge brush
P, R = corre([(0, pon(0, 1, 60, 2)), (.1, mov(0, 60, 9)), (.2, quita(0))]); assert toca(P)
P, R = corre([(0, pon(0, 1, 110, 80)), (.1, [(1, 272, 1)]), (.2, [(1, 272, 0)]), (.3, quita(0))]); assert R == DER and (1, 272, 1) not in P
P, R = corre([(0, pon(0, 1, 40, 90)), (.1, [(1, 272, 1)]), (.2, [(1, 272, 0)]), (.3, quita(0))]); assert not R and (1, 272, 1) in P and (1, 272, 0) in P
P, R = corre([(0, pon(0, 1, 100, 90) + pon(1, 2, 110, 90)), (.1, quita(0) + quita(1))]); assert toca(P) and (1, 333, 1) in P and not R
ESC = (-.3, -.1)
P, R = corre([(0, pon(0, 1, 40, 50)), (.1, quita(0))], ESC); assert not toca(P) and not R    # palm while typing
P, R = corre([(0, pon(0, 1, 110, 90)), (.1, quita(0))], ESC); assert not toca(P) and not R   # no right click either
P, R = corre([(.6, pon(0, 1, 40, 50)), (.7, quita(0))], ESC); assert toca(P)                 # typing stopped
P, R = corre([(.2, pon(0, 1, 40, 50)), (.3, quita(0))], (-.1,)); assert toca(P)              # single key, then tap
P, R = corre([(0, pon(0, 1, 40, 50)), (.3, mov(0, 60, 50)), (.4, quita(0))], ESC); assert not toca(P)
P, R = corre([(0, pon(0, 1, 40, 50)), (.6, mov(0, 41, 50)), (.7, mov(0, 50, 50)), (.8, quita(0))], ESC); assert toca(P)
P, R = corre([(0, pon(0, 1, 40, 50) + pon(1, 2, 90, 50)), (.1, quita(0) + quita(1))], ESC); assert not toca(P)
P, R = corre([(0, pon(0, 1, 40, 50)), (.1, [(1, 272, 1)]), (.2, [(1, 272, 0)]), (.3, quita(0))], ESC); assert (1, 272, 1) not in P and not R
P, R = corre([(0, pon(0, 1, 40, 50)), (.7, [(1, 272, 1)]), (.8, [(1, 272, 0)]), (.9, quita(0))], ESC); assert (1, 272, 1) in P and (1, 272, 0) in P
print('18 tests passed')
for ruta in sys.argv[1:]:
    f = nuevo(); buf, last, n, der, izq, dedos, vis = [], None, 0, 0, 0, 0, 0
    def fl(t):
        global der, izq, vis
        p, m = f.cuadro(buf, t); der += m.count((273, 1)); izq += p.count((1, 272, 1)); vis += sum(e[1] == 57 and e[2] >= 0 for e in p)
    for l in open(ruta):
        t, nom, ty, c, v = l.rstrip('\n').split('\t')
        if 'Touchpad' not in nom: continue
        if last and t != last: fl(float(last)); buf = []
        last = t; buf.append((int(ty), int(c), int(v))); dedos += int(c) == 57 and int(v) >= 0 and int(ty) == 3
    fl(float(last)); print(ruta.split('/')[-1], 'fingers', dedos, 'visible', vis, 'left', izq, 'right', der)
