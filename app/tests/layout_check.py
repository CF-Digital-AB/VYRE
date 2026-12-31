"""Flikrader, flikar till vänster och mappar. python layout_check.py VYRE.exe arbetsmapp rader|mappar"""
import shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, 'lay-' + part); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True); good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
def session(names, inside={}, folders=(), active=0):
    out = f'VYRE 2\naktiv\t{active}\n' + ''.join(f'mapp\t{i}\t{c}\t{s}\t{n}\n' for i, c, s, n in folders)
    for n in names: out += (f'i\t{inside[n]}\n' if n in inside else '') + f'flik\t{here}/{n}\t{n.capitalize()}\t0\t0\t0\n'
    open(os.path.join(folder, 'flikar.txt'), 'w', encoding='utf-8', newline='\n').write(out)
def state():
    """[(flik, mapp)], [(id, namn, ihopfälld)] så som det sparas."""
    for n in range(40):  # filen byts ut när flikarna sparas, så den kan saknas ett ögonblick
        try: lines = open(os.path.join(folder, 'flikar.txt'), encoding='utf-8').read().split('\n'); break
        except OSError: time.sleep(.02)
    tabs, folders, f = [], [], 0
    for l in lines:
        p = l.split('\t')
        if p[0] == 'i': f = int(p[1])
        elif p[0] == 'flik': tabs.append((p[1].rsplit('/', 1)[1], f)); f = 0
        elif p[0] == 'mapp': folders.append((int(p[1]), p[4], p[3] == '1'))
    return tabs, folders
