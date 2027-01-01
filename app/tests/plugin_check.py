"""Bara tillägget självt öppnar sina sidor. python plugin_check.py VYRE.exe arbetsmapp [port]
Tillägget är påhittat och läggs till från en mapp. Det öppnar alla sina filer för webbsidor, som många gör."""
import shutil, sys, urllib.request
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3]); cdp = int(sys.argv[3]) if sys.argv[3:] else 9444; good = bad = 0
folder, own_files = os.path.join(base, 'plugin'), os.path.join(base, 'plugin-prov'); [shutil.rmtree(x, ignore_errors=True) for x in (folder, own_files)]; os.makedirs(folder); os.makedirs(own_files + r'\js')
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {str(note)[:200]}', flush=True)
    if v: good += 1
    else: bad += 1
manifest = {'manifest_version': 3, 'name': 'Prov', 'version': '1.0', 'action': {'default_popup': 'ruta.html'}, 'background': {'service_worker': 'js/bg.js'}, 'permissions': ['tabs', 'storage'], 'options_ui': {'page': 'val.html', 'open_in_tab': True},
            'web_accessible_resources': [{'resources': ['*'], 'matches': ['<all_urls>']}], 'content_scripts': [{'matches': ['http://127.0.0.1/*'], 'js': ['cs.js'], 'run_at': 'document_start'}],
            'content_security_policy': {'extension_pages': "script-src 'self'; connect-src https://a.example.test"}}
json.dump(manifest, open(own_files + r'\manifest.json', 'w'))
open(own_files + r'\js\bg.js', 'w').write("chrome.runtime.onMessage.addListener((m,s,r)=>{(m==='ruta'?chrome.action.openPopup():chrome.tabs.create({url:chrome.runtime.getURL('sida.html?av='+m)})).then(()=>r(1));return true});chrome.runtime.onInstalled.addListener(()=>chrome.tabs.create({url:'sida.html?av=start'}))")
open(own_files + r'\cs.js', 'w').write("document.documentElement.dataset.id=chrome.runtime.id;addEventListener('prov',e=>chrome.runtime.sendMessage(e.detail))")
for n in ('ruta', 'sida', 'val', 'ram'): open(own_files + rf'\{n}.html', 'w').write(f'<!doctype html><title>{n}</title><body style="margin:0"><div style="width:260px;height:180px">{n}</div>')
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:]}</title><h1>{p}</h1>'); here, there = f'http://127.0.0.1:{port}', f'http://localhost:{port}'
def targets():
    try: return json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json/list', timeout=3))
    except OSError: return []
def target(part, wait=10):
    x = until(lambda: [x for x in targets() if part in x['url']], wait); assert x, f'{part} saknas: ' + str([(t['type'], t['url'][:80]) for t in targets()]); return Page(x[0]['webSocketDebuggerUrl'])
count = lambda: sum(x[0] == 'flik' for x in v.places())
addresses = lambda: [x['url'] for x in targets() if x['type'] == 'page']
def refused(name, p, js, hand=False):
    n = count(); r = p.js(js, hand); time.sleep(.7); ok(name, count() == n and not v.box() and not [x for x in addresses() if 'av=webb' in x], r)
def opened(name, p, js, part, hand=False):
    """Fliken öppnas en gång, och hemligheten syns inte i adressen. Sedan stängs den."""
    n = count(); fire = f'void {js}' if hand else f'void Promise.resolve({js}).catch(()=>0)'
    p.js(fire, hand); until(lambda: count() == n + 1, 5); until(lambda: any(part in x for x in addresses()), 5); time.sleep(.3); mine = [x for x in addresses() if part in x]
    ok(name, count() == n + 1 and len(mine) == 1 and mine[0].endswith(part), mine)
    if count() > n: v.do('close'); until(lambda: count() == n, 3); time.sleep(.3)
key_file = lambda: next((os.path.join(d, f) for d, _, fs in os.walk(os.path.join(folder, 'tillagg', 'prov')) for f in fs if f == 'vyre-nyckel.txt'), '')
def key():
    try: return open(key_file()).read()
    except OSError: return ''

v = Vyre(exe, folder, here + '/sida', port=cdp); page(cdp, '/sida').close(); time.sleep(.5)
open(os.path.join(folder, 'prov-mapp.txt'), 'w').write(own_files); v.do('add'); ok('tillägget får visa en sida när det läggs till', until(lambda: [x for x in addresses() if x.endswith('av=start')], 8), addresses())
while count() > 1: v.do('switch', 1); v.do('close'); time.sleep(.4)
v.do('reload'); time.sleep(1); q = page(cdp, '/sida'); ident = until(lambda: q.js('document.documentElement?.dataset.id'), 5); own = f'chrome-extension://{ident}/'; work = target(ident + '/js/vyre-worker.js')
ok('hemligheten är slumpad', len(key()) == 64 and set(key()) <= set('0123456789abcdef') and len(set(key())) > 6)

