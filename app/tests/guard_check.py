"""Det som inte ska komma in och inte ska ligga kvar. python guard_check.py VYRE.exe arbetsmapp krasch|utifran|stang
krasch: rapporter om krascher tas bort. utifran: vad andra program får öppna. stang: flikar som stängs medan de startar."""
import shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'vakt-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); port = {'krasch': 9475, 'utifran': 9476, 'stang': 9477}[part]; good = bad = 0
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
