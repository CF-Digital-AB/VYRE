"""En sida kan inte visa sitt innehåll under en annan sidas adress. python spoof_check.py VYRE.exe arbetsmapp [port]
Alla namn leder till den här datorn. openssl behövs för ett tillfälligt certifikat."""
import base64, hashlib, http.server, shutil, ssl, sys, threading
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3]); folder = os.path.join(base, 'lur'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); cdp = int(sys.argv[3]) if sys.argv[3:] else 9429; good = bad = 0; stop = threading.Event()
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note if not v else ""}', flush=True)
    if v: good += 1
    else: bad += 1

asked = []
class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(f'https://{self.headers["Host"]}{self.path}')
        if self.path.startswith('/hang'): stop.wait(30); return
        if self.path.startswith('/204'): self.send_response(204); self.end_headers(); return
        body = f'<title>{self.headers["Host"]}{self.path}</title><body>äkta'.encode()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
        if self.path.startswith('/fil'): self.send_header('Content-Disposition', 'attachment; filename=prov.txt')
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
def make():
    """Ett certifikat för alla namn här, och det som motorn känner igen det på."""
    key, cert = os.path.join(base, 'lur.key'), os.path.join(base, 'lur.pem'); names = 'DNS:*.example,DNS:*.evil.example,DNS:*.customer-service.account-verification.evil.example,DNS:login.bank.example.secure-session-4711.customer-service.account-verification.evil.example,DNS:googleads.g.doubleclick.net'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=vyre-prov', '-addext', f'subjectAltName={names}', '-keyout', key, '-out', cert], check=True, capture_output=True)
    public = subprocess.run(['openssl', 'x509', '-in', cert, '-pubkey', '-noout'], check=True, capture_output=True).stdout; raw = base64.b64decode(b''.join(public.split(b'\n')[1:-2]))
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(cert, key); os.remove(key); os.remove(cert); return c, base64.b64encode(hashlib.sha256(raw).digest()).decode()
class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass
# Motorn godtar det ena certifikatet. Namnen i wrong får det andra.
(c, known), (false, _) = make(), make(); wrong = set(); s = Server(('127.0.0.1', 0), Page)
def choose(sock, name, _):
    if name in wrong: sock.context = false
c.sni_callback = choose
s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False); threading.Thread(target=s.serve_forever, daemon=True).start()
open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write('språk=sv-SE\n')  # proven läser svensk text
v = Vyre(exe, folder, 'https://evil.example/', port=f'{cdp} --host-resolver-rules="MAP * 127.0.0.1:{s.server_port}" --ignore-certificate-errors-spki-list={known}')
def now():
    v.do('state'); lines = open(os.path.join(folder, 'state.txt'), encoding='utf-8').read().splitlines()
    line = next(l for l in lines if ' * ' in l[:8]); line = line if 'lock=' in line else line.replace('\t', f' lock={str("https://" in line).lower()} wanted=\t', 1); head, url, title = line.split('\t')[:3]
    return dict(x.split('=', 1) for x in head.split() if '=' in x) | {'url': url, 'title': title}
def go(url):  # en laddning som servern har sett, så att det inte är sidan före som syns
    n = asked.count(url); v.go(url); until(lambda: asked.count(url) > n and now()['url'] == url and now()['loading'] == 'false'); time.sleep(.2)
def home(path='/'):
    while len([l for l in tabs_now()]) > 1: v.do('close'); time.sleep(.4)
    go('https://evil.example' + path)
def tabs_now(): v.do('state'); return [l for l in open(os.path.join(folder, 'state.txt'), encoding='utf-8').read().splitlines() if '\t' in l and not l.startswith('window')]
def script(text, click=True):
    p = page(cdp, '//evil.example/'); r = p.js(text, click); p.close(); return r
def window(): v.do('state'); return dict(x.split('=', 1) for x in open(os.path.join(folder, 'state.txt'), encoding='utf-8').read().splitlines()[-1].split('\t')[0].split() if '=' in x)
class GUI(ctypes.Structure): _fields_ = [('size', w.DWORD), ('flags', w.DWORD)] + [(n, w.HWND) for n in ('active', 'focus', 'capture', 'menu', 'move', 'caret')] + [('rc', w.RECT)]
def press(vk, scan):  # en tangent till det fönster som har tangentbordet
    q = GUI(); q.size = ctypes.sizeof(q); u.GetGUIThreadInfo(u.GetWindowThreadProcessId(w.HANDLE(v.hwnd), None), ctypes.byref(q)); h = q.focus or v.hwnd
    u.PostMessageW(h, 0x100, vk, scan << 16 | 1); time.sleep(.1); u.PostMessageW(h, 0x101, vk, (scan << 16 | 0xc0000001) - (1 << 32))
honest = lambda n: 'bank.example' not in n['url'] and n['lock'] == str(n['url'].startswith('https://evil.example/')).lower()

