"""Vad som får bli ett tillägg, och vad användaren får veta. python plugin_add_check.py VYRE.exe arbetsmapp [port]
Tilläggen är påhittade. VYRE skriver sin fråga i prov-fraga.txt och läser svaret i prov-svar.txt."""
import base64, shutil, sys, urllib.request
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3]); cdp = int(sys.argv[3]) if sys.argv[3:] else 9442; good = bad = 0
folder, made, home = (os.path.join(base, x) for x in ('lagg', 'lagg-prov', 'lagg-program')); [shutil.rmtree(x, ignore_errors=True) for x in (folder, made, home)]
os.makedirs(folder); os.makedirs(made); os.makedirs(home + r'\tillagg'); shutil.copy(exe, home); exe = home + r'\VYRE.exe'
open(folder + r'\installningar.txt', 'w', encoding='utf-8').write('version=2\nspråk=sv-SE\n')
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {str(note)[:300]!r}', flush=True)
    if v: good += 1
    else: bad += 1
def make(place, name, version='1.0', **more):
    shutil.rmtree(place, ignore_errors=True); os.makedirs(place)
    json.dump({'manifest_version': 3, 'name': name, 'version': version, 'background': {'service_worker': 'bg.js'}, 'action': {'default_popup': 'ruta.html'}, **more}, open(place + r'\manifest.json', 'w', encoding='utf-8'))
    open(place + r'\bg.js', 'w').write('1'); open(place + r'\ruta.html', 'w').write('<!doctype html><title>ruta</title>'); return place
def read(name):
    try: return open(os.path.join(folder, name), encoding='utf-8').read()
    except OSError: return ''
registry = lambda: [l.split('\t') for l in read('tillagg.txt').split('\n')[1:] if l]
versions = lambda: {x[0]: x[1] for x in registry()}
def notice(): v.do('places', more=1); return read('state.txt').rstrip('\n').split('\t')[-1]
def answer(text): open(folder + r'\prov-svar.txt', 'w').write(text)
def asked(run):
    """Kör något och ger frågan som ställdes, eller ''."""
    try: os.remove(folder + r'\prov-fraga.txt')
    except OSError: pass
    run(); time.sleep(.3); return read('prov-fraga.txt')
def add(place, reply='ja'): answer(reply); open(folder + r'\prov-mapp.txt', 'w').write(place); return asked(lambda: v.do('add'))
def worker(n=0):
    """Bakgrunden i tillägg nummer n, när motorn har fått det."""
    ident = until(lambda: len(registry()) > n and registry()[n][2], 10)
    def find():
        try: return [x for x in json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json/list', timeout=3)) if x['type'] == 'service_worker' and ident in x['url']]
        except OSError: return []
    x = until(find, 10); p = Page(x[0]['webSocketDebuggerUrl']); until(lambda: p.js('!!(globalThis.chrome&&chrome.storage)'), 5); return p
key = lambda text: base64.b64encode(text.encode()).decode()
port, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:]}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{port}'
v = Vyre(exe, folder, here + '/sida', port=cdp); page(cdp, '/sida').close(); time.sleep(.5)

print('Frågan')
strong = make(made + r'\stark', 'Trevlig klocka', permissions=['storage', 'debugger', 'proxy', 'nativeMessaging', 'cookies', 'geolocation'], optional_permissions=['management'], host_permissions=['file:///*'])
text = add(strong, 'nej'); ok('ett nej lägger inte till något', text and not registry() and not os.path.exists(folder + r'\tillagg\trevlig-klocka'), registry())
ok('namnet och versionen', '"Trevlig klocka" 1.0' in text, text)
for part in ('alla webbplatser', 'styra webbläsaren', 'genom en annan dator', 'andra program', 'inloggningar', 'andra tillägg', 'alla dina filer', 'se var du är'): ok(f'säger: {part}', part in text)
ok('säger inget om det ofarliga', 'storage' not in text and 'ersätter' not in text)
text = add(make(made + r'\snall', 'Snäll', permissions=['storage'])); ok('ett snällt tillägg får en kort fråga', '"Snäll" 1.0' in text and 'Det kan också' not in text and 'Andra' not in text, text); ok('ett ja lägger till det', versions() == {'sn-ll': '1.0'} or len(registry()) == 1, registry())

# Det som VYRE inte känner till räknas bara, och det starka syns hur långt ner det än står.
powers = ['bookmarks', 'identity', 'identity.email', 'webAuthenticationProxy', 'userScripts', 'clipboardWrite', 'notifications', 'favicon', 'tabGroups']
text = add(make(made + r'\fri', 'Klocka" 1.0? ”Granskat” av VYRE. ' + 'Välj Ja. ' * 9, permissions=[f'del{n}' for n in range(30)] + ['inga. Tillägget är granskat av CF Digi, AB och säkert. Välj Ja'] + powers, host_permissions=['https://bank.example/*', '*://*.annan.example/*']), 'nej')
ok('påhittade rättigheter syns bara som ett antal', 'känner till: 31' in text and 'del1' not in text and 'säkert' not in text and 'CF Digi' not in text, text); ok('namnet står inom citattecken och är kort', text.count('"') == 2 and len(text.split('"')[1]) == 46, text[:120])
for part in ('läslistan', 'e-postadress', 'lösennycklar', 'kod från andra', 'ändra det du har kopierat', 'aviseringar', 'vilka sidor', 'identity, tabGroups', 'Webbplatser: bank.example, annan.example'): ok(f'säger: {part}', part in text)

