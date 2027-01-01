"""Det som inte ska komma in och inte ska ligga kvar. python guard_check.py VYRE.exe arbetsmapp krasch|utifran|stang|disk
krasch: rapporter om krascher tas bort. utifran: vad andra program får öppna. stang: flikar som stängs medan de startar.
disk: fönstret svarar medan disken är upptagen, och allt sparas ändå."""
import shutil, sys, threading
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'vakt-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); port = {'krasch': 9475, 'utifran': 9476, 'stang': 9477, 'disk': 9481}[part]; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
def finish(): print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
def count(v): return len([k for k in v.places() if k[0] == 'flik'])
open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write('version=2\nspråk=sv-SE\ntema=ljust\nåterställ=av\n')
local, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>'); h = f'http://127.0.0.1:{local}/'

if part == 'krasch':
    place = os.path.join(folder, 'WebView2', 'EBWebView', 'Crashpad')
    def reports(): return [os.path.join(r, f) for d in ('reports', 'attachments') for r, _, fs in os.walk(os.path.join(place, d)) for f in fs]
    def crash(v, name):
        v.go(h + name); p = page(port, '/' + name); until(lambda: v.title().lower().startswith(name), 10)
        try: p.call('Page.crash', 2)
        except (OSError, RuntimeError): pass
        return until(reports, 10)
    v = Vyre(exe, folder, port=port); ok('en krasch ger en rapport', crash(v, 'ettan'), len(reports())); time.sleep(1); ok('stängs utan fel', v.close() == 0); time.sleep(1.5)
    extra = os.path.join(place, 'attachments', 'prov'); os.makedirs(extra, exist_ok=True); open(os.path.join(extra, 'bilaga.txt'), 'w').write('x'); ok('rapporten ligger kvar', len(reports()) > 1, len(reports()))
    v = Vyre(exe, folder, port=port); v.go(h + 'tvaan'); until(lambda: v.title().startswith('Tvaan'), 10); ok('gamla rapporter är borta när motorn startar', until(lambda: not reports(), 5), reports())
    ok('en ny krasch', crash(v, 'trean')); time.sleep(1.5); v.go(h + 'fyran'); ok('nästa sida öppnas ändå', until(lambda: v.title().startswith('Fyran'), 10), v.title()); v.do('wipe'); ok('Rensa kakor, inloggningar och cache tar rapporterna också', until(lambda: not reports(), 8), reports()); v.go(h + 'femman'); ok('och motorn arbetar vidare', until(lambda: v.title().startswith('Femman'), 10) and v.alive(), v.title()); ok('stängs utan fel igen', v.close() == 0); finish()

if part == 'utifran':
    def hand(*text): return subprocess.run([exe, '--profil', folder, *text], timeout=20).returncode
    file = os.path.join(folder, 'en sida å.html'); open(file, 'w', encoding='utf-8').write('<meta charset=utf-8><title>Filen å</title>')
    share = r'\\127.0.0.1\vyre-prov\x.html'; urls = lambda: [x['url'] for x in pages(port)]
    v = Vyre(exe, folder, share, port=port); time.sleep(1); ok('en utdelad mapp öppnas inte när VYRE startar', count(v) == 1 and v.title() == 'VYRE' and not any('vyre-prov' in x for x in urls()), f'{v.title()} {urls()}')
    ok('startsidan visas i stället', ('falt', 0) in v.places() or bool(u.IsWindowVisible(w.HANDLE(v.edit()))), sorted({k[0] for k in v.places()}))
    ok('en webbadress öppnas', hand(h + 'ettan') == 0 and until(lambda: v.title().startswith('Ettan'), 10), v.title()); n = count(v)
    for text in (share, share.replace('\\', '/'), 'file://127.0.0.1/vyre-prov/x.html', 'file:////127.0.0.1/vyre-prov/x.html', 'edge://settings', 'view-source:' + h + 'ettan', 'vyre://settings'):
        hand(text); time.sleep(.6); ok(f'{text} öppnas inte', count(v) == n and v.title().startswith('Ettan'), f'{count(v)} {v.title()}')
    ok('en fil på datorn öppnas', hand(file) == 0 and until(lambda: v.title().startswith('Filen å'), 10), v.title()); ok('även som adress', hand('file:///' + file.replace('\\', '/').replace(' ', '%20')) == 0 and until(lambda: count(v) == n + 2, 8), count(v))
    hand(share, h + 'tvaan'); ok('det som får öppnas bland flera öppnas', until(lambda: v.title().startswith('Tvaan'), 10) and count(v) == n + 3, f'{v.title()} {count(v)}')
    v.go('view-source:' + h + 'ettan'); ok('adressfältet tar emot mer', until(lambda: v.title().startswith('view-source:'), 8), v.title()); ok('stängs utan fel', v.close() == 0); finish()