until(lambda: v.title().startswith('evil.example')); until(lambda: now()['loading'] == 'false' and now()['title'] == 'evil.example/'); time.sleep(.3)
n = now(); ok('en vanlig sida har lås och rätt adress', n['url'] == 'https://evil.example/' and n['lock'] == 'true', n)
for path in ('204', 'hang', 'fil'):
    script(f"window.w=window.open('https://bank.example/{path}');0"); time.sleep(1.5)
    script("try{w.document.write('<title>Bank</title><h1>falsk inloggning');w.document.close()}catch(e){}0", False)
    time.sleep(1); n = now(); ok(f'ett fönster som sidan skriver i får inte bankens adress ({path})', honest(n), n); home()
script("window.w=window.open('https://bank.example/riktig');0"); until(lambda: now()['title'].startswith('bank.example/riktig')); time.sleep(.3)
n = now(); ok('ett fönster som banken öppnas i får bankens adress och lås', n['url'] == 'https://bank.example/riktig' and n['lock'] == 'true', n)
script("w.location='about:blank';0", False); time.sleep(1); script("w.document.write('<h1>falsk inloggning');0", False); time.sleep(.7)
n = now(); ok('en tom sida efter banken behåller inte bankens adress', honest(n), n); home()
script("window.h=window.open('https://evil.example/hjalp');0"); until(lambda: now()['title'].endswith('/hjalp')); p = page(cdp, '/hjalp')
p.js("opener.location='https://bank.example/riktig';0", True); time.sleep(1.5); p.js("opener.location='about:blank';0", True); time.sleep(1)
p.js("opener.document.write('<title>Bank</title><h1>falsk inloggning');opener.document.close();close();0", True); p.close(); time.sleep(1)
n = now(); ok('ett hjälpfönster kan inte lämna bankens adress över en egen sida', len(tabs_now()) == 1 and honest(n), n)
go('https://evil.example/')
for path in ('204', 'fil', 'hang'):
    v.go(f'https://bank.example/{path}'); time.sleep(1.5); n = now()
    ok(f'en skriven adress som inget kommer ur ({path}) visar sidan som är kvar', n['url'] == 'https://evil.example/' and (n['wanted'] != '') == (path == 'hang'), n)
v.do('reload'); time.sleep(.7); n = now(); ok('och stoppknappen glömmer önskan', n['wanted'] == '' and n['url'] == 'https://evil.example/' and n['lock'] == 'true', n)
home(); script("addEventListener('beforeunload',()=>setTimeout(()=>{location='https://evil.example/204'},50));0"); v.go('https://bank.example/hang'); time.sleep(2); n = now()
ok('en sida som avbryter användarens adress visas under sin egen', honest(n) and n['wanted'] == '', n)
v.do('new'); time.sleep(.5); v.go('https://bank.example/riktig'); until(lambda: now()['lock'] == 'true')
n = now(); ok('en skriven adress från startsidan öppnas', n['url'] == 'https://bank.example/riktig' and n['title'].startswith('bank.example/riktig'), n)
home(); script("window.w=window.open('https://googleads.g.doubleclick.net/riktig');0"); until(lambda: now()['title'].endswith('/riktig'), 6)
n = now(); ok('Shield stoppar inte en sida som användaren själv öppnar', n['url'] == 'https://googleads.g.doubleclick.net/riktig', n)
home(); script("history.pushState(0,'','/annan');0"); time.sleep(.5); n = now(); ok('en sida får byta adress inom sin egen plats', n['url'] == 'https://evil.example/annan' and n['lock'] == 'true', n)
# Låset är motorns eget besked om just den här sidan.
def visit(url, title): v.go(url); return until(lambda: now()['url'] == url and now()['loading'] == 'false' and title in now()['title'] and now(), 10) or now()
wrong.add('hotell.example'); n = visit('https://hotell.example/', ''); ok('ett fel certifikat ger inget lås', n['url'] == 'https://hotell.example/' and n['lock'] == 'false', n)
wrong.clear(); n = visit('https://hotell.example/a', '/a'); ok('och låset kommer när certifikatet är rätt', n['lock'] == 'true' and n['title'] == 'hotell.example/a', n)
wrong.add('falsk.example'); visit('https://falsk.example/', ''); p = page(cdp, '//falsk.example/'); p.js("document.getElementById('proceed-link').click()", True); p.close(); until(lambda: now()['title'] == 'falsk.example/'); time.sleep(.5)
n = now(); ok('den som går förbi varningen får inget lås', n['title'] == 'falsk.example/' and n['lock'] == 'false', n)
n = visit('https://falsk.example/b', '/b'); ok('inte heller på nästa sida där', n['title'] == 'falsk.example/b' and n['lock'] == 'false', n)
home(); n = now(); ok('men nästa plats har sitt lås', n['lock'] == 'true', n); v.do('back'); until(lambda: 'falsk' in now()['url']); time.sleep(.7); n = now(); ok('och vägen tillbaka ger inget lås', 'falsk' in n['url'] and n['lock'] == 'false', n); wrong.clear()
# Det som står efter about:blank har sidan själv skrivit. Ingen webbplats får namnet.
shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True)
for name, address in (('kort', "'about:blank#https://login.bank.example/'"), ('lång', "'about:blank?'+'a'.repeat(400)+'#https://login.bank.example/'"), ('blob', None)):
    home(); script(f"window.w=window.open({address});0" if address else "window.w=window.open(URL.createObjectURL(new Blob(['<h1>falsk inloggning'],{type:'text/html'}))+'#https://login.bank.example/');0"); time.sleep(1)
    if address: script("w.document.title='Bank - Logga in';w.document.body.innerHTML='<h1>falsk inloggning';0", False); time.sleep(.5)
    n = now(); ok(f'en sida utan egen plats får ingen annans namn ({name})', n['host'] == ('' if address else 'evil.example') and n['lock'] == 'false' and 'login.bank.example' in n['url'], n); v.shot(os.path.join(shots, f'tom-{name}.png'))
    p = page(cdp, '#https://login.bank.example/'); p.js('document.documentElement.requestFullscreen().then(()=>0)', True); t = until(lambda: window()['toast'], 5) or ''; p.js('document.exitFullscreen().then(()=>0)'); p.close(); until(lambda: window()['full'] == 'false')
    ok('och inte i helskärm heller', t and 'bank' not in t and ('evil.example' in t) == (not address), t)
