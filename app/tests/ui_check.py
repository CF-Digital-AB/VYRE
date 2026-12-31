"""Gränssnittet med riktiga musmeddelanden. python ui_check.py VYRE.exe arbetsmapp"""
import shutil, sys
from drive import *
exe, base = sys.argv[1:3]; folder = os.path.join(base, 'ui'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True); cdp = 9441; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
port, seen = server(lambda p: f'<title>{p[1:].split("?")[0].capitalize()}</title><h1>{p}</h1><p>navigator' if p != '/favicon.ico' else None); here = f'http://127.0.0.1:{port}'
urls = lambda: [x[1].rsplit('/', 1)[1] for x in saved_tabs(folder)]
v = Vyre(exe, folder, port=cdp); r = w.RECT(); u.GetClientRect(w.HANDLE(v.hwnd), ctypes.byref(r)); W, H = r.right, r.bottom
v.click(W // 2, 262 + 86); ok('klick i sökrutan visar textfältet', u.IsWindowVisible(w.HANDLE(v.edit())))
v.type('youtu'); ok('förslag visas', bool(until(v.popup, 3))); v.shot(shots + r'\forslag.png'); v.shot(shots + r'\forslag-lista.png', v.popup())
v.key(0x28); v.key(0x1b, v.edit()); v.key(0x1b, v.edit()); ok('Esc stänger förslagen', until(lambda: not v.popup(), 2))
v.go(here + '/alfa'); p = page(cdp, '/alfa'); ok('sidan öppnas från adressfältet', until(lambda: v.title().startswith('Alfa')))
print('     språk:', p.js('navigator.languages.join()'), p.js('navigator.userAgent')); p.close()
for n in ('beta', 'gamma', 'delta'): v.do('new'); v.type(f'{here}/{n}'); v.key(13, v.edit()); until(lambda: v.title().lower().startswith(n))
time.sleep(4.5); ok('fyra flikar sparade', urls() == ['alfa', 'beta', 'gamma', 'delta'], str(urls()))
v.click(44 + 100, 20); ok('klick på en flik byter till den', until(lambda: v.title().startswith('Alfa')))
v.post(0x201, 1, 20 << 16 | 144)
for x in range(160, 700, 30): v.post(0x200, 1, 20 << 16 | x); time.sleep(.01)
v.post(0x202, 0, 20 << 16 | 690); time.sleep(4.5); ok('dra en flik åt höger', urls() == ['beta', 'gamma', 'alfa', 'delta'], str(urls()))
v.click(44 + 100, 20, 'middle'); time.sleep(.3); v.do('switch', 0); ok('mittenklick stänger en flik', until(lambda: v.title().startswith('Gamma')))
v.click(44 + 232 + 100, 20, 'right'); ok('högerklick visar flikmenyn', bool(v.popup())); v.shot(shots + r'\flikmeny.png', v.popup()); v.click(900, 20)
v.click(W - 25, 63); ok('menyknappen', bool(v.popup())); time.sleep(.2); v.click(W - 25, 63); ok('menyknappen stänger', not v.popup())
star = (lambda f: f[0] + f[2] - 21)(v.places()['falt', 0]); marks = lambda: os.path.exists(folder + r'\favoriter.txt') and '/gamma' in open(folder + r'\favoriter.txt', encoding='utf-8').read()
v.click(star, 63); ok('stjärnan sparar en favorit', until(marks, 3)); v.click(star, 63); ok('stjärnan tar bort den', until(lambda: not marks(), 3))
v.do('find'); v.type('del'); ok('fliksökning', bool(v.popup())); v.shot(shots + r'\fliksok.png'); v.key(13, v.edit()); ok('Enter byter flik', until(lambda: v.title().startswith('Delta')))
v.do('field'); v.type('beta'); v.shot(shots + r'\historik.png', v.popup()); v.key(0x28, v.edit()); v.key(0x28, v.edit()); v.key(0x1b, v.edit()); v.key(0x1b, v.edit())
v.click(17 + 8, 63); ok('bakåt till startsidan', until(lambda: v.title() == 'VYRE')); v.click(17 + 46, 63); ok('framåt till sidan', until(lambda: v.title().startswith('Delta')))
v.do('theme'); v.do('theme'); time.sleep(.6); v.do('new'); time.sleep(.5); v.do('before'); v.do('next'); v.key(0x1b, v.edit()); time.sleep(.3); v.shot(shots + r'\morkt.png'); v.do('menu'); time.sleep(.2); v.shot(shots + r'\morkt-meny.png', v.popup()); v.do('menu')
u.ShowWindow(w.HANDLE(v.hwnd), 3); time.sleep(.6); v.shot(shots + r'\max.png'); u.ShowWindow(w.HANDLE(v.hwnd), 6); time.sleep(.5); u.ShowWindow(w.HANDLE(v.hwnd), 9); time.sleep(.5); ok('maximera, minimera och återställ', v.alive() and u.IsZoomed(w.HANDLE(v.hwnd)))
u.ShowWindow(w.HANDLE(v.hwnd), 1); u.SetWindowPos(w.HANDLE(v.hwnd), None, 0, 0, 380, 300, 6); time.sleep(.4); v.shot(shots + r'\liten.png'); ok('ett mycket litet fönster klaras', v.alive()); u.SetWindowPos(w.HANDLE(v.hwnd), None, 0, 0, 1360, 880, 6)
def share(): c = usage(v.process.pid)[3]; time.sleep(4); return (usage(v.process.pid)[3] - c) / 4 * 100
shares = [share()]  # Webbmotorn städar en stund efter det som nyss hände, och en långsam dator behöver längre tid.
while shares[-1] >= 1.7 and len(shares) < 4: shares.append(share())
ok('nästan ingen processor i vila', shares[-1] < 1.7, ', '.join(f'{x:.2f}' for x in shares) + ' % av en kärna'); ok('stängs rent', v.close() == 0)
x = Vyre(exe, folder, port=cdp, private=True); time.sleep(.5); x.shot(shots + r'\privat.png'); ok('privat fönster öppnas och stängs', x.close() == 0)
print(f'{good} ok, {bad} fel'); sys.exit(bad > 0)