if part == 'stang':
    def start(**more): v = Vyre(exe, folder, h + 'ettan', port=port, **more); until(lambda: v.title().startswith('Ettan'), 12); time.sleep(.5); return v
    def after(t, ms):
        while time.perf_counter() - t < ms / 1000: time.sleep(.001)
    def lives(v): time.sleep(.3); return v.process.poll() is None and v.alive()
    def quick(v, what, ms, run=None):
        """Stänger fliken så här lång tid efter att den bad om en sida."""
        t = time.perf_counter(); (run or (lambda: v.do(what, timeout=20000)))(); after(t, ms)
        try: v.do('close', timeout=20000)
        except AssertionError: pass
        good = lives(v); ok(f'{what}, stängd efter {ms} ms', good, '' if good else v.process.poll()); return v if good else start()
    v = start()
    for what in ('copy', 'reopen', 'new'):
        for ms in (0, 30, 70, 100, 130):
            if what == 'reopen': v.do('copy'); until(lambda: len(pages(port)) == 2, 8); time.sleep(.3); v.do('close'); time.sleep(.2)
            v = quick(v, what, ms)
    for ms in (0, 30, 70, 100, 130):
        # Ett fönster som sidan öppnar. Det är sidans tills det är stängt.
        p = page(port, '/ettan'); v = quick(v, 'popup', ms, lambda: p.js('void open("/barn")', True)); p.close()
    for _ in range(3): [v.do('copy') for _ in range(6)]; time.sleep(.08); [v.do('close') for _ in range(6)]
    ok('sex flikar i taget', lives(v)); ok('den första finns kvar', count(v) == 1 and v.title().startswith('Ettan'), f'{count(v)} {v.title()}')
    ok('inga sidor blir kvar', until(lambda: len(pages(port)) == 1, 12), [x['url'] for x in pages(port)])
    for ms in (30, 100): v.do('copy'); [time.sleep(ms / 1000) or v.do('shield') for _ in range(2)]
    ok('en sida som byts ut medan den startar', lives(v) and until(lambda: v.title().startswith('Ettan'), 8), v.title())
    for what in ('copy', 'new'):
        for ms in (0, 30, 70, 100, 130): v = v if lives(v) else start(); v.do(what); time.sleep(ms / 1000); code = v.close(20); ok(f'VYRE stängs {ms} ms efter {what}', code == 0, code); time.sleep(1.5); v = start()
    for ms in (0, 30, 70, 100, 130):
        v.do('copy'); time.sleep(ms / 1000); engine = [q for q, x in tree(v.process.pid) if x.lower() == 'msedgewebview2.exe'][0]; x = k.OpenProcess(1, False, engine); k.TerminateProcess(w.HANDLE(x), 1); k.CloseHandle(w.HANDLE(x))
        ok(f'motorn dör {ms} ms efter copy', lives(v) and until(lambda: v.title().startswith('Ettan') and len(pages(port)) == 1, 12), [v.process.poll(), v.title(), len(pages(port))]); v = v if lives(v) else start()
    v.close(); time.sleep(1.5); v = start(private=True)
    for what in ('copy', 'new'):
        for ms in (0, 30, 70, 100, 130): v = quick(v, what, ms)
    ok('stängs utan fel', v.close() == 0); finish()