print('En webbsida')
refused('kan inte öppna tilläggets sida', q, f'String(window.open("{own}sida.html?av=webb"))')
refused('kan inte det efter ett klick heller', q, f'String(window.open("{own}sida.html?av=webb"))', True)
refused('kan inte öppna rutan', q, f'String(window.open("{own}?vyre=oppna"))', True)
refused('kan inte gissa', q, f'String(window.open("{own}sida.html?av=webb#vyre-nyckel={"0" * 64}"))', True)
refused('kan inte lämna den tom', q, f'String(window.open("{own}sida.html?av=webb#vyre-nyckel="))', True)
refused('kan inte ta en länk', q, f'(()=>{{const a=document.createElement("a");a.href="{own}sida.html?av=webb";a.target="_blank";document.body.append(a);a.click()}})()', True)
refused('kan inte ta ett formulär', q, f'(()=>{{const a=document.createElement("form");a.action="{own}sida.html";a.target="_blank";a.innerHTML="<input name=av value=webb>";document.body.append(a);a.submit()}})()', True)
for kind in ('extension', 'edge-extension'):
    # Motorn öppnar en tom sida för sådana adresser. Tilläggets får det inte bli.
    q.js(f'try{{window.open("{own.replace("chrome-extension", kind)}sida.html?av=webb")}}catch(e){{}};1', True); time.sleep(.7); ok(f'kommer inte in med {kind}:', not [x for x in addresses() if ident in x])
    while count() > 1: v.do('switch', 1); v.do('close'); time.sleep(.4)
q.js(f'new Promise(r=>{{const f=document.createElement("iframe");f.src="{there}/ram";f.onload=()=>r(1);document.body.append(f)}})'); f = target(there + '/ram')
refused('kan inte göra det från en annan webbplats ram', f, f'for(let i=0;i<5;i++)window.open("{own}sida.html?av=webb"+i)', True)
f.js(f'void top.postMessage(1,"*")')
read = 'fetch(%r).then(r=>r.text()).catch(e=>"nej")'
ok('kan läsa det som tillägget har öppnat', 'ram' in q.js(read % (own + 'ram.html')))
for n in ('vyre-nyckel.txt', 'VYRE-NYCKEL.TXT', 'vyre-nyckel%2etxt', '/vyre-nyckel.txt', 'js/../vyre-nyckel.txt', 'vyre-nyckel.txt?a', 'VYRE-N~1.TXT'):
    ok(f'kan inte läsa {n}', key() and key() not in q.js(read % (own + n)))
texts = [q.js(read % (own + n)) for n in ('manifest.json', 'js/vyre-worker.js', 'js/vyre-help.js', 'js/bg.js')]; ok('hittar inte hemligheten i de andra filerna', key() and not any(key() in t for t in texts), [len(t) for t in texts])
r = q.js(f'new Promise(r=>{{const f=document.createElement("iframe");f.src="{own}vyre-nyckel.txt";f.onload=()=>{{let t="";try{{t=f.contentDocument.body.innerText}}catch(e){{t=String(e).slice(0,40)}}r(t)}};document.body.append(f)}})'); ok('kan inte visa filen i en ram', not [x for x in targets() if 'vyre-nyckel.txt' in x['url'] and key() in str(Page(x['webSocketDebuggerUrl']).js('document.body.innerText'))], r)
ok('når inte tillägget med meddelanden', q.js(f'(()=>{{try{{return typeof chrome.runtime.sendMessage}}catch(e){{return "saknas"}}}})()') != 'function')

