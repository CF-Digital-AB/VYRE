"""Hur fort VYRE öppnas igen efter stängning. python reopen_check.py VYRE.exe arbetsmapp namn sekunder_före paus port  (paus -1 väntar tills webbmotorn är borta)"""
import sys
from drive import *
exe, base, tag, before, pause, pt = os.path.abspath(sys.argv[1]), *sys.argv[2:7]; before, pause, pt = float(before), float(pause), int(pt); f = os.path.join(base, f'kvar-{tag}-%d' % (time.time() % 1e6)); os.makedirs(f)
def alive(pids): return [x for p, x in pids if (h := k.OpenProcess(0x100000, False, p)) and (k.WaitForSingleObject(w.HANDLE(h), 0) == 258, k.CloseHandle(w.HANDLE(h)))[0]]
for n in range(5):
    v = Vyre(exe, f, 'https://example.com/', port=pt); ok = until(lambda: v.title().startswith('Example'), 14); ms = round((time.perf_counter() - v.began) * 1000); time.sleep(before)
    pids = tree(v.process.pid); t = time.perf_counter(); v.close(); shut = time.perf_counter() - t; left = len(alive(pids)); life = None
    if pause < 0:
        until(lambda: not alive(pids), 12, .02); life = round((time.perf_counter() - t) * 1000)
    else: time.sleep(pause)
    print(f'{tag} före {before} paus {pause}: start {ms} ms, avslut {shut*1000:.0f} ms, processer kvar {left}, borta efter {life}', flush=True)
