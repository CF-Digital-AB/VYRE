"""Tillägg: er authenticator i VYRE. python extension_check.py VYRE.exe arbetsmapp ruta|data
Valvet är påhittat och ligger i en egen testprofil. Mappen tillagg ska ligga bredvid VYRE.exe."""
import shutil, sys, urllib.request
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'ext-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder)
shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True); cdp = 9446 if part == "ruta" else 9448; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
form = '<title>Logga in</title><form><input name=username autocomplete=username><input type=password name=password autocomplete=current-password><button>Logga in</button></form>'
port, seen = server(lambda p: None if p == '/favicon.ico' else form if p.startswith('/login') else f'<title>{p[1:]}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{port}'
def targets():
    try: return json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json/list', timeout=3))
    except OSError: return []
def target(kind, part, wait=10):
    x = until(lambda: [x for x in targets() if x['type'] == kind and part in x['url']], wait)
    assert x, f'{kind} {part} saknas: ' + str([(t['type'], t['url'][:80]) for t in targets()]); return Page(x[0]['webSocketDebuggerUrl'])
def registry():
    try: return [l.split('\t') for l in open(os.path.join(folder, 'tillagg.txt'), encoding='utf-8').read().split('\n')[1:] if l]
    except OSError: return []
def send(p, **m): return p.js(f'chrome.runtime.sendMessage({json.dumps(m)}).then(r=>JSON.stringify(r)).catch(e=>"fel: "+e)', timeout=20)
def open_box(v):
    if not v.box(): time.sleep(.5); v.hit('tillagg')
    return target('page', 'vyre=ruta')
def finish():
    print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
def visit(v, q, url, html):
    """Öppnar en påhittad https-sida. Svaret kommer härifrån, så inget skickas ut."""
    import base64
    q.call('Fetch.enable', patterns=[{'urlPattern': url.split('/login')[0] + '/*'}]); v.go(url)
    while True:
        m = next((x for x in q.events if x.get('method') == 'Fetch.requestPaused'), None) or q.receive()
        if m in q.events: q.events.remove(m)
        if m.get('method') != 'Fetch.requestPaused': continue
        ours = '/login' in m['params']['request']['url']
        q.n += 1; d = q.call('Fetch.fulfillRequest', requestId=m['params']['requestId'], responseCode=200 if ours else 404, responseHeaders=[{'name': 'Content-Type', 'value': 'text/html; charset=utf-8'}], body=base64.b64encode(html.encode()).decode())
        if ours: return until(lambda: q.js('document.readyState') == 'complete')
phrase, web = 'prov-' + os.urandom(6).hex(), 'https://konto.example.test'
v = Vyre(exe, folder, port=cdp)
if part == 'ruta':
    ok('knappen finns på startsidan', ('tillagg', 0) in v.places()); r = registry(); ok('tillägget är kopierat till profilen', r and r[0][0] == 'cf-auth-pass', str(r))
    began = time.perf_counter(); v.hit('tillagg'); p = target('page', 'popup.html?vyre=ruta'); ok('rutan öppnas innan någon sida är laddad', bool(v.box()), f'{time.perf_counter()-began:.2f} s')
    ok('tillägget har fått sitt namn', registry()[0][2] and len(registry()[0][2]) == 32, registry()[0][2]); time.sleep(1); v.shot(shots + r'\tillagg-start.png', v.box()); v.shot(shots + r'\tillagg-fonster.png')
    ok('startsidan räknas inte som en flik', p.js('chrome.tabs.query({active:true,currentWindow:true}).then(x=>x.length)') == 0); v.hit('tillagg'); ok('knappen stänger rutan', until(lambda: not v.box(), 3))
    v.go(here + '/tom'); q = page(cdp, '/tom'); visit(v, q, web + '/login', form); time.sleep(.6)
    began = time.perf_counter(); p = open_box(v); until(lambda: p.js('document.querySelector("#root")?.childElementCount>0')); ok('rutan öppnas igen', bool(v.box()), f'{time.perf_counter()-began:.2f} s')
    t = json.loads(p.js('chrome.tabs.query({active:true,currentWindow:true}).then(JSON.stringify)')); ok('rutan ser rätt flik', len(t) == 1 and t[0].get('url', '') == web + '/login', str([x.get('url') for x in t]))
    ok('valvet skapas', '"ok":true' in str(send(p, type='CREATE_VAULT', passphrase=phrase, fastParams=True)))
    entry = json.loads(send(p, type='SAVE_ENTRY', entry=dict(entry_type='login', name='Prov', username='prov@example.test', password='hemligt-prov', urls=[web + '/login'], notes='')))['data']
    a = str(send(p, type='AUTOFILL_ACTIVE_TAB', entryId=entry['id'], expectedOrigin=web)); ok('inloggningen fylls i', until(lambda: q.js('[...document.querySelectorAll("input")].map(x=>x.value).join("|")') == 'prov@example.test|hemligt-prov', 4), a[:160])
    v.hit('tillagg'); until(lambda: not v.box(), 3); p = open_box(v); until(lambda: 'Prov' in p.js('document.body.innerText'), 5); ok('rutan visar inloggningen', 'Prov' in p.js('document.body.innerText')); time.sleep(.5); v.shot(shots + r'\tillagg-valv.png', v.box()); v.shot(shots + r'\tillagg-sida.png'); v.hit('tillagg'); until(lambda: not v.box(), 3)
    s = target('service_worker', 'vyre-worker.js'); ok('hjälpen körs i bakgrunden', s.js('!!globalThis.__vyreHelp')); s.js('chrome.action.openPopup()'); ok('tillägget kan öppna sin ruta själv', until(v.box, 5)); time.sleep(.5); v.hit('tillagg')
    open_box(v); u.SendMessageW(w.HANDLE(v.hwnd), 6, 1, 0); ok('rutan stängs när fönstret bakom används', not v.box()); v.hit('tillagg'); ok('samma klick öppnar den inte igen', not v.box())
    n = len([x for x in v.places() if x[0] == 'flik']); s.js('chrome.tabs.create({url:chrome.runtime.getURL("popup.html?view=full")}).then(()=>1)'); full = target('page', 'view=full'); ok('hela valvet öppnas i en flik', until(lambda: len([x for x in v.places() if x[0] == 'flik']) == n + 1, 4))
    until(lambda: full.js('document.querySelector("#root")?.childElementCount>0')); time.sleep(.8); v.shot(shots + r'\tillagg-flik.png'); ok('stängs rent', v.close() == 0); finish()
idb = 'new Promise(r=>{const d=indexedDB.open("sida",1);d.onupgradeneeded=()=>d.result.createObjectStore("s");d.onsuccess=()=>{d.result.close();r(1)}})'
v.go(here + '/a'); q = page(cdp, '/a'); p = open_box(v); until(lambda: p.js('document.querySelector("#root")?.childElementCount>0')); send(p, type='CREATE_VAULT', passphrase=phrase, fastParams=True); send(p, type='SAVE_ENTRY', entry=dict(entry_type='login', name='Prov', username='prov@example.test', password='hemligt-prov', urls=[web], notes='')); v.hit('tillagg')
q.js(f'document.cookie="a=1;max-age=9999";localStorage.x=1;{idb}'); q.js(f'new Promise(r=>{{const f=document.createElement("iframe");f.src="http://localhost:{port}/ram";f.onload=r;document.body.append(f)}}).then(()=>1)'); fr = target('iframe', '/ram', 4) if [x for x in targets() if '/ram' in x['url']] else None
if fr: fr.js(idb)
v.do('wipe'); time.sleep(3)
ok('rensning tar kakorna', q.js('document.cookie') == '', q.js('document.cookie')); left = q.js('indexedDB.databases().then(x=>x.length+" databaser, "+localStorage.length+" lokala")'); ok('rensning tar sidans egen lagring', left == '0 databaser, 0 lokala', left)
if fr: left = fr.js('indexedDB.databases().then(x=>x.length)'); ok('rensning tar inbäddade sidors lagring', left == 0, str(left))
p = open_box(v); send(p, type='UNLOCK_PASSPHRASE', passphrase=phrase); l = send(p, type='LIST_ENTRIES'); ok('valvet finns kvar efter rensning', 'Prov' in str(l), str(l)[:90]); ok('stängs rent', v.close() == 0)
new = os.path.join(base, 'ny-version'); shutil.rmtree(new, ignore_errors=True); os.makedirs(new); shutil.copy(exe, new); shutil.copytree(os.path.join(os.path.dirname(exe), 'tillagg'), new + r'\tillagg'); m = new + r'\tillagg\cf-auth-pass\manifest.json'; t = json.load(open(m, encoding='utf-8')); t['version'] = '9.0.0'; json.dump(t, open(m, 'w', encoding='utf-8')); before = registry()[0]
v = Vyre(os.path.join(new, 'VYRE.exe'), folder, port=cdp); time.sleep(1); ok('en version som inte är granskad väntar på ett ja', registry()[0] == before); answer = os.path.join(folder, 'prov-svar.txt')
open(answer, 'w').write('nej'); v.do('extra', more=1000); time.sleep(.5); ok('ett nej behåller den gamla', registry()[0] == before); os.remove(answer); v.do('extra', more=1000); until(lambda: registry()[0][1] == '9.0.0', 5); time.sleep(1)
p = open_box(v); ok('en ny version tar över', until(lambda: p.js('globalThis.chrome?.runtime?.getManifest?.().version') == '9.0.0', 8) and registry()[0][2] == before[2], str(registry()[0][:3])); send(p, type='UNLOCK_PASSPHRASE', passphrase=phrase); ok('valvet finns kvar efter uppdatering', 'Prov' in str(send(p, type='LIST_ENTRIES')))
ok('den gamla versionen är borta', os.listdir(os.path.join(folder, 'tillagg', 'cf-auth-pass')) == ['9.0.0']); v.close()
v = Vyre(exe, folder, port=cdp); p = open_box(v); u_ = send(p, type='UNLOCK_PASSPHRASE', passphrase=phrase); l = send(p, type='LIST_ENTRIES'); ok('valvet finns kvar efter omstart', 'Prov' in str(l) and registry()[0][1] == '9.0.0', str(u_)[:80]); v.hit('tillagg')
v.do('extra', more=1); time.sleep(1); ok('av: knappen försvinner', ('tillagg', 0) not in v.places()); ok('av: bakgrunden är stoppad', until(lambda: not [x for x in targets() if x['type'] == 'service_worker' and 'vyre-worker' in x['url']], 5)); v.shot(shots + r'\tillagg-meny.png', v.popup())
v.do('extra', more=1); time.sleep(1); p = open_box(v); send(p, type='UNLOCK_PASSPHRASE', passphrase=phrase); ok('på igen: valvet finns kvar', 'Prov' in str(send(p, type='LIST_ENTRIES'))); v.hit('tillagg')
x = Vyre(exe, folder, port=0, private=True); ok('inget tillägg i privat fönster', ('tillagg', 0) not in x.places()); x.shot(shots + r'\privat.png'); x.close()
v.do('extra', more=2); ok('borttaget: mappen är borta', until(lambda: not os.path.exists(os.path.join(folder, 'tillagg', 'cf-auth-pass')), 6)); ok('borttaget: knappen är borta', ('tillagg', 0) not in v.places()); v.close()
v = Vyre(exe, folder, port=cdp); ok('kommer inte tillbaka av sig självt', ('tillagg', 0) not in v.places())
own = os.path.join(base, 'eget-tillagg'); shutil.rmtree(own, ignore_errors=True); os.makedirs(own); open(own + r'\manifest.json', 'w').write('{"manifest_version":3,"name":"Mitt prov","version":"1.0","action":{"default_popup":"p.html"},"permissions":["tabs"]}'); open(own + r'\p.html', 'w').write('<!doctype html><body style="margin:0"><div style="width:260px;height:180px;background:#cde">Hej</div>')
open(os.path.join(folder, 'prov-mapp.txt'), 'w').write(own); v.do('add'); time.sleep(.5); ok('ett eget tillägg läggs till från en mapp', ('tillagg', 1) in v.places()); v.hit('tillagg', 1); p = target('page', 'p.html'); r = w.RECT(); until(lambda: u.GetWindowRect(w.HANDLE(v.box()), ctypes.byref(r)) and r.right - r.left == 260, 4); ok('rutan får tilläggets storlek', (r.right - r.left, r.bottom - r.top) == (260, 180), str((r.right - r.left, r.bottom - r.top))); v.shot(shots + r'\tillagg-eget.png', v.box()); v.hit('tillagg', 1)
v.do('extra', more=3); time.sleep(.5); p = open_box(v); s_ = str(send(p, type='LIST_ENTRIES')); ok('tillagt igen med tomt valv', 'Prov' not in s_, s_[:80])
ok('stängs rent till slut', v.close() == 0); finish()
