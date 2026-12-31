"""Processorn i vila med fem sidor laddade. python rest_check.py VYRE.exe arbetsmapp namn"""
import sys
from drive import *
exe, base, tag = sys.argv[1:4]; exe = os.path.abspath(exe); f = os.path.join(base, f'vila-{tag}-%d' % (time.time() % 1e6)); os.makedirs(f)
v = Vyre(exe, f); names = ['Blood', 'Stockholm', 'Sverige', 'Asteroid', 'Berlin']
for i, n in enumerate(names):
    if i: v.do('new')
    v.go('https://sv.wikipedia.org/wiki/' + n); until(lambda: v.title().startswith(n), 15)
def cpu():
    out = {}
    for p, x in tree(v.process.pid):
        h = k.OpenProcess(0x1000, False, p)
        if not h: continue
        t = [w.FILETIME() for _ in range(4)]; k.GetProcessTimes(w.HANDLE(h), *[ctypes.byref(q) for q in t]); k.CloseHandle(w.HANDLE(h))
        out[p] = (x, sum((q.dwHighDateTime << 32 | q.dwLowDateTime) / 1e7 for q in t[2:]))
    return out
time.sleep(8)
for part in range(3):
    a = cpu(); time.sleep(8); b = cpu(); d = {p: b[p][1] - a[p][1] for p in b if p in a}
    print(tag, f'{sum(d.values()) / 8 * 100:.2f} % av en kärna', 'VYRE.exe', f'{d.get(v.process.pid, 0) / 8 * 100:.2f} %', 'störst', f'{max(d.values()) / 8 * 100:.2f} %', flush=True)
v.close()
