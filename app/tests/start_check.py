"""Kallstart till färdig sida, mätt på fönstrets titel i båda programmen.
python start_check.py VYRE.exe annan.exe arbetsmapp"""
import shutil, statistics, sys
from drive import *
ours, other, base = sys.argv[1:4]
def titles(pid):
    found = []; CB = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(h, _):
        p = w.DWORD(); u.GetWindowThreadProcessId(w.HANDLE(h), ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(w.HANDLE(h)): b = ctypes.create_unicode_buffer(200); u.GetWindowTextW(w.HANDLE(h), b, 200); found.append((h, b.value))
        return True
    u.EnumWindows(CB(each), 0); return found
port, _ = server({'/': '<title>Klar</title><h1>Klar</h1>'}); url = f'http://127.0.0.1:{port}/'
for name, exe in (('VYRE', ours), ('jämförelse', other)):
    folder = os.path.join(base, 'start-' + ('a' if name == 'VYRE' else 'b')); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); shown, done = [], []
    for i in range(6):
        a = [exe, '--profil', folder, url] if name == 'VYRE' else [exe, f'--user-data-dir={folder}', '--no-first-run', '--no-default-browser-check', url]
        t = time.perf_counter(); p = subprocess.Popen(a); s = 0
        while time.perf_counter() - t < 15:
            x = titles(p.pid)
            if x and not s: s = time.perf_counter() - t
            if any(y.startswith('Klar') for _, y in x): break
            time.sleep(.003)
        d = time.perf_counter() - t; time.sleep(1.2)
        for h, _ in titles(p.pid): u.PostMessageW(h, 0x10, 0, 0)
        p.wait(15); time.sleep(1.2)
        if i: shown.append(s); done.append(d)
    print(f'{name:11} fönster {statistics.median(shown)*1000:5.0f} ms   sidan klar {statistics.median(done)*1000:5.0f} ms   ({", ".join(f"{x*1000:.0f}" for x in done)})', flush=True)
