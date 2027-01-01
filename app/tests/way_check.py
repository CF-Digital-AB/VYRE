"""En adress på väg: den som användaren avstår från glöms, och den som laddas finns kvar när VYRE stängs. python way_check.py VYRE.exe arbetsmapp [adress|fonster|vidare]"""
import http.server, shutil, sys, threading
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3]); folder = os.path.join(base, 'vag'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); cdp = 9485; part = sys.argv[3] if sys.argv[3:] else ''; good = bad = 0; stop = threading.Event(); asked = []
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note if not v else ""}', flush=True)
    if v: good += 1
    else: bad += 1

class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(self.path)
        if self.path.startswith('/hang'): stop.wait(40); return
        if self.path.startswith('/flyttad'): self.send_response(302); self.send_header('Location', there + self.path.replace('flyttad', 'hang-ny')); self.send_header('Content-Length', '0'); self.end_headers(); return
        body = (f'<title>Sidan {self.path}</title><body>äkta' + ('<img src=/hang-bild>' if self.path == '/halv' else '')).encode()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass
s = Server(('127.0.0.1', 0), Site); threading.Thread(target=s.serve_forever, daemon=True).start(); here, there = (f'http://{x}:{s.server_port}' for x in ('127.0.0.1', 'localhost'))

def rows(): v.do('state'); return [l for l in open(os.path.join(folder, 'state.txt'), encoding='utf-8').read().splitlines() if '\t' in l and not l.startswith('window')]
def now():
    head, url, title = next(l for l in rows() if ' * ' in l[:8]).split('\t')[:3]
    return dict(x.split('=', 1) for x in head.split() if '=' in x) | {'url': url, 'title': title, 'life': head.split()[2]}
def go(path):
    n = asked.count(path); v.go(here + path); return until(lambda: asked.count(path) > n, 8)
def shown(path): return until(lambda: now()['url'] == here + path and now()['loading'] == 'false', 8)
def start(*a): return Vyre(exe, folder, *a, port=f'{cdp} --host-resolver-rules="MAP * ~NOTFOUND , EXCLUDE 127.0.0.1 , EXCLUDE localhost"')  # inget får lämna datorn
def put(text):  # hela adressen på en gång, och inget annat
    keep, back = ctypes.create_unicode_buffer(text), ctypes.create_unicode_buffer(400); u.SendMessageTimeoutW(v.edit(), 0x0c, 0, ctypes.addressof(keep), 2, 1000, None)
    u.SendMessageTimeoutW(v.edit(), 0x0d, 400, ctypes.addressof(back), 2, 1000, None); assert back.value == text, back.value
def end():  # motorn släpper porten först en stund efter fönstret
    mine = [p for p, _ in tree(v.process.pid)]; code = v.close(); until(lambda: not [p for p in mine if living(p)], 10); return code
def living(pid):
    h = k.OpenProcess(0x100000, False, pid); there = bool(h) and k.WaitForSingleObject(w.HANDLE(h), 0) != 0; h and k.CloseHandle(w.HANDLE(h)); return there
def saved(): return [(t[1].replace(here, ''), [x.replace(here, '') for x in t[6:]]) for t in saved_tabs(folder)]
def asks(path):
    """Sidan frågar om användaren vill stanna, när det skrivs en annan adress. Ger sidan, så att frågan kan besvaras."""
    p = page(cdp, '/ett'); p.js("onbeforeunload=e=>{e.preventDefault();e.returnValue='x'};document.body.click();0", True); p.call('Page.enable'); v.go(here + path)
    if not until(lambda: (p.js and any(e.get('method') == 'Page.javascriptDialogOpening' for e in p.events)) or listen(p), 8): raise RuntimeError('sidan frågade inte')
    return p
def listen(p):
    p.s.settimeout(.2)
    try: p.events.append(p.receive())
    except TimeoutError: pass
def answer(p, leave):
    p.call('Page.handleJavaScriptDialog', accept=leave); p.close()

