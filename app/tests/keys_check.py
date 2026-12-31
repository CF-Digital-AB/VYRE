"""Riktiga tangenttryckningar. python keys_check.py VYRE.exe arbetsmapp
Med testfönstret främst skickas riktiga tangenter. Annars (till exempel när
skärmsläckaren är på) läggs de i testfönstrets egen kö med samma skifttangenter."""
import shutil, sys
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3])  # snedstreck åt fel håll får webbmotorn att avbryta nedladdningar
folder = os.path.join(base, 'keys'); shutil.rmtree(folder, ignore_errors=True); cdp = 9471; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
class KI(ctypes.Structure): _fields_ = [('vk', w.WORD), ('scan', w.WORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]
class IN(ctypes.Structure): _fields_ = [('type', w.DWORD), ('k', KI), ('pad', ctypes.c_ubyte * 8)]
class GUI(ctypes.Structure): _fields_ = [('size', w.DWORD), ('flags', w.DWORD)] + [(n, w.HWND) for n in ('active', 'focus', 'capture', 'menu', 'move', 'caret')] + [('rc', w.RECT)]
real = False
def inject(vk, up=False, text=0):
    if not up and u.GetForegroundWindow() != v.hwnd: raise SystemExit('AVBRUTET: ett annat fönster kom främst')
    i = IN(1, KI(0 if text else vk, text, (4 if text else 0) | (2 if up else 0), 0, 0)); u.SendInput(1, ctypes.byref(i), ctypes.sizeof(IN))
def focus():
    q = GUI(); q.size = ctypes.sizeof(q); u.GetGUIThreadInfo(u.GetWindowThreadProcessId(w.HANDLE(v.hwnd), None), ctypes.byref(q)); return q.focus or v.hwnd
def press(*keys):
    if real:
        try:
            for x in keys: inject(x)
        finally:
            for x in reversed(keys): inject(x, True)
    else:
        *mods, key = keys; him = u.GetWindowThreadProcessId(w.HANDLE(v.hwnd), None); me = k.GetCurrentThreadId(); assert u.AttachThreadInput(me, him, True); none = (ctypes.c_ubyte * 256)(); state = (ctypes.c_ubyte * 256)()
        for m in mods: state[m] = 0x80
        if 0x11 in mods and 0x12 in mods: state[0xa2] = state[0xa5] = 0x80
        u.SetKeyboardState(state); alt = 0x12 in mods and 0x11 not in mods; scan = u.MapVirtualKeyW(key, 0) << 16 | (0x1000000 if key in (0x25, 0x27) else 0) | (0x20000000 if alt else 0); h = focus()
        u.PostMessageW(h, 0x104 if alt else 0x100, key, scan | 1); time.sleep(.2); u.PostMessageW(h, 0x105 if alt else 0x101, key, scan | 0xc0000001 - (1 << 32)); time.sleep(.05); u.SetKeyboardState(none); u.AttachThreadInput(me, him, False)
    time.sleep(.3)
def write(s):
    if real:
        for c in s: inject(0, text=ord(c)); inject(0, True, ord(c))
    else:
        for c in s: u.PostMessageW(focus(), 0x102, ord(c), 1); time.sleep(.004)
    time.sleep(.3)
CTRL, SHIFT, ALT, TAB = 0x11, 0x10, 0x12, 9
def site(p):
    p = p.split('?')[0]
    if p == '/favicon.ico': return None
    if p == '/fil.bin': return b'x' * 200000
    return f'<title>{p[1:].capitalize()}</title><input id=i autofocus><a id=a href="/lank" target=_blank style="position:absolute;left:20px;top:60px">länk</a><a id=d href="/fil.bin" download>fil</a>'
port, seen = server(site); H = f'http://127.0.0.1:{port}'; os.makedirs(folder); v = Vyre(exe, folder, H + '/ett', port=cdp); p = page(cdp, '/ett'); until(lambda: v.title().startswith('Ett')); time.sleep(.5)
u.GetForegroundWindow.restype = w.HANDLE
for how in range(3):
    if u.GetForegroundWindow() == v.hwnd: break
    if how: u.ShowWindow(w.HANDLE(v.hwnd), 6); time.sleep(.4); u.ShowWindow(w.HANDLE(v.hwnd), 9)
    u.SetForegroundWindow(w.HANDLE(v.hwnd)); time.sleep(.6)
real = u.GetForegroundWindow() == v.hwnd; k.GetCurrentThreadId.restype = w.DWORD; print('     tangenter:', 'riktiga' if real else 'i testfönstrets egen kö', '- fokus:', end=' '); q = ctypes.create_unicode_buffer(80); u.GetClassNameW(w.HANDLE(focus()), q, 80); print(q.value)
T = lambda s: until(lambda: v.title().startswith(s), 4)
write('hej'); ok('sidan har fokus efter start', p.js('i.value') == 'hej', p.js('i.value'))
press(CTRL, ALT, 0x32); ok('AltGr+2 skriver @ och byter inte flik', p.js('i.value') in ('hej@', 'hej"', 'hej™', 'hej²', 'hej') and T('Ett'), p.js('i.value'))
press(CTRL, 0x54); write(H + '/tva'); press(13); ok('Ctrl+T, skriv, Enter', T('Tva')); press(CTRL, 0x31); ok('Ctrl+1', T('Ett')); press(CTRL, TAB); ok('Ctrl+Tab', T('Tva')); press(CTRL, SHIFT, TAB); ok('Ctrl+Skift+Tab', T('Ett')); press(CTRL, 0x39); ok('Ctrl+9', T('Tva'))
press(CTRL, 0x57); ok('Ctrl+W', T('Ett')); press(CTRL, SHIFT, 0x54); ok('Ctrl+Skift+T', T('Tva')); press(CTRL, 0x4c); write(H + '/tre'); press(13); ok('Ctrl+L', T('Tre')); press(ALT, 0x25); ok('Alt+vänster', T('Tva')); press(ALT, 0x27); ok('Alt+höger', T('Tre'))
press(CTRL, 0x4b); write('ett'); ok('Ctrl+K visar fliksökning', bool(v.popup())); press(13); ok('Enter i fliksökningen', T('Ett')); n = seen.count('/ett'); press(0x74); ok('F5 laddar om', until(lambda: seen.count('/ett') > n, 3)); time.sleep(.5)
r = w.RECT(); size = lambda: (u.GetWindowRect(w.HANDLE(v.hwnd), ctypes.byref(r)), r.right - r.left)[1]; full = u.GetSystemMetrics(0)
press(0x7a); ok('F11', until(lambda: size() == full, 2)); press(0x7a); ok('F11 tillbaka', until(lambda: size() < full, 2)); press(CTRL, SHIFT, 0x46); ok('Ctrl+Skift+F', until(lambda: size() == full, 2)); time.sleep(.3); press(CTRL, SHIFT, 0x46); ok('Ctrl+Skift+F tillbaka', until(lambda: size() < full, 2))
p.close(); p = page(cdp, '/ett'); tabs = lambda: [x[1].rsplit('/', 1)[1] for x in saved_tabs(folder)]
def mouse(b, mod=0):
    for t in ('mousePressed', 'mouseReleased'): p.call('Input.dispatchMouseEvent', type=t, x=30, y=68, button=b, clickCount=1, modifiers=mod); time.sleep(.05)
mouse('middle'); ok('mittenklick öppnar bakom', until(lambda: tabs().count('lank') == 1, 6) and v.title().startswith('Ett'), str(tabs())); mouse('left', 2); ok('Ctrl+klick öppnar bakom', until(lambda: tabs().count('lank') == 2, 6) and v.title().startswith('Ett')); mouse('left'); ok('vanligt klick öppnar framför', T('Lank'))
v.do('switch', 0); T('Ett'); down = os.path.join(folder, 'ned'); os.makedirs(down); p.call('Page.setDownloadBehavior', behavior='allow', downloadPath=down); p.js('d.click()', True); ok('nedladdning', until(lambda: any(f.endswith('.bin') and os.path.getsize(os.path.join(down, f)) == 200000 for f in os.listdir(down)), 8)); p.close()
os.makedirs(os.path.join(base, 'shots'), exist_ok=True); v.shot(os.path.join(base, r'shots\ned.png')); ok('stängs rent', v.close() == 0); print(f'{good} ok, {bad} fel'); sys.exit(bad > 0)