# Ett långt namn får inte tränga undan vems sidan är eller hur man kommer ut, och Esc hjälper även när sidan vill ha tangenten.
long = 'login.bank.example.secure-session-4711.customer-service.account-verification.evil.example'; go(f'https://{long}/'); p = page(cdp, long)
p.js("window.esc=0;addEventListener('keydown',e=>{if(e.key=='Escape')esc++});document.documentElement.requestFullscreen().then(()=>navigator.keyboard.lock(['Escape'])).then(()=>0)", True); t = (until(lambda: window()['toast'], 5) or '').split('|')
ok('rutan om helskärm visar slutet av ett långt namn och Esc på en egen rad', len(t) == 3 and t[1].startswith('…') and t[1].endswith('.evil.example_visas_i_helskärm') and t[2] == 'Avsluta_med_Esc.', t); v.shot(os.path.join(shots, 'helskarm.png')); v.shot(os.path.join(shots, 'helskarm-ruta.png'), v.popup())
u.SetWindowPos(w.HANDLE(v.hwnd), None, 60, 60, 300, 500, 4 | 16); time.sleep(.6); t = window()['toast'].split('|'); v.popup() and v.shot(os.path.join(shots, 'helskarm-smal.png'), v.popup())
ok('och även i ett smalt fönster', len(t) == 3 and t[1].startswith('…') and '.evil.example' in t[1] and t[2] == 'Avsluta_med_Esc.', t)
press(0x1b, 1); out = until(lambda: window()['full'] == 'false', 3); ok('Esc lämnar helskärm även när sidan har låst tangenten', out and until(lambda: p.js('!document.fullscreenElement'), 3) and p.js('esc') == 0, (window(), p.js('esc'))); p.close()
home(); before = len(tabs_now()); script("window.open('vyre://settings');window.open('VYRE://history');0"); time.sleep(1); ok('en sida kan inte öppna VYRE:s egna sidor', len(tabs_now()) == before, tabs_now())
script("window.open('https://bank.example/riktig');0", False); time.sleep(.7); ok('ett fönster utan klick stoppas', len(tabs_now()) == before and 'Shield' in open(os.path.join(folder, 'state.txt'), encoding='utf-8').read())
# Mycket långa adresser i historiken får inte göra fönstret döv.
home('/vag'); script("window.n=0;window.h=setInterval(()=>{history.pushState(0,'','#'+n+'a'.repeat(1900000));if(++n==25)clearInterval(h)},150);0", False); began, longest, out = time.perf_counter(), 0, ctypes.c_ulonglong()
while time.perf_counter() - began < 9:
    at = time.perf_counter(); u.SendMessageTimeoutW(v.hwnd, 0, 0, 0, 2, 20000, ctypes.byref(out)); longest = max(longest, time.perf_counter() - at); time.sleep(.02)
p = page(cdp, '//evil.example/'); n = p.js('n'); p.close(); ok('fönstret svarar medan en sida fyller historiken', n == 25 and longest < 2, (n, round(longest, 2)))
go('https://evil.example/efter'); n = now(); ok('och sidan går att lämna', n['url'] == 'https://evil.example/efter' and n['back'] == 'true', n)
stop.set(); v.process.terminate(); print(good, 'ok,', bad, 'fel'); sys.exit(bad > 0)