def address():
    global v
    v = start(here + '/ett'); shown('/ett'); time.sleep(.5)
    p = asks('/tva'); n = now(); ok('medan sidan frågar står dess egen adress', n['url'] == here + '/ett' and n['wanted'] == '', n); answer(p, False)
    n = until(lambda: now()['loading'] == 'false' and now(), 7) or now(); ok('den som stannar kvar har kvar sin sida', n['url'] == here + '/ett' and n['wanted'] == '' and n['loading'] == 'false' and '/tva' not in asked, (n, asked))
    p = asks('/tva'); v.do('reload'); answer(p, False); time.sleep(.5); n = now(); ok('och stoppknappen glömmer adressen', n['loading'] == 'false' and n['wanted'] == '' and '/tva' not in asked, n)
    v.do('new'); time.sleep(.5); v.do('free'); away = until(lambda: ' away ' in rows()[0], 8); ok('fliken som läggs undan har sidan som valdes', away and rows()[0].split('\t')[1] == here + '/ett', rows()); v.do('close'); shown('/ett'); time.sleep(.5)
    p = asks('/hang-sen'); time.sleep(5.5); n = now(); ok('en fråga som väntar snurrar inte', n['loading'] == 'false' and n['url'] == here + '/ett', n); answer(p, True)
    n = until(lambda: '/hang-sen' in asked and now()['wanted'] and now(), 5) or now(); ok('den som lämnar sent är på väg', n['wanted'] == here + '/hang-sen' and n['loading'] == 'true' and n['url'] == here + '/ett', n)
    v.do('reload'); time.sleep(.7); p = asks('/tva'); answer(p, False); time.sleep(.3)
    code = end(); ok('adressen som avböjdes sparas inte', code == 0 and saved() and saved()[-1][0] == '/ett' and '/tva' not in saved()[-1][1], (code, saved()))

    v = start(); shown('/ett'); time.sleep(.5); go('/hang-a'); n = now(); ok('en långsam sida är på väg', n['wanted'] == here + '/hang-a' and n['url'] == here + '/ett', n)
    v.do('copy'); time.sleep(1); n = now(); ok('en kopia av fliken går samma väg', n['url'] == here + '/hang-a' and n['loading'] == 'true' and len(rows()) == 2, n); v.do('close'); time.sleep(.5)
    v.do('new'); time.sleep(.5); v.do('before'); time.sleep(.3); v.do('close'); time.sleep(.5); v.do('reopen'); time.sleep(1); n = now(); ok('en flik som öppnas igen går samma väg', n['url'] == here + '/hang-a' and n['loading'] == 'true', n)
    v.do('back'); ok('och vägen tillbaka går till sidan som visades', shown('/ett'), now()); time.sleep(.5); go('/hang-b'); end()
    mine = [t for t in saved() if t[0] == '/hang-b']; ok('en adress på väg sparas när VYRE stängs', mine and mine[0][1][-2:] == ['/ett', '/hang-b'], saved())
    v = start(); ok('och öppnas vid nästa start', until(lambda: asked.count('/hang-b') == 2, 8) and now()['url'] == here + '/hang-b', (now(), asked))
    v.do('back'); ok('med sidan före i vägen tillbaka', shown('/ett'), now()); end()

def window():
    """En adress som skrivs medan en sidas nya fönster håller på att öppnas."""
    global v, folder
    folder = os.path.join(base, 'fonster'); shutil.rmtree(folder, ignore_errors=True); v = start(here + '/ett'); early = 0
    for i in range(6):
        while len(rows()) > 1: v.do('close'); time.sleep(.4)
        shown('/ett'); time.sleep(.3); before = v.title(); p = page(cdp, '/ett'); p.js("setTimeout(()=>{window.w=window.open('about:blank')},150);0", True); last = time.time() + 5
        while time.time() < last and v.title() == before: pass
        v.do('field'); put(f'{here}/skriven{i}'); u.PostMessageW(v.edit(), 0x100, 13, 1); early += now()['life'] == 'opening'
        came = until(lambda: f'/skriven{i}' in asked and now()['url'] == f'{here}/skriven{i}', 6); p.close()
        if not came: break
    print('     fönstret var inte klart', early, 'gånger'); ok('en adress som skrivs medan fönstret öppnas blir öppnad', came, (now(), i))
    v.do('field'); put('vyre://settings'); v.key(13, v.edit()); time.sleep(.5); ok('och VYRE:s egna sidor öppnas som vanligt därefter', now()['url'] == 'vyre://settings', now())

def onward():
    """Servern skickar vidare till ett annat namn, och en adress som avböjdes kommer inte tillbaka."""
    global v, folder
    folder = os.path.join(base, 'vidare'); shutil.rmtree(folder, ignore_errors=True); v = start(here + '/ett'); shown('/ett'); time.sleep(.5)
    v.go(here + '/flyttad-a'); until(lambda: '/hang-ny-a' in asked, 8); time.sleep(.4); n = now(); ok('en skriven adress som servern skickar vidare är på väg', n['wanted'] == there + '/hang-ny-a' and n['url'] == here + '/ett', n)
    v.do('reload'); time.sleep(.7); p = page(cdp, '/ett'); p.js("void window.open('/flyttad-b')", True); p.close(); until(lambda: '/hang-ny-b' in asked, 8); time.sleep(.4); n = now(); ok('ett nytt fönster som skickas vidare vet vart det ska', n['wanted'] == there + '/hang-ny-b', n)
    end(); kept = [t[1] for t in saved_tabs(folder)]; ok('och sparas med den adressen', there + '/hang-ny-b' in kept and 'about:blank' not in kept, kept)
    v = start(); ok('som öppnas vid nästa start', until(lambda: asked.count('/hang-ny-b') == 2, 8), asked); v.do('close'); time.sleep(.5); shown('/ett'); time.sleep(.5)
    p = asks('/tva'); answer(p, False); until(lambda: now()['loading'] == 'false', 7); time.sleep(.5); p = page(cdp, '/ett'); p.js("onbeforeunload=null;setTimeout(()=>location.href='/halv',50)"); p.close()
    until(lambda: '/hang-bild' in asked, 8); time.sleep(.5); n = now(); ok('en länk efter en avböjd adress går dit länken säger', n['url'] == here + '/halv' and n['loading'] == 'true' and n['wanted'] in ('', here + '/halv'), n)
    halves = asked.count('/halv'); v.do('copy'); ok('en kopia följer länken', until(lambda: asked.count('/halv') > halves, 6) and '/tva' not in asked, asked); end()
    ok('och det är den sidan som sparas', [t[0] for t in saved()] == ['/halv', '/halv'] and '/tva' not in str(saved()), saved())

for name, run in (('adress', address), ('fonster', window), ('vidare', onward)):
    if part in ('', name): run(); v.process.poll() is None and v.process.terminate(); time.sleep(.5)
stop.set(); print(good, 'ok,', bad, 'fel'); sys.exit(bad > 0)