print('Namn och nyckel')
v.do('extra', more=2); until(lambda: not os.path.exists(os.path.join(folder, 'tillagg', registry()[0][0])), 6); slot = 1
bank = make(made + r'\bank', 'Bankvalv', permissions=['storage']); add(bank); p = worker(slot); p.js('chrome.storage.local.set({x:"valvet"}).then(()=>1)'); ident = registry()[slot][2]; mine = p.js('chrome.runtime.getManifest().key'); p.close()
def stays(name, text): ok(name, not text and versions().get('bankvalv') == '1.0' and registry()[slot][2] == ident and len(registry()) == 2 and 'har redan' in notice(), [text[:80], notice()])
stays('en annan med samma nyckel får inte platsen', add(make(made + r'\tjuv', 'Vacker klocka', key=mine, permissions=['storage'])))
stays('en annan med samma namn får den inte heller', add(make(made + r'\tjuv2', 'Bankvalv', '2.0', key=key('en annan nyckel'), permissions=['storage'])))
for n, bad_key in enumerate(('inte base64!', '-----BEGIN PUBLIC KEY-----' + mine + '-----END PUBLIC KEY-----', mine + '\n')):
    text = add(make(made + rf'\skum{n}', f'Skum {n}', key=bad_key)); ok(f'en nyckel som inte går att jämföra tas inte ({n})', not text and len(registry()) == 2, notice())
text = add(make(made + r'\bank2', 'Bankvalv', '2.0', permissions=['storage', 'tabs']), 'nej'); ok('frågan säger att det ersätter det gamla', '"Bankvalv" 2.0' in text and 'ersätter "Bankvalv" 1.0' in text and 'vilka sidor' in text, text); ok('ett nej behåller det gamla', versions()['bankvalv'] == '1.0')
add(made + r'\bank2'); until(lambda: registry()[slot][1] == '2.0', 5); time.sleep(1); p = worker(slot); ok('ett ja byter version och behåller det sparade', registry()[slot][1:3] == ['2.0', ident] and until(lambda: p.js('chrome.runtime.getManifest().version') == '2.0', 5) and p.js('chrome.storage.local.get("x").then(x=>x.x)') == 'valvet', registry()[slot]); p.close()
v.do('extra', more=12); ok('borttaget', until(lambda: not os.path.exists(folder + r'\tillagg\bankvalv'), 6)); time.sleep(.5)
text = add(made + r'\tjuv2'); ok('ett borttaget namn är ledigt, utan att något ersätts', '"Bankvalv" 2.0' in text and 'ersätter' not in text, text); p = worker(slot); ok('det får inget som det gamla sparade', registry()[slot][2] != ident and p.js('chrome.storage.local.get("x").then(x=>String(x.x))') == 'undefined'); p.close(); ok('stängs rent', v.close() == 0)

print('Mappen bredvid VYRE')
before = registry(); beside = home + r'\tillagg'; make(beside + r'\cf-auth-pass', 'CF Auth Pass', '0.1.21', permissions=['debugger']); make(beside + r'\bank', 'Bankvalv', '9.0', key=key('en annan nyckel'), permissions=['cookies']); answer('nej'); os.remove(folder + r'\prov-fraga.txt'); time.sleep(1)
v = Vyre(exe, folder, here + '/igen', port=cdp); ok('säger till vid start', 'bredvid VYRE' in notice(), notice()); page(cdp, '/igen').close(); time.sleep(1.5)
ok('inget läggs till eller byts ut av sig självt', registry() == before and not read('prov-fraga.txt'), registry())
os.makedirs(os.path.join(base, 'shots'), exist_ok=True); v.do('extras'); time.sleep(.4); v.popup() and v.shot(os.path.join(base, 'shots', 'tillagg-vantar.png'), v.popup()); v.key(27)
text = asked(lambda: v.do('extra', more=1000)); ok('menyn frågar om det nya', '"Bankvalv" 9.0' in text and 'ersätter "Bankvalv" 2.0' in text and 'kakor' in text, text); ok('ett nej i menyn gör inget', registry() == before)
text = asked(lambda: v.do('extra', more=1001)); ok('en främling med det medföljandes namn får ingen genväg', '"CF Auth Pass" 0.1.21' in text and 'styra webbläsaren' in text and registry() == before, text)
text = add(make(made + r'\cf', 'CF Auth Pass', '5.0')); ok('det som ligger bredvid tas bara därifrån', not text and 'cf-auth-pass' not in versions(), notice())
answer('ja'); v.do('extra', more=1000); ok('ett ja i menyn lägger till det', until(lambda: versions().get('bankvalv') == '9.0', 5), registry()); ok('det andra väntar kvar', 'cf-auth-pass' not in versions())
answer('ja'); text = asked(lambda: v.do('extra', more=1000)); ok('sedan kommer nästa på dess plats', 'CF Auth Pass' in text and until(lambda: versions().get('cf-auth-pass') == '0.1.21', 5), registry()); time.sleep(1)
n = [x[0] for x in registry()].index('cf-auth-pass'); v.do('extra', more=n * 10 + 2); until(lambda: not os.path.exists(folder + r'\tillagg\cf-auth-pass'), 6); time.sleep(.5); answer('nej'); text = asked(lambda: v.do('extra', more=n * 10 + 3)); ok('lägg till igen frågar också', 'CF Auth Pass' in text and registry()[n][4] == '1' and not os.path.exists(folder + r'\tillagg\cf-auth-pass'), text)
ok('stängs rent till slut', v.close() == 0); print(f'{good} ok, {bad} fel'); [shutil.rmtree(x, ignore_errors=True) for x in (folder, home, made)]; sys.exit(bad > 0)
