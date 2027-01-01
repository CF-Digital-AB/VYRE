"""Det som inte ska komma in och inte ska ligga kvar. python guard_check.py VYRE.exe arbetsmapp krasch|utifran
krasch: rapporter om krascher tas bort. utifran: vad andra program får öppna."""
import shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'vakt-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); port = {'krasch': 9475, 'utifran': 9476}[part]; good = bad = 0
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
