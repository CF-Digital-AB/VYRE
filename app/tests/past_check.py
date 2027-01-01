"""Historiksidan. python past_check.py VYRE.exe arbetsmapp rensa|sida|flikar|sprak
rensa: varje tidsknapp. sida: sökning, klick, tangentbord, kryss och webbmotorns egen lista. flikar: vägen bakåt i flikarna. sprak: bilder på fyra språk, smalt och privat."""
import shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'past-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True)
port = {'rensa': 9465, 'sida': 9466, 'sprak': 9467, 'flikar': 9468}[part]; good = bad = 0; H = 3600; D = 24 * H; file = os.path.join(folder, 'historik.txt'); T = int(time.time())
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
def log():
    try: return [l.split('\t') for l in open(file, encoding='utf-8').read().split('\n') if l]
    except OSError: return []
def write(rows, lang='sv-SE', theme='ljust', tabs='en'):
    open(file, 'w', encoding='utf-8', newline='\n').write(''.join(f'{t}\t{u_}\t{n}\n' for t, u_, n in sorted(rows)))
    open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write(f'version=2\nspråk={lang}\ntema={theme}\nflikar={tabs}\nåterställ=av\n')
def rows(v): return [(n[4:].rsplit(':', 1)[0].split(':', 1), i, a) for (n, i), a in v.places().items() if n.startswith('val:')]
def visits(v): return [(k[0], k[1]) for k, i, a in rows(v) if k[0].isdigit() and k[1] != 'bort']
def view(v): return next(a for k, a in v.places().items() if k[0] == 'sida')
def wheel(v, way):
    a = view(v); pt = w.POINT(a[0] + 50, a[1] + 50); u.ClientToScreen(w.HANDLE(v.hwnd), ctypes.byref(pt)); u.PostMessageW(w.HANDLE(v.hwnd), 0x20a, ((120 * way) & 0xffff) << 16, (pt.y & 0xffff) << 16 | pt.x & 0xffff); time.sleep(.05)
