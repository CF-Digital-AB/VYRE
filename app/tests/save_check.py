"""Flikarna sparas även när ett annat program håller i filen. python save_check.py VYRE.exe arbetsmapp"""
import shutil, sys
from drive import *
exe, base = sys.argv[1:3]; folder = os.path.join(base, 'spara'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title>'); here = f'http://127.0.0.1:{port}'; path = os.path.join(folder, 'flikar.txt')
write = lambda f, names: open(f, 'w', encoding='utf-8', newline='\n').write('VYRE 2\naktiv\t0\n' + ''.join(f'flik\t{here}/{n}\t{n}\t0\t0\t0\n' for n in names))
names = lambda: [x[1].rsplit('/', 1)[1] for x in saved_tabs(folder)]
write(path, ['ett', 'tva', 'tre']); v = Vyre(exe, folder); until(lambda: v.title().startswith('Ett'), 8); time.sleep(2.5); before = names()
held = open(path, encoding='utf-8'); v.do('close'); time.sleep(3.5); ok('filen är låst av ett annat program', names() == before, str(names())); held.close()
ok('flikarna sparas när filen släpps, utan ny ändring', until(lambda: names() == ['tva', 'tre'], 6), str(names())); began = time.time(); code = v.close(); ok('stängs rent', code == 0, '' if code == 0 else f'{code:#x} efter {time.time() - began:.1f} s')
os.remove(path); write(path + '.gammal', ['gammal']); write(path + '.ny', ['ny1', 'ny2'])
v = Vyre(exe, folder); ok('den nyaste kopian används om filen saknas', until(lambda: v.title().startswith('Ny1'), 8), v.title()); v.close(); ok('och blir den riktiga filen igen', names() == ['ny1', 'ny2'], str(names()))
write(path, []); write(path + '.gammal', ['gammal']); os.path.exists(path + '.ny') and os.remove(path + '.ny')
v = Vyre(exe, folder); ok('den förra kopian används om filen är skadad', until(lambda: v.title().startswith('Gammal'), 8), v.title()); v.close()
import threading
look = lambda name: open(os.path.join(folder, name), encoding='utf-8').read() if os.path.exists(os.path.join(folder, name)) else ''
open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write('version=2\nspråk=sv-SE\ntema=ljust\n'); write(path, ['ett']); v = Vyre(exe, folder); until(lambda: v.title().startswith('Ett'), 8); time.sleep(.5)
def hold(seconds): f = open(os.path.join(folder, 'installningar.txt'), encoding='utf-8'); threading.Timer(seconds, f.close).start()
hold(7); v.do('theme', timeout=20000); time.sleep(7); ok('ett val sparas även när filen är upptagen länge', until(lambda: 'tema=mörkt' in look('installningar.txt'), 6), look('installningar.txt')[:60])
hold(3); v.do('theme', timeout=20000); v.do('past', timeout=20000); time.sleep(3); ok('och även om historiken öppnas under tiden', until(lambda: 'tema=auto' in look('installningar.txt'), 6), look('installningar.txt')[:60])
v.do('before'); v.do('close') if v.title().startswith('Historik') else None; q = Vyre(exe, folder, here + '/privat', private=True); until(lambda: q.title().startswith('Privat'), 10); time.sleep(.5); v.go(here + '/vanlig'); until(lambda: v.title().startswith('Vanlig'), 8)
v.do('mark'); v.do('theme'); until(lambda: 'vanlig' in look('favoriter.txt') and 'tema=ljust' in look('installningar.txt'), 5); q.do('mark'); q.do('memory'); until(lambda: 'privat' in look('favoriter.txt'), 5); time.sleep(.5)
ok('två fönster har kvar varandras favoriter', all(x in look('favoriter.txt') for x in ('vanlig', 'privat')), look('favoriter.txt')); ok('och varandras inställningar', 'tema=ljust' in look('installningar.txt') and 'minne=normal' not in look('installningar.txt'), look('installningar.txt'))
v.do('theme'); time.sleep(1); ok('åt andra hållet också', 'tema=mörkt' in look('installningar.txt') and 'minne=normal' not in look('installningar.txt'), look('installningar.txt')); q.close(); v.close()
print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
