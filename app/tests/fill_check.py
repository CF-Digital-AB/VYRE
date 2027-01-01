"""Lösenordsförslag i ett inloggningsfält. python fill_check.py VYRE.exe arbetsmapp utan|last|olast
utan: inget valv finns. last: valvet är låst. olast: valvet är upplåst och ska vara det även när rutan och alla sidor är stängda.
Valvet är påhittat. Sidan ligger på den egna datorn."""
import re, shutil, sys, urllib.request
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'fyll-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder); shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True)
cdp = {'utan': 9491, 'last': 9492, 'olast': 9493}[part]; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
def targets(): return json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json', timeout=3))
def target(text, wait=12):
    x = until(lambda: next((x for x in targets() if x['type'] == 'page' and text in x['url']), None), wait); assert x, text + ' saknas'; return Page(x['webSocketDebuggerUrl'])
def send(p, **m): return str(p.js('chrome.runtime.sendMessage(%s).then(r=>JSON.stringify(r)).catch(e=>"FEL "+e)' % json.dumps(m), timeout=20))
def open_box():
    if not v.box(): time.sleep(.5); v.hit('tillagg')
    p = target('vyre=ruta'); until(lambda: p.js('document.querySelector("#root")?.childElementCount>0')); return p
def shut_box(): v.hit('tillagg'); return until(lambda: not v.box(), 3)
def visit():
    v.go(h + 'login'); q = target('/login'); q.call('Emulation.setFocusEmulationEnabled', enabled=True); until(lambda: q.js('document.readyState=="complete"')); time.sleep(.6); q.js('document.activeElement.blur(),document.querySelector("#a").focus()'); return q
if part == 'olast' and not at_desk():
    print('Kan inte provas nu: datorn är låst eller visar skärmsläckaren, och då låser sig valvet som det ska.'); sys.exit(3)
port, seen = server(lambda p: None if p == '/favicon.ico' else '<title>Logga in</title><body style="margin:40px"><form><input id=a name=username autocomplete=username style="width:300px;height:40px"><input id=b type=password name=p autocomplete=current-password></form>'); h = f'http://127.0.0.1:{port}/'
v = Vyre(exe, folder, port=cdp); p = open_box(); ok('tillägget är 0.1.16 eller nyare', tuple(map(int, p.js('chrome.runtime.getManifest().version').split('.'))) >= (0, 1, 16))
if part != 'utan':
    ok('valvet skapas', '"ok":true' in send(p, type='CREATE_VAULT', passphrase='prov-prov-123', fastParams=True)); ok('inloggningen sparas', '"ok":true' in send(p, type='SAVE_ENTRY', entry=dict(entry_type='login', name='Prov', username='prov@example.test', password='hemligt-prov', urls=[h[:-1]], notes='')))
send(p, type='SET_PREFERENCES', patch={'allow_localhost_http_autofill': True})
if part == 'last': send(p, type='LOCK')
ok('rutan stängs', shut_box())
if part == 'olast':
    time.sleep(2); p = open_box(); ok('valvet är upplåst trots att ingen sida är öppen', '"unlocked":true' in send(p, type='GET_STATUS')); shut_box()
    visit(); v.do('close'); time.sleep(2); p = open_box(); ok('och efter att sista sidan har stängts', '"unlocked":true' in send(p, type='GET_STATUS')); shut_box()
q = visit(); time.sleep(.8); v.shot(os.path.join(shots, f'fyll-{part}-1.png')); time.sleep(2); v.shot(os.path.join(shots, f'fyll-{part}-2.png')); r = json.loads(q.js('JSON.stringify(document.querySelector("#a").getBoundingClientRect())'))
from PIL import Image
one, two = (Image.open(os.path.join(shots, f'fyll-{part}-{i}.png')).convert('RGB') for i in (1, 2)); s = v.places(); top = next(x for k, x in s.items() if k[0] == 'sida'); area = (int(top[0] + r['left'] + 10), int(top[1] + r['bottom'] + 12), int(top[0] + r['left'] + 290), int(top[1] + r['bottom'] + 90))
dark = lambda i: sum(i.crop(area).convert("L").histogram()[:50])
ok('förslaget syns', dark(one) > 1500, str(dark(one))); ok('och ligger kvar efter två sekunder', dark(two) > 1500, str(dark(two)))
for t in ('mousePressed', 'mouseReleased'): q.call('Input.dispatchMouseEvent', type=t, x=r['left'] + 60, y=r['bottom'] + 64, button='left', clickCount=1)
if part == 'olast': ok('ett klick fyller i namn och lösenord', until(lambda: q.js('document.querySelector("#a").value+"|"+document.querySelector("#b").value') == 'prov@example.test|hemligt-prov', 4)); ok('utan att rutan öppnas', not v.box())
else:
    ok('ett klick öppnar CF-AUTH-PASS', until(v.box, 5)); time.sleep(1.5); ok('rutan ligger kvar', bool(v.box())); p = target('vyre=ruta'); text = p.js('document.body.innerText'); ok('och visar rätt sak', bool(re.search('Skapa|Create', text) if part == 'utan' else re.search('Lås upp|Unlock', text)), text[:70].replace('\n', ' ')); ok('inget är ifyllt', q.js('document.querySelector("#a").value+document.querySelector("#b").value') == '')
if part == 'last': send(p, type='UNLOCK_PASSPHRASE', passphrase='prov-prov-123'); shut_box(); q.js('document.activeElement.blur(),document.querySelector("#a").focus()'); time.sleep(1); [q.call('Input.dispatchMouseEvent', type=t, x=r['left'] + 60, y=r['bottom'] + 64, button='left', clickCount=1) for t in ('mousePressed', 'mouseReleased')]; ok('efter upplåsning fylls inloggningen i', until(lambda: q.js('document.querySelector("#b").value') == 'hemligt-prov', 4))
ok('stängs utan fel', v.close() == 0); print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
