"""How much processor time VYRE uses when nothing happens: ten pieces of three seconds, in the state that ui_check leaves."""
import sys, os, time
from drive import *
exe, base = sys.argv[1:3]; folder = os.path.join(base, 'idle'); os.makedirs(folder)
port, seen = server(lambda p: f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>' if p != '/favicon.ico' else None); here = f'http://127.0.0.1:{port}'
v = Vyre(exe, folder, port=9461)
for n in ('alfa', 'beta', 'gamma', 'delta'): v.do('new'); time.sleep(.3); v.go(f'{here}/{n}'); until(lambda: v.title().lower().startswith(n))
def measure(name):
    out = []
    for i in range(10): c = usage(v.process.pid)[3]; time.sleep(3); out.append(round((usage(v.process.pid)[3] - c) / 3 * 100, 2))
    print(name, 'percent of a core:', out, 'mean', round(sum(out) / 10, 2), flush=True)
measure('page'); v.do('new'); time.sleep(.5); measure('start page, field open'); print('closed', v.close())