def saved(test, wait=6): return bool(until(lambda: test(*state()), wait))
def drag(v, a, b, end=None):
    """Drar från en punkt till en annan i små steg."""
    v.post(0x200, 0, a[1] << 16 | a[0]); v.post(0x201, 1, a[1] << 16 | a[0])
    for i in range(1, 25): v.post(0x200, 1, (a[1] + (b[1] - a[1]) * i // 24) << 16 | (a[0] + (b[0] - a[0]) * i // 24)); time.sleep(.008)
    v.post(0x202, 0, b[1] << 16 | b[0]); time.sleep(.2)
def naming(v):
    """Namnrutan stängs när fönstret tappar fokus, till exempel till ett annat testfönster. Då öppnas den igen."""
    for i in range(5):
        if u.IsWindowVisible(w.HANDLE(v.edit())): return
        v.do('name', state()[1][0][0]); time.sleep(.3)
mid = lambda r: (r[0] + min(r[2] // 2, 60), r[1] + r[3] // 2)
def finish(): print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
def titled(v, n): return until(lambda: v.title().lower().startswith(n), 6)
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{port}'
if part == 'rader':
    names = [f'sida{i:02}' for i in range(24)]; session(names); v = Vyre(exe, folder, port=9451); titled(v, 'sida00'); p = page(9451, '/sida00')
    flat = lambda s: [k for k in s if k[0] == 'flik']; tall = lambda: p.js('innerHeight'); wide = lambda: p.js('innerWidth')
    s = v.places(); one = tall(), wide(); ok('en rad: alla på samma höjd', len({s[k][1] for k in flat(s)}) == 1, f'{len(flat(s))} av 24 syns, {s["flik", 0][2]} px breda'); v.shot(shots + r'\rad-en.png')
    v.do('tabs'); v.do('menu'); time.sleep(.4); s = v.places(); ok('två rader: alla 24 syns', len(flat(s)) == 24 and s['sida', 2], f'{s["flik", 0][2]} px breda'); ok('sidan flyttas ner en rad', until(lambda: tall() == one[0] - 36, 3), f'{one[0]} -> {tall()}'); v.shot(shots + r'\rad-tva.png')
    v.hit('flik', 20, dx=40); ok('klick i andra raden', titled(v, 'sida20')); last = s['flik', 23]; ok('plusset står efter sista fliken', s['ny', 0][1] > 40 and s['ny', 0][0] >= last[0] + last[2])
    HT = lambda x, y: (lambda pt: u.SendMessageW(w.HANDLE(v.hwnd), 0x84, 0, (pt.y << 16) | (pt.x & 0xffff)))((lambda pt: (u.ClientToScreen(w.HANDLE(v.hwnd), ctypes.byref(pt)), pt)[1])(w.POINT(x, y)))
    for i in (0, 1): d = s['dra', i]; ok(f'fönstret kan dras i rad {i+1}', d[2] > 15 and HT(d[0] + d[2] // 2, d[1] + d[3] // 2) == 2, str(d))
    ok('en flik är inte dragyta', HT(*mid(s['flik', 3])) == 1); r = w.RECT(); u.GetClientRect(w.HANDLE(v.hwnd), ctypes.byref(r)); ok('fönsterknapparna svarar', [HT(r.right - x, 18) for x in (20, 66, 112)] == [20, 9, 8])
    for i in range(18): v.do('close')
    time.sleep(.3); s = v.places(); ok('få flikar: tillbaka till en rad', ('sida', 1) in s and len({s[k][1] for k in flat(s)}) == 1)
    v.do('tabs'); v.do('menu'); time.sleep(.5); s = v.places(); q = page(9451, '/' + v.title().split()[0].lower()); ok('till vänster: flikarna under varandra', len({s[k][0] for k in flat(s)}) == 1 and len({s[k][1] for k in flat(s)}) == len(flat(s))); ok('sidan ligger till höger om dem', s['sida', 1][0] == 240 and until(lambda: q.js('innerWidth') == r.right - 240, 3), str(q.js('innerWidth'))); v.shot(shots + r'\vanster.png')
    for i in (0, 1): d = s['dra', i]; ok(f'vänsterläget har dragyta {i+1}', d[2] > 15 and HT(d[0] + d[2] // 2, d[1] + d[3] // 2) == 2, str(d))
    ok('fönsterknapparna svarar även där', [HT(r.right - x, 18) for x in (20, 66, 112)] == [20, 9, 8]); v.hit('flik', 2, dx=60); ok('klick på en rad byter flik', titled(v, state()[0][2][0]))
    drag(v, (238, 400), (330, 400)); s = v.places(); ok('kanten går att dra', 325 <= s['sida', 1][0] <= 335, str(s['sida', 1][0])); drag(v, (s['sida', 1][0] - 2, 400), (60, 400)); s = v.places(); ok('smal: bara ikoner', s['sida', 1][0] == 52, str(s['sida', 1][0])); v.shot(shots + r'\vanster-smal.png'); drag(v, (50, 400), (240, 400))
    v.do('new'); time.sleep(.5); v.key(0x1b, v.edit()); time.sleep(.3); v.shot(shots + r'\vanster-start.png'); v.do('full'); time.sleep(.5); s = v.places(); ok('helskärm utan sidopanel', s['sida', 1][0] == 0); v.do('full'); time.sleep(.4)
    ok('stängs rent', v.close() == 0); v = Vyre(exe, folder); s = v.places(); ok('läget finns kvar efter omstart', s['sida', 1][0] in range(236, 245), str(s['sida', 1][0])); v.close(); finish()
session(['alfa', 'beta', 'gamma', 'delta', 'epsilon']); v = Vyre(exe, folder); titled(v, 'alfa')
v.hit('flik', 1, 'right', dx=40); ok('högerklick visar flikmenyn', bool(v.popup())); v.shot(shots + r'\mapp-flikmeny.png', v.popup()); v.key(0x1b); ids = v.do
v.hit('flik', 1, dx=40); titled(v, 'beta'); v.do('group'); time.sleep(.3); naming(v); ok('namnet skrivs i adressfältet', bool(u.IsWindowVisible(w.HANDLE(v.edit())))); v.type('Jobb'); v.shot(shots + r'\mapp-namn.png'); v.key(13, v.edit()); ok('ny mapp med namn', saved(lambda t, f: f == [(1, 'Jobb', False)] and t[1] == ('beta', 1)), str(state()))
v.hit('flik', 3, dx=40); titled(v, 'delta'); v.do('into', more=1); ok('flytta till mappen lägger fliken intill', saved(lambda t, f: [x[0] for x in t] == ['alfa', 'beta', 'delta', 'gamma', 'epsilon'] and t[2][1] == 1), str(state()[0]))
s = v.places(); drag(v, mid(s['flik', 4]), mid(s['mapp', 1])); ok('dra en flik till mappens namn', saved(lambda t, f: dict(t)['epsilon'] == 1 and [x[1] for x in t] == [0, 1, 1, 1, 0]), str(state()[0])); v.shot(shots + r'\mapp-rad.png')
s = v.places(); i = [x[0] for x in state()[0]].index('epsilon'); drag(v, mid(s['flik', i]), mid(s['flik', 4])); ok('dra ut en flik', saved(lambda t, f: dict(t)['epsilon'] == 0), str(state()[0]))
v.hit('flik', 0, dx=40); titled(v, 'alfa'); v.hit('mapp', 1, dx=30); ok('klick fäller ihop', saved(lambda t, f: f[0][2])); s = v.places(); n = len([k for k in s if k[0] == 'flik']); ok('fällda flikar syns inte', n == 3, str(n)); v.shot(shots + r'\mapp-falld.png')
v.do('next'); ok('Ctrl+Tabb hoppar över fällda flikar', not v.title().lower().startswith(('beta', 'delta')), v.title()); v.do('switch', 1); ok('en fälld flik går att visa', titled(v, 'beta') and len([k for k in v.places() if k[0] == 'flik']) == 4); v.do('switch', 0)
s = v.places(); drag(v, mid(s['mapp', 1]), mid(s['flik', 4])); ok('dra hela mappen', saved(lambda t, f: [x[1] for x in t][-2:] == [1, 1]), str(state()[0])); v.hit('mapp', 1, 'right', dx=30); ok('mappens meny', bool(v.popup())); v.shot(shots + r'\mapp-meny.png', v.popup()); v.key(0x1b)
v.do('fold', 1); v.do('color', 1); v.key(0x1b); v.do('fill', 1); time.sleep(.2); v.key(0x1b, v.edit()); ok('ny flik i mappen', saved(lambda t, f: len(t) == 5) and len([k for k in v.places() if k[0] == 'flik']) == 6)
v.do('tabs'); v.do('tabs'); v.do('menu'); time.sleep(.4); v.shot(shots + r'\mapp-vanster.png'); s = v.places(); ok('mappen visas till vänster', s['mapp', 1][0] < 20); a = [x for x in state()[0]]
s = v.places(); drag(v, mid(s['flik', 0]), mid(s['mapp', 1])); ok('dra till mappen i vänsterläget', saved(lambda t, f: dict(t)['alfa'] == 1), str(state()[0])); v.do('theme'); v.do('theme'); v.do('menu'); time.sleep(.4); v.shot(shots + r'\mapp-morkt.png'); before = state()
ok('stängs rent', v.close() == 0); before = state(); v = Vyre(exe, folder); time.sleep(.5); v.do('mute'); v.close(); ok('mapparna finns kvar efter omstart', state() == before, str(state()[1]))
v = Vyre(exe, folder); v.do('dissolve', 1); ok('lös upp mappen', saved(lambda t, f: not f and not any(x[1] for x in t)), str(state())); v.do('group'); time.sleep(.2); v.key(0x1b, v.edit()); n = len(state()[0]); saved(lambda t, f: len(f) == 1); m = sum(1 for x in state()[0] if x[1]); v.do('shut', state()[1][0][0]); ok('stäng alla i mappen', saved(lambda t, f: not f and len(t) == n - m), str(state())); ok('stängs rent till slut', v.close() == 0); finish()