if part == 'disk':
    k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateFileW.restype = k.CreateEventW.restype = w.HANDLE; k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]; k.CloseHandle.argtypes = [w.HANDLE]
    k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, ctypes.c_void_p]; k.CreateEventW.argtypes = [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR]; k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    class Over(ctypes.Structure): _fields_ = [('a', ctypes.c_void_p), ('b', ctypes.c_void_p), ('c', ctypes.c_uint64), ('event', w.HANDLE)]
    class Slow:
        """A disk that stands still: who opens the file waits until it is let go."""
        def __init__(self, name):
            path = os.path.join(folder, name)
            for _ in range(100):
                self.h = k.CreateFileW(path, 0xC0000000, 7, None, 4, 0x40000080, None)
                if self.h != w.HANDLE(-1).value: break
                time.sleep(.02)
            self.over = Over(event=k.CreateEventW(None, True, False, None)); got = k.DeviceIoControl(self.h, 0x90008, None, 0, None, 0, None, ctypes.byref(self.over)); assert not got and ctypes.get_last_error() == 997, ctypes.get_last_error()
        def met(self, wait=5): return k.WaitForSingleObject(self.over.event, int(wait * 1000)) == 0
        def free(self): k.CloseHandle(self.h); k.CloseHandle(self.over.event)
    def read(name):
        try: return open(os.path.join(folder, name), encoding='utf-8').read()
        except OSError: return ''
    def quick(v):
        """How long VYRE takes to answer, at most, in milliseconds."""
        worst = 0
        for _ in range(8): t = time.perf_counter(); v.do('places', timeout=20000); worst = max(worst, (time.perf_counter() - t) * 1000); time.sleep(.03)
        return worst
    open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write('version=2\nspråk=sv-SE\ntema=ljust\n')
    v = Vyre(exe, folder, h + 'ettan', port=port); until(lambda: v.title().startswith('Ettan'), 10); until(lambda: 'ettan' in read('flikar.txt') and 'ettan' in read('historik.txt'), 15); time.sleep(.5)
    def stall(what, name, act, done):
        """The window answers while the file is held for a while, and what was done is saved afterwards."""
        file = name.replace('.ny', ''); before = read(file); slow = Slow(name); seen_ = []; hold = threading.Thread(target=lambda: (seen_.append(slow.met(10)), time.sleep(2), slow.free())); hold.start()
        t = time.perf_counter(); act(); took = (time.perf_counter() - t) * 1000; met = until(lambda: seen_, 11) and seen_[0]; whole = name == file or read(file) == before; worst = quick(v); hold.join()
        ok(f'{what}: disken står still', met); ok(f'{what}: fönstret svarar ändå', took < 1000 and worst < 1000, f'{took:.0f} och {worst:.0f} ms'); ok(f'{what}: det gamla är helt under tiden', whole)
        ok(f'{what}: sparas när disken är med igen', until(lambda: done(read(file)), 8), '' if done(read(file)) else read(file)[-160:])
    wait = lambda *names: (lambda: [v.do(n, timeout=20000) for n in names])
    stall('temat', 'installningar.txt.ny', wait('theme'), lambda s: 'tema=mörkt' in s)
    stall('temat två gånger', 'installningar.txt.ny', wait('theme', 'theme'), lambda s: 'tema=ljust' in s)
    stall('en favorit', 'favoriter.txt.ny', wait('mark'), lambda s: 'ettan' in s)
    stall('flikarna', 'flikar.txt.ny', lambda: v.go(h + 'tvaan'), lambda s: 'tvaan' in s)
    stall('historiken', 'historik.txt', lambda: v.go(h + 'trean'), lambda s: 'trean' in s)
    # Somebody else has the file, such as the virus scanner, longer than a moment.
    lock = k.CreateFileW(os.path.join(folder, 'installningar.txt'), 0x80000000, 1, None, 3, 0x80, None); v.do('theme', timeout=20000); time.sleep(.6); k.CloseHandle(lock); ok('en fil som någon annan håller sparas efteråt', until(lambda: 'tema=mörkt' in read('installningar.txt'), 8))
    slow = Slow('installningar.txt.ny'); threading.Timer(4, slow.free).start(); v.do('theme', timeout=20000); slow.met(3); v.post(0x10); time.sleep(1); there = v.process.poll() is None; end = v.process.wait(15); ok('VYRE väntar in disken när det stängs', there and end == 0, end); ok('det sista valet är sparat', 'tema=auto' in read('installningar.txt'))
    finish()
