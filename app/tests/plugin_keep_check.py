"""Det användaren har valt för ett tillägg gäller, även efter en uppdatering. python plugin_keep_check.py VYRE.exe arbetsmapp val|byte|adress [port]
val: av, på och borttaget når motorn, även om VYRE stängs innan en sida har öppnats. byte: en uppdatering som går fel.
adress: en webbsida kan inte få VYRE att öppna tilläggets sidor senare, men tilläggets egna flikar kommer tillbaka.
Tillägget är påhittat. Ligger CF Auth Pass i tillagg bredvid VYRE.exe provas även det som VYRE uppdaterar själv."""
import shutil, sys, urllib.request
from drive import *
exe, base, part = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]; cdp = int(sys.argv[4]) if sys.argv[4:] else {'val': 9478, 'byte': 9479, 'adress': 9480}[part]; good = bad = 0
folder, made, home = (os.path.join(base, f'{x}-{part}') for x in ('behall', 'behall-prov', 'behall-program')); [shutil.rmtree(x, ignore_errors=True) for x in (folder, made, home)]
os.makedirs(folder); os.makedirs(home); beside = os.path.join(os.path.dirname(exe), 'tillagg', 'cf-auth-pass'); shutil.copy(exe, home); exe = home + r'\VYRE.exe'
open(folder + r'\installningar.txt', 'w', encoding='utf-8').write('version=2\nspråk=sv-SE\n')
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {str(note)[:300]!r}', flush=True)
    if v: good += 1
    else: bad += 1
def make(version='1.0', name='Valv'):
    """Ett tillägg som märker varje sida och kan spara."""
    shutil.rmtree(made, ignore_errors=True); os.makedirs(made)
    json.dump({'manifest_version': 3, 'name': name, 'version': version, 'background': {'service_worker': 'bg.js'}, 'action': {'default_popup': 'ruta.html'}, 'permissions': ['storage'],
               'content_scripts': [{'matches': ['http://127.0.0.1/*'], 'js': ['cs.js'], 'run_at': 'document_start'}]}, open(made + r'\manifest.json', 'w'))
    open(made + r'\bg.js', 'w').write('chrome.runtime.onMessage.addListener(()=>{})'); open(made + r'\ruta.html', 'w').write('<!doctype html><title>ruta</title><body>ruta'); open(made + r'\cs.js', 'w').write("document.documentElement.dataset.id=chrome.runtime.id;chrome.runtime.sendMessage(1)")
def read(name):
    try: return open(os.path.join(folder, name), encoding='utf-8').read()
    except OSError: return ''
registry = lambda slug='valv': next((l.split('\t') for l in read('tillagg.txt').split('\n')[1:] if l.startswith(slug + '\t')), [''] * 8)
def write(**change):
    """Listan som en äldre VYRE lämnade den, utan uppgiften om vad motorn har läst."""
    row = registry(change.pop('slug', 'valv'))[:7]
    for name, text in change.items(): row[['version', 'id', 'on', 'gone'].index(name) + 1] = text
    open(folder + r'\tillagg.txt', 'w', encoding='utf-8', newline='\n').write('VYRE tillägg 1\n' + '\t'.join(row) + '\n')
def notice(): v.do('places', more=1); return read('state.txt').rstrip('\n').split('\t')[-1]
def targets():
    try: return json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json/list', timeout=3))
    except OSError: return []
def worker(ident):
    x = until(lambda: [x for x in targets() if x['type'] == 'service_worker' and ident in x['url']], 10); assert x, f'bakgrunden saknas: {ident} ' + str([t['url'][:80] for t in targets()])
    p = Page(x[0]['webSocketDebuggerUrl']); until(lambda: p.js('!!(globalThis.chrome&&chrome.storage)'), 5); return p
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:]}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{port}'; step = 0
def visit():
    """Öppnar en sida, väntar på att motorn har fått veta allt, och säger om tillägget märkte nästa sida."""
    global step
    for _ in range(2): step += 1; v.go(f'{here}/s{step}'); page(cdp, f'/s{step}').close(); time.sleep(1.2)
    p = page(cdp, f'/s{step}'); marked = p.js('document.documentElement.dataset.id||""'); p.close(); return marked
def open_start():
    """Bara startsidan, så att motorn inte har startat."""
    [os.path.exists(folder + x) and os.remove(folder + x) for x in (r'\flikar.txt', r'\flikar.txt.ny', r'\flikar.txt.gammal')]; v = Vyre(exe, folder, port=cdp); time.sleep(.8); return v
