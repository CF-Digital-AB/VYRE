"""Slitprov: öppnar och stänger flikar och letar efter läckor i VYRE:s egen process.
python wear_check.py VYRE.exe arbetsmapp [varv]"""
import shutil, sys
from drive import *
exe, base = sys.argv[1:3]; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 150; folder = os.path.join(base, 'wear'); shutil.rmtree(folder, ignore_errors=True)
port, _ = server(lambda p: '<title>Slit</title>' + '<p>text</p>' * 200 if 'ico' not in p else None); v = Vyre(exe, folder, f'http://127.0.0.1:{port}/0'); until(lambda: v.title().startswith('Slit'))
def own():
    h = k.OpenProcess(0x1000, False, v.process.pid); m = MemoryInfo(); m.cb = ctypes.sizeof(m); k.K32GetProcessMemoryInfo(w.HANDLE(h), ctypes.byref(m), m.cb); n = w.DWORD(); k.GetProcessHandleCount(w.HANDLE(h), ctypes.byref(n)); r = (round(m.private / 1048576, 1), u.GetGuiResources(w.HANDLE(h), 0), u.GetGuiResources(w.HANDLE(h), 1), n.value); k.CloseHandle(w.HANDLE(h)); return r
u.GetGuiResources.argtypes = [w.HANDLE, w.DWORD]; marks = []; t = time.time()
for i in range(rounds):
    v.do('new'); v.go(f'http://127.0.0.1:{port}/{i+1}') if i % 10 == 0 else (u.PostMessageW(v.edit(), 0x102, ord('a'), 1), v.do('field')); v.do('menu'); v.do('menu'); v.do('copy'); until(lambda: v.title().startswith('Slit') or v.title() == 'VYRE', 3, .01); v.do('close'); v.do('close')
    if i + 1 in (rounds // 3, rounds * 2 // 3, rounds): time.sleep(1); marks.append(own()); print(f'{i+1:4} varv: {marks[-1][0]} MB privat, {marks[-1][1]} GDI, {marks[-1][2]} fönsterobjekt, {marks[-1][3]} handtag', flush=True)
a, b = marks[-2], marks[-1]; good = b[0] - a[0] < 3 and b[1] - a[1] < 8 and b[2] - a[2] < 8 and b[3] - a[3] < 60
print(f'{time.time()-t:.0f} s,', 'ok   inget växer' if good else 'FEL  något växer', '- avslut', v.close()); sys.exit(not good)
