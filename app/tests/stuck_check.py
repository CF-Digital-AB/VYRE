"""VYRE ska gå att stänga och starta även när webbmotorn har låst sig. python stuck_check.py VYRE.exe arbetsmapp
Provet fryser sin egen webbmotor, stänger fönstret och ser att programmet avslutas med flikarna sparade."""
import shutil, sys
from drive import *
exe, base = sys.argv[1:3]; folder = os.path.join(base, 'last-%d' % (time.time() % 1e6)); os.makedirs(folder); good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
port, _ = server(lambda p: None if 'ico' in p else f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{port}/'
v = Vyre(exe, folder); v.go(here + 'ett'); until(lambda: v.title().startswith('Ett')); v.do('new'); v.go(here + 'tva'); until(lambda: v.title().startswith('Tva')); time.sleep(1)
engine = [p for p, x in tree(v.process.pid) if p != v.process.pid and x.lower() == "msedgewebview2.exe"]; nt = ctypes.windll.ntdll; held = []
for p in engine:
    h = ctypes.windll.kernel32.OpenProcess(0x1f0fff, False, p)
    if h: nt.NtSuspendProcess(w.HANDLE(h)); held.append(h)
ok('webbmotorn är fryst', len(held) > 1, str(len(held))); t = time.time(); v.post(0x10)
try: v.process.wait(20); gone = True
except subprocess.TimeoutExpired: gone = False
ok('VYRE avslutas ändå', gone, f'{time.time() - t:.1f} s'); kept = saved_tabs(folder); ok('flikarna är sparade', [x[1].split('/')[-1] for x in kept] == ['ett', 'tva'], str(kept)[:120])
for h in held: ctypes.windll.kernel32.TerminateProcess(w.HANDLE(h), 0)
if not gone: v.process.kill()
time.sleep(1); v = Vyre(exe, folder); ok('startar igen med samma sida', until(lambda: v.title().startswith('Tva'), 15), v.title()); code = v.close(); ok('stängs rent', code == 0, str(code)); print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
