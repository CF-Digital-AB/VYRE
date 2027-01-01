"""Byter namn på en mapp som en användare gör: högerklick, Byt namn med musen, skriv, Enter.
python names_check.py VYRE.exe arbetsmapp en|vänster|smal|meny
meny: en öppen meny har tangentbordet, och ett klick på sidan stänger den. Sidan har ett fält som gärna vill ha tangentbordet."""
import random, shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'namn-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); good = bad = 0; random.seed(4)
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title><input autofocus><script>setInterval(()=>document.querySelector("input").focus(),300)</script>'); h = f'http://127.0.0.1:{port}/'
open(os.path.join(folder, 'flikar.txt'), 'w', encoding='utf-8', newline='\n').write('VYRE 2\naktiv\t0\nmapp\t1\t0\t0\tJobb\n' + ''.join(('i\t1\n' if n != 'tre' else '') + f'flik\t{h}{n}\t{n}\t0\t0\t0\n' for n in ('ett', 'tva', 'tre')))
open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write(f'version=2\nspråk=sv-SE\nflikar={"en" if part == "en" else "vänster"}\nsidbredd={52 if part == "smal" else 240}\n')
v = Vyre(exe, folder, port=9471 if part == 'meny' else 0); vis = lambda: bool(u.IsWindowVisible(w.HANDLE(v.edit())))
def name():
    n = ctypes.create_unicode_buffer(200); u.SendMessageW(w.HANDLE(v.edit()), 0x0d, 200, n); return n.value
def tabs_file():
    try: return open(os.path.join(folder, 'flikar.txt'), encoding='utf-8').read().split('\n')
    except OSError: return []    # den byts just nu
def saved(want): return until(lambda: any(l.split('\t')[-1] == want for l in tabs_file() if l.startswith('mapp')), 5)
def menu(row, wait):
    v.hit('mapp', 1, 'right', dx=20); p = until(v.popup, 2, .02); time.sleep(wait); lp = (6 + row * 36 + 18) << 16 | 100
    for m, k in ((0x200, 0), (0x201, 1), (0x202, 0)): u.PostMessageW(w.HANDLE(p), m, k, lp)
def steady(sec=1.0):
    """Rutan ska öppnas och stanna kvar."""
    until(vis, 1.5, .02); end = time.time() + sec
    while time.time() < end:
        if not vis(): return False
        time.sleep(.03)
    return vis()
if part == 'meny':
    class GUI(ctypes.Structure): _fields_ = [('size', ctypes.c_uint), ('flags', ctypes.c_uint)] + [(n, ctypes.c_void_p) for n in ('active', 'focus', 'capture', 'menu', 'move', 'caret')] + [('rc', w.RECT)]
    def focus(): g = GUI(ctypes.sizeof(GUI)); u.GetGUIThreadInfo(u.GetWindowThreadProcessId(w.HANDLE(v.hwnd), None), ctypes.byref(g)); return g.focus
    def child():
        out = []; kind = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def each(h, _):
            c = ctypes.create_unicode_buffer(80); u.GetClassNameW(w.HANDLE(h), c, 80)
            if c.value == 'Chrome_RenderWidgetHostHWND' and u.IsWindowVisible(w.HANDLE(h)): out.append(h)
            return True
        u.EnumChildWindows(w.HANDLE(v.hwnd), kind(each), 0); return out[0]
    q = page(9471, '/ett', 45); until(lambda: q.js('location.href!="about:blank"&&document.readyState=="complete"')); time.sleep(.8); own = lambda: focus() == v.hwnd; q.js('window.n=0;addEventListener("mousedown",()=>n++);window.k=0;addEventListener("keydown",()=>k++)')
    for name_, opened in (('huvudmenyn', lambda: v.do('menu')), ('flikens meny', lambda: v.hit('flik', 0, 'right', dx=40)), ('mappens meny', lambda: v.hit('mapp', 1, 'right', dx=20))):
        v.do('switch', 0); time.sleep(.4); opened(); until(v.popup, 2); time.sleep(.2); ok(f'{name_} får tangentbordet', own() and bool(v.popup())); time.sleep(1); ok(f'{name_} ligger kvar', own() and bool(v.popup()))
        v.key(0x1b); ok('Esc stänger och sidan får tillbaka det', not v.popup() and until(lambda: not own(), 2))
        opened(); until(v.popup, 2); time.sleep(3.2); n = q.js('n'); h = child()
        for m, k in ((0x200, 0), (0x201, 1), (0x202, 0)): u.PostMessageW(w.HANDLE(h), m, k, 300 << 16 | 400)
        ok('ett klick på sidan stänger den', until(lambda: not v.popup(), 2)); ok('och klicket når sidan', until(lambda: q.js('n') == n + 1, 2))
    v.do('menu'); time.sleep(.3); v.do('menu'); ok('knappen stänger menyn och sidan får tangentbordet', not v.popup() and until(lambda: not own(), 2))
    v.do('menu'); time.sleep(.3); v.hit('flik', 2, dx=40); ok('ett klick på en flik stänger menyn', not v.popup() and until(lambda: v.title().startswith('Tre'), 5) and until(lambda: not own(), 3))
    v.close(); print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
lost = 0
for i in range(12):
    v.do('switch', i % 3) if i % 2 else None; time.sleep(random.choice((0, .05, .3))); menu(2, random.choice((.02, .2)))
    if not steady(.8): lost += 1; print('   försvann i försök', i + 1)
    elif i == 0: v.shot(os.path.join(base, 'shots', f'namn-{part}.png'))
    v.key(0x1b, v.edit()); time.sleep(.05)
ok('namnrutan stannar kvar i 12 av 12 försök', not lost, f'{12 - lost} av 12'); menu(2, .2); steady(.4)
v.type('Skolan'); v.key(0x0d, v.edit()); ok('Enter sparar', saved('Skolan') and not vis())
menu(2, .2); steady(.4); v.type('Fel'); v.key(0x1b, v.edit()); time.sleep(2.5); ok('Esc behåller det gamla namnet', saved('Skolan'))
menu(2, .2); steady(.4); v.type('Hem'); v.hit('flik', 2, dx=20); ok('ett klick någon annanstans sparar', saved('Hem') and not vis())
if part != 'smal':
    v.hit('mapp', 1, dx=30); v.hit('mapp', 1, dx=30); ok('dubbelklick öppnar namnrutan', steady(.6)); a = v.places(); ok('rutan står på mappens plats', abs(a['skriv', 0][1] - a['mapp', 1][1]) < 6 and a['skriv', 0][0] >= a['mapp', 1][0], (a['skriv', 0], a['mapp', 1])); v.type('Resor'); v.key(0x0d, v.edit()); ok('namnet sparas', saved('Resor'))
v.close(); print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