def leave(): code = v.close(20); time.sleep(1.2); return code
def add(): open(folder + r'\prov-mapp.txt', 'w').write(made); v.do('add', timeout=20000)
helper = lambda: next(os.path.join(d, x) for d, _, fs in os.walk(folder + r'\tillagg\valv') for x in fs if x == 'vyre-help.js')
def old_worker():
    """Motorn får en bakgrund med en äldre hjälp, som i en profil från en äldre VYRE."""
    global v, text
    text = open(helper(), encoding='utf-8', newline='').read(); write(id='')
    v = open_start(); open(helper(), 'w').write('globalThis.__gammal=1;'); visit(); p = worker(ident); assert p.js('!!globalThis.__gammal'), 'den gamla hjälpen används inte'; p.close(); leave(); write()
new_help = lambda: (lambda p: (p.js('!!globalThis.__vyreHelp&&!globalThis.__gammal'), p.close())[0])(worker(ident))

if part == 'val':
    make(); v = Vyre(exe, folder, here + '/ett', port=cdp); page(cdp, '/ett').close(); add(); until(lambda: registry()[2], 10); ident = registry()[2]; ok('tillägget märker sidor', visit() == ident)
    p = worker(ident); p.js('chrome.storage.local.set({x:"valvet"}).then(()=>1)'); p.close(); leave(); kept = lambda: (lambda p: (p.js('chrome.storage.local.get("x").then(x=>String(x.x))'), p.close())[0])(worker(ident))
    old_worker(); v = open_start(); ok('hjälpen byts vid start', open(helper(), encoding='utf-8').read() == text); leave(); v = open_start(); visit(); ok('motorn får den nya även om VYRE stängdes innan en sida öppnades', new_help()); ok('det sparade finns kvar', kept() == 'valvet'); leave()
    old_worker(); open(helper(), 'w', encoding='utf-8', newline='').write(text); v = open_start(); visit(); ok('en profil där motorn har kvar den gamla hjälpen lagar sig själv', new_help() and kept() == 'valvet'); leave()
    v = open_start(); visit(); before = registry(); ok('sedan lämnas den i fred', before[7:] == ['1'] and new_help(), before); leave()
    old_worker(); v = open_start(); v.do('extra', more=1); ok('avstängt direkt efter bytet', visit() == ''); leave(); v = open_start(); ok('även efter en omstart', visit() == '' and registry()[3] == '0', registry())
    v.do('extra', more=1); time.sleep(1); ok('på igen, med den nya hjälpen och det sparade', visit() == ident and new_help() and kept() == 'valvet'); leave()
    write(id='', on='0'); v = open_start(); ok('en profil där det aldrig stängdes av lagar sig själv', visit() == '', registry()); v.do('extra', more=1); time.sleep(1); ok('och det går att slå på', visit() == ident and kept() == 'valvet'); leave()
    write(id='', gone='1'); v = open_start(); ok('en profil där det aldrig togs bort lagar sig själv', visit() == '' and until(lambda: not os.path.exists(folder + r'\tillagg\valv'), 6), registry()); ok('ett borttaget har inget namn kvar hos motorn', registry()[2] == '' and registry()[4] == '1', registry())
    add(); until(lambda: registry()[2], 10); ok('tillagt igen börjar det från noll', visit() == ident and kept() == 'undefined', registry()); p = worker(ident); p.js('chrome.storage.local.set({x:"nytt"}).then(()=>1)'); p.close(); leave()
    old_worker(); v = open_start(); v.do('extra', more=2); ok('borttaget direkt efter bytet', registry()[2:5] == [ident, '1', '1'], registry()); leave(); v = open_start(); ok('når motorn efter en omstart', visit() == '' and until(lambda: not os.path.exists(folder + r'\tillagg\valv'), 6), registry()); leave(); v = open_start(); ok('och kommer inte tillbaka', visit() == '')
    import threading
    def held(act):
        """Något annat program har listan öppen medan valet görs."""
        f = open(folder + r'\tillagg.txt', encoding='utf-8'); threading.Timer(1, f.close).start(); act(); time.sleep(1.5)
    held(add); until(lambda: registry()[2], 10); ok('tillagt medan listan är upptagen står det i listan', registry()[4] == '0' and visit() == registry()[2], registry()); held(lambda: v.do('extra', more=2, timeout=20000)); leave(); v = open_start(); ok('och borttaget likaså', registry()[4] == '1' and visit() == '', registry()); leave()