def pick(v, key, value, nth=0, button='left'):
    for _ in range(80):
        x, y, wide, high = [a for k, i, a in rows(v) if k == [key, value]][nth]; top = view(v)
        if y < top[1]: wheel(v, 1)
        elif y + high > top[1] + top[3]: wheel(v, -1)
        elif button == 'middle': [u.PostMessageW(w.HANDLE(v.hwnd), m, 0, (y + high // 2) << 16 | (x + 60)) for m in (0x207, 0x208)]; time.sleep(.2); return
        else: v.click(x + min(wide // 2, 200), y + high // 2); time.sleep(.2); return
    raise RuntimeError(f'{key} {value} går inte att nå')
def day(t): return time.strftime('%Y%m%d', time.localtime(t))
def count(v): return len([k for k in v.places() if k[0] == 'flik'])
def shift_delete(v):
    """Skift hålls nere som i keys_check.py, utan att störa datorns eget tangentbord."""
    him, me = u.GetWindowThreadProcessId(w.HANDLE(v.hwnd), None), k.GetCurrentThreadId(); assert u.AttachThreadInput(me, him, True); none, state = (ctypes.c_ubyte * 256)(), (ctypes.c_ubyte * 256)(); state[0x10] = 0x80
    u.SetKeyboardState(state); u.PostMessageW(w.HANDLE(v.edit()), 0x100, 0x2e, 1); time.sleep(.3); u.SetKeyboardState(none); u.AttachThreadInput(me, him, False); time.sleep(.3)
def finish(): print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
ages = [(5 * 60, 'nyss'), (50 * 60, 'minuter50'), (3 * H, 'timmar3'), (7 * H, 'timmar7'), (20 * H, 'timmar20'), (3 * D, 'dagar3'), (20 * D, 'dagar20'), (60 * D, 'dagar60'), (400 * D, 'dagar400')]

if part == 'rensa':
    write([(T - a, f'https://{n}.example/', n) for a, n in ages] + [(T - 3 * D - 60, 'https://nyss.example/', 'nyss förut')]); v = Vyre(exe, folder, port=port); v.do('past'); ok('sidan öppnas', v.title() == 'Historik – VYRE', v.title()); s = visits(v)
    ok('alla besök syns', len(s) == 10, str(len(s))); ok('nyast först, under rätt dag', s[0] == (day(T - 300), 'nyss.example') and s[-1] == (day(T - 400 * D), 'dagar400.example') and [x[0] for x in s] == sorted((x[0] for x in s), reverse=True)); v.shot(shots + r'\historik.png'); left = 10
    for span, seconds, names in (('1h', H, ['timmar3', 'timmar7', 'timmar20', 'dagar3', 'nyss', 'dagar20', 'dagar60', 'dagar400']), ('8h', 8 * H, ['timmar20', 'dagar3', 'nyss', 'dagar20', 'dagar60', 'dagar400']), ('24h', D, ['dagar3', 'nyss', 'dagar20', 'dagar60', 'dagar400']), ('7d', 7 * D, ['dagar20', 'dagar60', 'dagar400']), ('4v', 28 * D, ['dagar60', 'dagar400']), ('allt', 0, [])):
        pick(v, 'rensa', span); kept = lambda: [x[1].split('/')[2].split('.')[0] for x in reversed(log())]; done = until(lambda: kept() == names, 5); ok(f'{span}: rätt besök är borta ur filen', done, str(kept())); ok(f'{span}: och från sidan', [x[1].split('.')[0] for x in visits(v)] == names)
    v.shot(shots + r'\historik-tom.png'); v.close(); v = Vyre(exe, folder, port=port); v.do('past'); ok('tom även efter omstart', not visits(v) and not log()); v.close()
    import threading
    write([(T - a, f'https://{n}.example/', n) for a, n in ages]); v = Vyre(exe, folder, port=port); v.do('past'); note = lambda: (v.do('places', more=1), open(os.path.join(folder, 'state.txt'), encoding='utf-8').read().rstrip('\n').split('\t')[-1])[1]
    f = open(file, encoding='utf-8'); pick(v, 'rensa', 'allt'); ok('en fil som hålls av någon annan: VYRE säger att inget raderades', 'kunde inte raderas' in note(), note()); ok('och allt är kvar', len(log()) == len(visits(v)) == len(ages)); f.close()
    f = open(file, encoding='utf-8'); threading.Timer(.4, f.close).start(); pick(v, 'rensa', 'allt'); ok('hålls den bara en kort stund raderas allt', until(lambda: not log(), 4) and not visits(v) and 'är raderad' in note(), note()); v.close(); finish()

if part == 'sida':
    local, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>'); h = f'http://127.0.0.1:{local}/'; engine = os.path.join(folder, 'WebView2', 'EBWebView', 'Default', 'History')
    def known(word):
        try: return any(word.encode() in open(engine + x, 'rb').read() for x in ('', '-wal', '-journal') if os.path.exists(engine + x))
        except OSError: return None
    write([(T - 2 * D - i * 60, f'https://sajt{i}.example/sida', f'Gammal sida {i}') for i in range(700)] + [(T - 2 * D - 30, 'https://sajt5.example/sida', 'Gammal sida 5')]); v = Vyre(exe, folder, port=port)
    for n in ('alfaprov', 'betaprov', 'gammaprov'): v.go(h + n); until(lambda: v.title().lower().startswith(n), 10); time.sleep(.3)
    v.do('past'); ok('öppnas i en ny flik från en webbsida', count(v) == 2); s = visits(v); ok('nya besök syns direkt', [x[1].split('/')[-1] for x in s[:3]] == ['gammaprov', 'betaprov', 'alfaprov'], str(s[:3])); ok('200 åt gången, varje adress en gång om dagen', len(s) == 200 and len(set(s)) == 200); v.key(0x23); pick(v, 'fler', ''); ok('Visa fler', len(visits(v)) == 600, str(len(visits(v)))); v.key(0x24)
    v.shot(shots + r'\historik-sida.png'); pick(v, 'sökord', ''); ok('sökfältet öppnas', bool(u.IsWindowVisible(w.HANDLE(v.edit())))); v.type('gammal 69'); time.sleep(.3); s = visits(v); ok('sökningen filtrerar medan man skriver', len(s) == 17 and all('69' in x[1] for x in s), str(len(s))); v.shot(shots + r'\historik-sok.png')
    v.key(0x0d, v.edit()); ok('Enter behåller sökningen', len(visits(v)) == 17 and not u.IsWindowVisible(w.HANDLE(v.edit()))); u.PostMessageW(w.HANDLE(v.hwnd), 0x102, ord('q'), 1); time.sleep(.3); ok('att börja skriva söker', bool(u.IsWindowVisible(w.HANDLE(v.edit())))); v.key(0x1b, v.edit()); ok('Esc tömmer sökningen', len(visits(v)) == 200)
    top = visits(v)[0]; pick(v, top[0], 'bort', 0); ok('krysset tar bort ett besök', 'gammaprov' not in open(file, encoding='utf-8').read() and visits(v)[0][1].endswith('betaprov')); n = count(v)
    ok('webbmotorns egen lista är också tömd', until(lambda: known('alfaprov') is False and known('gammaprov') is False, 12), f'alfaprov {known("alfaprov")}')
    pick(v, *visits(v)[1], button='middle'); ok('mittenknappen öppnar bakom', count(v) == n + 1 and v.title().startswith('Historik')); pick(v, *visits(v)[0]); ok('ett klick öppnar sidan', until(lambda: v.title().startswith('Betaprov'), 10), v.title()); v.do('back'); time.sleep(.5); ok('bakåt kommer till historiken', v.title().startswith('Historik') and len(visits(v)) > 5)
    v.key(0x24); [v.key(0x28) for _ in range(8)]; first = visits(v)[0]; v.shot(shots + r'\historik-tangent.png'); v.key(0x2e); ok('Delete tar bort det valda', visits(v)[0] != first, str(first)); wheel(v, -1); v.do('setup'); r = [k for k, i, a in rows(v)]; ok('inställningarna har en knapp hit', ['historik', ''] in r); pick(v, 'historik', ''); ok('som öppnar historiken', v.title().startswith('Historik'))
    pick(v, 'rensa', '1h'); ok('senaste timmen: resten finns kvar', until(lambda: len(log()) == 701 and not any('prov' in x for l in log() for x in l), 5), str(len(log()))); v.do('reopen'); ok('stängs utan fel', v.close() == 0); finish()

if part == 'flikar':
    local, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:].capitalize()}</title><h1>{p}</h1>'); h = f'http://127.0.0.1:{local}/'
    def way(tab): return [x.split('/')[-1] for t in saved_tabs(folder)[tab:tab + 1] for x in t if x.startswith('http')]
    def disk():
        """Allt som står i filerna med flikar, även i de äldre kopiorna."""
        out = {}
        for n in os.listdir(folder):
            if n.startswith('flikar.txt'):
                try: out[n] = open(os.path.join(folder, n), encoding='utf-8').read()
                except OSError: pass    # den byts just nu
        return out
    def none(*words): return not any(x in text for text in disk().values() for x in words)
    def engine(part): p = page(port, part); r = p.call('Page.getNavigationHistory'); p.close(); return [x['url'].split('/')[-1] for x in r['entries']]
    def go(n): v.go(h + n); until(lambda: v.title().lower().startswith(n), 10); time.sleep(.4)
    write([(T - 2 * D, h + 'gammal', 'Gammal')]); path = os.path.join(folder, 'installningar.txt'); text = open(path, encoding='utf-8').read().replace('återställ=av', 'återställ=på'); open(path, 'w', encoding='utf-8').write(text)
    v = Vyre(exe, folder, port=port); [go(n) for n in ('gammal', 'ettan', 'tvaan')]; v.do('new'); [go(n) for n in ('trean', 'fyran')]
    ok('vägen till flikarna sparas', until(lambda: {'gammal', 'ettan', 'tvaan'} <= set(way(0)) and {'trean', 'fyran'} <= set(way(1)), 8), str(disk())[:300]); time.sleep(2.2)
    v.do('past'); pick(v, 'rensa', '1h'); ok('senaste timmen: adresserna är borta ur flikarnas filer', until(lambda: none('ettan', 'trean') and 'tvaan' in way(0) and 'fyran' in way(1), 5), {n: [w_ for w_ in ('gammal', 'ettan', 'tvaan', 'trean', 'fyran') if w_ in t] for n, t in disk().items()})
    ok('den äldre kopian är borta', until(lambda: list(disk()) == ['flikar.txt'], 1), list(disk())); ok('ett äldre besök finns kvar i historiken', [x[1] for x in log()] == [h + 'gammal'])
    ok('webbmotorn har också glömt vägen', until(lambda: engine('/tvaan') == ['tvaan'] and engine('/fyran') == ['fyran'], 6), f'{engine("/tvaan")} {engine("/fyran")}')
    v.do('switch', 1); go('femman'); ok('nya sidor får en ny väg', until(lambda: 'femman' in way(1), 8) and none('ettan', 'trean') and 'fyran' not in way(1), way(1)); v.do('back'); ok('bakåt fungerar från den nya sidan', until(lambda: v.title().startswith('Fyran'), 6), v.title()); v.do('forward'); until(lambda: v.title().startswith('Femman'), 6)
    v.do('switch', 0); v.do('free'); time.sleep(.6); v.do('forget'); ok('allt: även i en flik som inte är laddad', none('ettan', 'trean', 'fyran', 'gammal') and len(saved_tabs(folder)) == 3, {n: t[:400] for n, t in disk().items()})
    ok('stängs utan fel', v.close() == 0); ok('inget kommer tillbaka när fönstret stängs', none('ettan', 'trean', 'fyran', 'gammal') and 'tvaan' in way(0) and 'femman' in way(1), list(disk()))
    v = Vyre(exe, folder, port=port); ok('flikarna öppnas igen', until(lambda: count(v) == 3, 8), str(count(v))); v.do('switch', 0); until(lambda: v.title().startswith('Tvaan'), 8); go('sexan'); until(lambda: 'sexan' in way(0), 6)
    v.do('setup'); pick(v, 'återställ', 'av'); ok('inga flikar sparas när de inte ska öppnas igen', until(lambda: disk() == {}, 5), list(disk())); v.do('switch', 0); go('sjuan'); time.sleep(2.6); ok('inte heller senare', disk() == {}, list(disk()))
    v.do('setup'); pick(v, 'återställ', 'på'); ok('de sparas igen när det slås på', until(lambda: 'sjuan' in way(0), 5), list(disk())); v.do('setup'); pick(v, 'återställ', 'av'); v.close(); ok('och inget är kvar efter att fönstret stängts', disk() == {}, list(disk()))
    # Ett förslag som tas bort med Skift+Delete är borta överallt, precis som med krysset.
    write([(T - 2 * D, h + 'forsta', 'Forsta'), (T - 3 * D, h + 'andra', 'Andra')]); text = open(path, encoding='utf-8').read().replace('återställ=av', 'återställ=på'); open(path, 'w', encoding='utf-8').write(text)
    v = Vyre(exe, folder, port=port); [go(n) for n in ('forsta', 'mellan', 'sista')]; until(lambda: 'forsta' in way(0) and 'mellan' in way(0), 8); time.sleep(2.2)
    v.do('field'); v.type('forsta')
    for _ in range(4): v.key(0x28, v.edit()); shift_delete(v)
    ok('förslaget är borta ur historiken', until(lambda: not [x for x in log() if x[1] == h + 'forsta'] and len(log()) == 3, 5), log()); ok('och ur flikarnas filer, även den äldre kopian', until(lambda: none('forsta') and 'sista' in way(0) and list(disk()) == ['flikar.txt'], 5), {n: t[:200] for n, t in disk().items()}); ok('webbmotorn har glömt vägen', until(lambda: 'forsta' not in engine('/sista'), 6), engine('/sista'))
    v.key(27, v.edit()); ok('stängs utan fel', v.close() == 0); ok('inget kommer tillbaka när fönstret stängs', none('forsta') and not [x for x in log() if 'forsta' in x[1]], list(disk()))
    # En äldre VYRE har rensat historiken men lämnat vägen till flikarna kvar.
    write([]); text = open(path, encoding='utf-8').read().replace('återställ=av', 'återställ=på'); open(path, 'w', encoding='utf-8').write(text)
    for n in ('flikar.txt', 'flikar.txt.gammal'): open(os.path.join(folder, n), 'w', encoding='utf-8', newline='\n').write(f'VYRE 2\naktiv\t0\nflik\t{h}tvaan\tTvaan\t0\t0\t1\t{h}ettan\t{h}tvaan\n')
    v = Vyre(exe, folder, port=port); until(lambda: v.title().startswith('Tvaan'), 10); v.do('forget'); ok('allt tar också det som en äldre VYRE lämnade', none('ettan') and way(0)[:1] == ['tvaan'], disk()); v.close(); finish()

if part == 'sprak':
    names = {}
    for lang, theme, tabs in (('sv-SE', 'mörkt', 'en'), ('en-US', 'ljust', 'en'), ('zh-CN', 'ljust', 'vänster'), ('id-ID', 'ljust', 'en')):
        write([(T - a, f'https://www.{n}.example/', f'En sida om {n} med ett ganska långt namn som inte får plats överallt') for a, n in ages], lang, theme, tabs); v = Vyre(exe, folder, port=port); v.do('past'); names[lang] = v.title(); v.shot(shots + rf'\historik-{lang}.png')
        if lang == 'id-ID': u.SetWindowPos(w.HANDLE(v.hwnd), None, 0, 0, 520, 700, 0x16); time.sleep(.3); v.shot(shots + r'\historik-smal.png'); ok('allt får plats i ett smalt fönster', all(a[0] >= 0 and a[0] + a[2] <= 520 for k, i, a in rows(v)))
        v.close()
    ok('fyra språk', list(names.values()) == ['Historik – VYRE', 'History – VYRE', '历史记录 – VYRE', 'Riwayat – VYRE'], str(names)); before = log(); v = Vyre(exe, folder, port=port, private=True); v.go('vyre://history'); time.sleep(.5); ok('privat fönster visar ingen historik', v.title().startswith(('Riwayat', 'Historik', 'History')) and not visits(v), v.title()); v.do('forget'); v.shot(shots + r'\historik-privat.png'); v.close(); ok('och rör inte den vanliga', log() == before); finish()