print('Tillägget')
ask = lambda m: f'dispatchEvent(new CustomEvent("prov",{{detail:{m!r}}}))'
opened('öppnar sin sida från en knapp i webbsidan', q, ask('knapp'), 'av=knapp')
q.js(ask('ruta')); ok('öppnar sin ruta från en knapp i webbsidan', until(v.box, 5)); time.sleep(.6); v.hit('tillagg'); until(lambda: not v.box(), 3); time.sleep(.4)
opened('öppnar en sida från bakgrunden', work, 'chrome.tabs.create({url:"sida.html?av=arb"})', 'av=arb')
opened('behåller resten av adressen', work, 'chrome.tabs.create({url:chrome.runtime.getURL("sida.html?a=1&av=arb2#del")})', 'av=arb2#del')
opened('öppnar ett fönster som en flik', work, 'chrome.windows.create({url:"sida.html?av=fonster"})', 'av=fonster')
opened('öppnar sina inställningar i VYRE', work, 'chrome.runtime.openOptionsPage()', '/val.html')
opened('öppnar en webbsida', work, f'chrome.tabs.create({{url:"{here}/annan"}})', '/annan')
work.js('chrome.tabs.create({url:"sida.html?av=flik"}).then(()=>1)'); p = target('av=flik'); time.sleep(.5)
ok('ser inte hemligheten i sin adress', p.js('location.href+document.referrer+performance.getEntries().map(x=>x.name)').count('vyre-nyckel') == 0 and p.js('window.opener===null'))
opened('öppnar en flik från en flik', p, 'chrome.tabs.create({url:"sida.html?av=flik2"})', 'av=flik2')
page_tab = next(t['id'] for t in json.loads(p.js('chrome.tabs.query({}).then(JSON.stringify)')) if t['url'].endswith('/sida'))
opened('öppnar en flik åt webbsidan', p, f'chrome.tabs.create({{url:"sida.html?av=flik4",openerTabId:{page_tab}}})', 'av=flik4')
opened('öppnar en länk i en ny flik', p, 'window.open("sida.html?av=flik3")', 'av=flik3', True)
p.js('chrome.action.openPopup().then(()=>1)'); ok('öppnar rutan från en flik', until(v.box, 5)); time.sleep(.6); v.hit('tillagg'); until(lambda: not v.box(), 3)
v.do('switch', 0); time.sleep(.4); v.hit('tillagg'); r = target('vyre=ruta'); time.sleep(.6); opened('öppnar en flik från rutan', r, 'chrome.tabs.create({url:"sida.html?av=ruta"})', 'av=ruta')
v.do('switch', 0); time.sleep(.4); v.hit('tillagg'); r = target('vyre=ruta'); time.sleep(.6); opened('öppnar en flik åt webbsidan från rutan', r, f'chrome.tabs.create({{url:"sida.html?av=ruta2",openerTabId:{page_tab}}})', 'av=ruta2')
v.do('switch', 0); time.sleep(.4); q.js(f'new Promise(r=>{{const f=document.createElement("iframe");f.src="{own}ram.html";f.onload=()=>r(1);document.body.append(f)}})'); f = target('ram.html')
opened('öppnar en flik från sin ram i webbsidan', f, 'chrome.tabs.create({url:"sida.html?av=ram"})', 'av=ram')
v.do('switch', 0); time.sleep(.4); alone = count()
for ms in (0, 30, 70, 100, 130, 30, 70):
    # Rutan stängs medan den startar, och öppnas igen på en gång.
    if v.process.poll() is not None: break
    for _ in range(4): v.hit('tillagg'); time.sleep(ms / 1000)
    time.sleep(.3)
    if not v.box(): v.hit('tillagg')
    ok(f'rutan fungerar när den har stängts efter {ms} ms', v.process.poll() is None and until(v.box, 5) and until(lambda: target('vyre=ruta').js('document.readyState==="complete"&&!!chrome.runtime.id'), 5), v.process.poll()); v.hit('tillagg'); time.sleep(.2); v.box() and v.hit('tillagg'); until(lambda: not v.box(), 3)
ok('och inga rutor blir kvar', until(lambda: not [x for x in targets() if 'vyre=ruta' in x['url']], 10) and count() == alone)
first = key(); time.sleep(2.5); ok('stängs rent', v.close() == 0); time.sleep(1.5)
def holds(path):
    try: return first.encode() in open(path, 'rb').read() or first.encode('utf-16-le') in open(path, 'rb').read()
    except OSError: return False
where = [os.path.relpath(os.path.join(d, f), folder) for d, _, fs in os.walk(folder) for f in fs if holds(os.path.join(d, f))]; ok('hemligheten finns bara i tilläggets egen fil', len(where) == 1 and where[0].endswith('vyre-nyckel.txt'), where)

print('En profil från en äldre VYRE')
os.remove(key_file()) if key_file() else None; helper = [os.path.join(d, x) for d, _, fs in os.walk(os.path.join(folder, 'tillagg', 'prov')) for x in fs if x == 'vyre-help.js'][0]
open(helper, 'w').write('globalThis.__gammal=1;'); time.sleep(1)
v = Vyre(exe, folder, here + '/igen', port=cdp); page(cdp, '/igen').close(); work = target(ident + '/js/vyre-worker.js'); until(lambda: work.js('!!globalThis.__vyreHelp'), 5)
ok('får den nya hjälpen', 'vyre-nyckel' in open(helper).read() and work.js('!!globalThis.__vyreHelp&&!globalThis.__gammal'), work.js('String([globalThis.__vyreHelp,globalThis.__gammal])')); ok('får en ny hemlighet', len(key()) == 64 and key() != first)
# En sida som var öppen när tillägget lästes in på nytt har kvar det gamla.
v.go(here + '/efter'); q = page(cdp, '/efter'); until(lambda: q.js('document.documentElement?.dataset.id'), 5); opened('knappen i webbsidan fungerar', q, ask('knapp2'), 'av=knapp2'); refused('webbsidan stoppas', q, f'String(window.open("{own}sida.html?av=webb"))', True)
ok('stängs rent till slut', v.close() == 0); print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