if part == 'byte':
    make(); v = Vyre(exe, folder, here + '/ett', port=cdp); page(cdp, '/ett').close(); add(); until(lambda: registry()[2], 10); ident = registry()[2]; visit(); p = worker(ident); p.js('chrome.storage.local.set({x:"valvet"}).then(()=>1)'); p.close(); kept = lambda i=None: (lambda p: (p.js('chrome.storage.local.get("x").then(x=>String(x.x))'), p.close())[0])(worker(i or ident))
    def locked(slug, version): f = os.path.join(folder, 'tillagg', slug, version); os.makedirs(f, exist_ok=True); return open(f + r'\fast', 'w')
    make('2.0'); hold = locked('valv', '2.0'); before = registry(); add(); ok('ett byte som går fel säger till', 'kunde inte kopieras' in notice(), notice()); ok('och den gamla versionen är kvar', registry() == before and before[1] == '1.0', registry()); ok('den fungerar som förut', visit() == ident and kept() == 'valvet')
    ok('inget halvfärdigt ligger kvar', sorted(os.listdir(folder + r'\tillagg\valv')) == ['1.0', '2.0'], os.listdir(folder + r'\tillagg\valv')); hold.close(); add(); ok('nästa försök går bra', until(lambda: registry()[1] == '2.0' and registry()[7:] == ['1'], 8), registry()); ok('med det sparade kvar', visit() == ident and kept() == 'valvet')
    ok('och den gamla mappen är borta', until(lambda: os.listdir(folder + r'\tillagg\valv') == ['2.0'], 5), os.listdir(folder + r'\tillagg\valv')); add(); time.sleep(1.5); ok('samma version kan läggas till igen', visit() == ident and kept() == 'valvet' and os.listdir(folder + r'\tillagg\valv') == ['2.0'], os.listdir(folder + r'\tillagg\valv'))
    os.makedirs(home + r'\tillagg'); shutil.copytree(made, home + r'\tillagg\valv'); leave(); [os.remove(os.path.join(d, x)) for d, _, fs in os.walk(folder + r'\tillagg\valv') for x in fs]; write(id='')
    v = open_start(); ok('ett tillägg utan filer erbjuds från mappen bredvid', 'bredvid VYRE' in notice(), notice()); open(folder + r'\prov-svar.txt', 'w').write('ja'); v.do('extra', more=1000); ok('och lagas med det sparade kvar', visit() == ident and kept() == 'valvet', registry()); leave(); shutil.rmtree(home + r'\tillagg\valv')
    if not os.path.exists(beside): print('     CF Auth Pass ligger inte bredvid VYRE.exe, så det som VYRE uppdaterar själv provas inte')
    else:
        slug = 'cf-auth-pass'; shutil.copytree(beside, home + rf'\tillagg\{slug}'); v = open_start(); visit(); until(lambda: registry(slug)[2], 10); vault = registry(slug)[2]; newest = registry(slug)[1]; own = os.path.join(folder, 'tillagg', slug); k = [l.split('\t')[0] for l in read('tillagg.txt').split('\n')[1:]].index(slug)
        p = worker(vault); p.js('chrome.storage.local.set({x:"valvet"}).then(()=>1)'); p.close(); leave()
        def older():
            os.rename(os.path.join(own, newest), own + r'\0.0.1'); f = own + r'\0.0.1\manifest.json'; m = json.load(open(f, encoding='utf-8')); m['version'] = '0.0.1'; json.dump(m, open(f, 'w', encoding='utf-8'))
            t = read('tillagg.txt').replace(f'{slug}\t{newest}', f'{slug}\t0.0.1'); open(folder + r'\tillagg.txt', 'w', encoding='utf-8', newline='\n').write(t)
        older(); hold = locked(slug, newest); v = open_start(); ok('VYRE säger till när en egen uppdatering går fel', 'kunde inte uppdateras' in notice(), notice()); visit(); ok('den gamla fungerar och är på', registry(slug)[1] == '0.0.1' and registry(slug)[3] == '1' and kept(vault) == 'valvet', registry(slug)); leave(); hold.close()
        v = open_start(); ok('nästa start uppdaterar den', registry(slug)[1] == newest and not notice().startswith('CF'), [registry(slug), notice()]); visit(); ok('med valvet kvar', kept(vault) == 'valvet' and until(lambda: os.listdir(own) == [newest], 5), os.listdir(own))
        v.do('extra', more=k * 10 + 1); time.sleep(1); leave(); older(); v = open_start(); visit(); ok('en som är avstängd uppdateras utan att slås på', registry(slug)[1] == newest and registry(slug)[3] == '0', registry(slug)); v.do('extra', more=k * 10 + 1); time.sleep(1); visit(); ok('och har kvar sitt när den slås på', kept(vault) == 'valvet' and registry(slug)[3] == '1', registry(slug)); leave()
        [os.remove(os.path.join(d, x)) for d, _, fs in os.walk(own) for x in fs]; t = read('tillagg.txt').replace(vault, ''); open(folder + r'\tillagg.txt', 'w', encoding='utf-8', newline='\n').write(t)
        v = open_start(); ok('en halv uppdatering från en äldre VYRE lagas vid start', os.path.exists(os.path.join(own, newest, 'manifest.json')), registry(slug)); visit(); ok('även då med valvet kvar', registry(slug)[2] == vault and kept(vault) == 'valvet', registry(slug)); leave()
if part == 'adress':
    import http.server, threading
    ways = {}
    class Way(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            b = f'<title>{self.path[1:]}</title>{self.path}'.encode(); there = ways.get(self.path)
            self.send_response(302 if there else 200); there and self.send_header('Location', there); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Way); threading.Thread(target=s.serve_forever, daemon=True).start(); here = f'http://127.0.0.1:{s.server_port}'
    make(); m = json.load(open(made + r'\manifest.json')); m['permissions'] = ['storage', 'tabs']; m['web_accessible_resources'] = [{'resources': ['ute.html', 'ute.js'], 'matches': ['<all_urls>']}]; json.dump(m, open(made + r'\manifest.json', 'w'))
    for n in ('inne', 'ute', 'annan'): open(made + rf'\{n}.html', 'w').write(f'<!doctype html><title>{n}-titel</title>{n}<script src="{n}.js"></script>'); open(made + rf'\{n}.js', 'w').write("if(location.search.includes('byt'))history.pushState(1,'','/annan.html')")
    v = Vyre(exe, folder, here + '/ren', port=cdp); page(cdp, '/ren').close(); add(); until(lambda: registry()[2], 10); ident = registry()[2]; ext = f'chrome-extension://{ident}/'
    ways.update({'/inne': ext + 'inne.html?w=1', '/ute': ext + 'ute.html?w=2', '/byt': ext + 'ute.html?byt'})
    def tabs(): v.do('state'); return [l.split('\t')[1:] for l in read('state.txt').splitlines() if not l.startswith('window')]
    def traces(): return [n for n in ('flikar.txt', 'flikar.txt.gammal', 'flikar.txt.ny', 'historik.txt') if 'chrome-extension' in read(n)]
    runs = lambda: [x['url'] for x in targets() if x['type'] == 'page' and x['url'].startswith('chrome-extension') and not (lambda p: (p.js('location.href.startsWith("chrome-error")'), p.close())[0])(Page(x['webSocketDebuggerUrl']))]
    def again(): leave(); return Vyre(exe, folder, port=cdp)
    def clean():
        while count(v) > 1: v.do('close'); time.sleep(.4)
        v.go(here + '/ren'); until(lambda: tabs()[0][0] == here + '/ren', 5); time.sleep(.5)
    count = lambda v: sum(x[0] == 'flik' for x in v.places())
    for name, run in (('ett fönster till sin egen adress, som leder till en sluten sida', lambda p: p.js(f'void open("{here}/inne")', True)), ('ett fönster som leder till en öppen sida', lambda p: p.js(f'void open("{here}/ute")', True)),
                      ('sin egen flik dit', lambda p: p.js(f'setTimeout(()=>location.href="{here}/inne",50)')), ('fliken rakt till en öppen sida', lambda p: p.js(f'setTimeout(()=>location.href="{ext}ute.html?rakt",50)')), ('fliken till en öppen sida som byter adress', lambda p: p.js(f'setTimeout(()=>location.href="{here}/byt",50)'))):
        clean(); p = page(cdp, '/ren'); run(p); p.close(); time.sleep(1.5); ok(f'en webbsida tar {name}', 'chrome-extension' not in str(tabs()) and ident not in str(tabs()), tabs()); time.sleep(1.8); ok('inget sparas', not traces(), traces())
        v.do('close'); time.sleep(.5); v.do('reopen'); time.sleep(1.5); ok('inget öppnas när fliken öppnas igen', not runs() and not traces(), runs())
        v.do('new'); time.sleep(.3); v.do('free'); time.sleep(1); v.do('close'); time.sleep(1.5); ok('inte heller när den har lagts undan', not runs(), runs())
        v = again(); time.sleep(2); ok('och inte efter en omstart', not runs() and not traces(), runs())
    clean(); v.go(here + '/inne'); time.sleep(1.5); ok('inte heller när användaren öppnar en sida som leder dit', 'chrome-extension' not in str(tabs()), tabs())
    clean(); work = worker(ident); work.js('chrome.tabs.create({url:"inne.html?eget=1"}).then(()=>1)'); until(lambda: 'inne.html?eget=1' in str(tabs()), 5); time.sleep(.5); ok('tilläggets egen flik har sin adress och titel', tabs()[-1] == [ext + 'inne.html?eget=1', 'inne-titel'], tabs())
    p = page(cdp, 'inne.html?eget=1'); p.js('setTimeout(()=>location.href="annan.html?lank",50)'); p.close(); time.sleep(1); ok('den kan gå vidare till en annan av sina sidor', tabs()[-1][0] == ext + 'annan.html?lank', tabs())
    p = page(cdp, 'annan.html?lank'); p.js('setTimeout(()=>location.href="ute.html?egen",50)'); p.close(); time.sleep(1); ok('även till en som är öppen för webbsidor', tabs()[-1][0] == ext + 'ute.html?egen', tabs()); work.close(); v = again(); ok('fliken kommer tillbaka efter en omstart', until(lambda: any('ute.html?egen' in x for x in runs()), 8), runs())
    v.do('back'); time.sleep(1.2); v.do('back'); time.sleep(1.2); ok('med vägen dit', tabs()[-1][0] == ext + 'inne.html?eget=1' and any('eget=1' in x for x in runs()), tabs())
    clean(); work = worker(ident); work.js('chrome.tabs.create({url:"ute.html?egen=2"}).then(()=>1)'); until(lambda: 'ute.html?egen=2' in str(tabs()), 5); time.sleep(.5); v.go(here + '/borta'); until(lambda: tabs()[-1][0] == here + '/borta', 5); time.sleep(.5)
    v.do('back'); time.sleep(1.2); ok('bakåt till tilläggets öppna sida ger dess adress', tabs()[-1] == [ext + 'ute.html?egen=2', 'ute-titel'], tabs()); v.do('close'); time.sleep(.5); v.do('reopen'); time.sleep(1.5); ok('och den kommer tillbaka när fliken öppnas igen', tabs()[-1][0] == ext + 'ute.html?egen=2', tabs()); work.close()
    take = lambda part, name: work.js('chrome.tabs.query({}).then(t=>chrome.tabs.update(t.find(x=>x.url.endsWith("%s")).id,{url:"%s"})).then(()=>1)' % (part, name))
    clean(); work = worker(ident); take('/ren', 'inne.html?byt'); time.sleep(1.5); ok('tillägget tar webbsidans flik till sin sida, som byter adress', tabs()[-1][0] == ext + 'annan.html', tabs())
    v.do('new'); v.go(here + '/ny'); until(lambda: tabs()[-1][0] == here + '/ny', 5); p = page(cdp, '/ny'); p.js('1', True); p.call('Input.dispatchMouseEvent', type='mousePressed', x=5, y=5, button='left', clickCount=1); p.call('Input.dispatchMouseEvent', type='mouseReleased', x=5, y=5, button='left', clickCount=1); p.close()
    take('/ny', 'inne.html?upp'); time.sleep(1.5); ok('och till en som inte gör det', tabs()[-1] == [ext + 'inne.html?upp', 'inne-titel'], tabs())
    v.do('back'); time.sleep(1); ok('bakåt till webbsidan', tabs()[-1][0] == here + '/ny', tabs()); v.do('forward'); time.sleep(1); ok('och framåt igen', tabs()[-1][0] == ext + 'inne.html?upp', tabs())
    work.close(); v = again(); ok('även den kommer tillbaka', until(lambda: any(ext in x for x in runs()), 8), runs()); ok('stängs rent', leave() == 0)
print(f'{good} ok, {bad} fel'); [shutil.rmtree(x, ignore_errors=True) for x in (folder, home, made)]; sys.exit(bad > 0)
