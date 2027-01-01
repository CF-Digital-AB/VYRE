"""Shield pausas för en ägares webbplats i taget. python pause_check.py VYRE.exe arbetsmapp [port]
Alla namn leder till den här datorn. openssl behövs för ett tillfälligt certifikat."""
import http.server, shutil, ssl, sys, threading
from drive import *
exe, base = map(os.path.abspath, sys.argv[1:3]); folder = os.path.join(base, 'paus'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); cdp = int(sys.argv[3]) if sys.argv[3:] else 9427; good = bad = 0
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1

served = []  # sidorna som servern har lämnat ut
class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        script = self.path.endswith('.js'); body = b'window.hit=1' if script else f'<title>{self.headers["Host"]}</title>'.encode()
        self.send_response(200); self.send_header('Content-Type', 'text/javascript' if script else 'text/html'); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        if not script: served.append(self.headers['Host'])
    def log_message(self, *a): pass
key, cert = os.path.join(base, 'paus.key'), os.path.join(base, 'paus.pem')
subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=vyre-prov', '-keyout', key, '-out', cert], check=True, capture_output=True)
class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a): pass  # motorns egna frågor kommer utan https
s = Server(('127.0.0.1', 0), Page); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(cert, key); os.remove(key); os.remove(cert)
s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False); threading.Thread(target=s.serve_forever, daemon=True).start()

v = Vyre(exe, folder, 'https://www.alice.github.io/', port=f'{cdp} --host-resolver-rules="MAP * 127.0.0.1:{s.server_port}" --ignore-certificate-errors')
def ad(host):
    for last in (False, False, True):  # sidan kan bytas medan den blir tillfrågad
        p = page(cdp, host if ':' in host else f'//{host}/')
        try:
            until(lambda: p.js('document.readyState=="complete"'))
            return p.js("new Promise(r=>{const s=document.createElement('script');s.src='https://www.google-analytics.com/analytics.js';s.onload=()=>r('hämtad');s.onerror=()=>r('stoppad');document.head.append(s)})", timeout=6)
        except (RuntimeError, TimeoutError) as e:
            if last or isinstance(e, RuntimeError) and 'context was destroyed' not in str(e): raise
            time.sleep(.5)
        finally: p.close()
def visit(host):
    # Sidan kan vara samma som den som redan visas, så titeln räcker inte för att veta att den nya har kommit.
    before = served.count(host); v.go(f'https://{host}/'); until(lambda: served.count(host) > before and v.title().startswith(host)); time.sleep(.3); return ad(host)
paused = lambda: next(l[8:].strip() for l in open(os.path.join(folder, 'installningar.txt'), encoding='utf-8') if l.startswith('pausade='))
until(lambda: v.title().startswith('www.alice')); time.sleep(.3)
ok('Shield är på från början', ad('www.alice.github.io') == 'stoppad')
v.do('pause'); time.sleep(1); ok('Shield pausas på sidan', ad('www.alice.github.io') == 'hämtad')
ok('bara den ägarens namn sparas', until(lambda: paused() == 'alice.github.io'), paused())
ok('pausen gäller hela den webbplatsen', visit('alice.github.io') == 'hämtad')
ok('grannen har Shield kvar', visit('bob.github.io') == 'stoppad')
ok('adressen github.io har Shield kvar', visit('github.io') == 'stoppad')
v.do('pause'); time.sleep(1); ok('github.io kan pausas för sig', ad('github.io') == 'hämtad' and until(lambda: 'github.io' in paused().split()), paused())
ok('och då har grannen ändå Shield kvar', visit('bob.github.io') == 'stoppad')
visit('alice.github.io'); v.do('pause'); time.sleep(1); ok('Shield slås på igen', ad('alice.github.io') == 'stoppad' and until(lambda: paused() == 'github.io'), paused())
ok('Shield pausas på en värd där andra har egna platser', visit('www.linode.com') == 'stoppad' and not v.do('pause') and not time.sleep(1) and ad('www.linode.com') == 'hämtad' and until(lambda: 'linode.com' in paused().split()), paused())
ok('och platserna där har Shield kvar', visit('1.ip.nodebalancer.linode.com') == 'stoppad')
# En tom sida är ingen webbplats, vad som än står i adressen.
visit('bob.github.io'); p = page(cdp, '//bob.github.io/'); p.js("window.w=open('about:blank#https://www.linode.com/');0", True); p.close(); time.sleep(6)  # klicket gäller i fem sekunder
p = page(cdp, 'about:blank#'); n = p.js("[1,2,3].filter(i=>window.open('/w'+i)).length"); p.close(); time.sleep(.5); ok('en tom sida lånar inte pausen av en annan', n == 0, n)
while len(pages(cdp)) > 1: v.do('close'); time.sleep(.4)
visit('alice.github.io')
for name, script in (('hundratusen punkter', "'a'+'.'.repeat(100000)"), ('en halv miljon delar', "'a.'.repeat(500000)+'se'")):
    p = page(cdp, '//alice.github.io/'); p.js(f"setTimeout(()=>location.href='http://'+{script}+'/',50)"); p.close(); time.sleep(3); began = time.time()
    ok('sidan byter till en adress med ' + name, v.process.poll() is None and v.alive() and time.time() - began < 2, f'svar efter {time.time() - began:.1f} s')
    if v.process.poll() is not None or not v.alive(): break
    visit('alice.github.io')
# I ett privat fönster gäller pausen bara där, och fönstret skriver inget om den.
visit('alice.github.io'); v.do('pause'); until(lambda: 'alice.github.io' in paused().split()); before = paused(); v.close(); cdp += 1
v = Vyre(exe, folder, 'https://hemlig.example/', port=f'{cdp} --host-resolver-rules="MAP * 127.0.0.1:{s.server_port}" --ignore-certificate-errors', private=True)
until(lambda: v.title().startswith('hemlig')); time.sleep(.3); ok('ett privat fönster har Shield på', ad('hemlig.example') == 'stoppad')
v.do('pause'); time.sleep(1); ok('och kan pausa det', ad('hemlig.example') == 'hämtad'); ok('utan att det skrivs', paused() == before, paused())
v.do('memory'); time.sleep(.3); ok('inte heller när en annan inställning ändras', paused() == before and 'hemlig' not in open(os.path.join(folder, 'installningar.txt'), encoding='utf-8').read(), paused())
visit('alice.github.io'); v.do('pause'); time.sleep(1); ok('en pausad webbplats får Shield igen i det fönstret', ad('alice.github.io') == 'stoppad' and paused() == before, paused())
if v.process.poll() is None: v.process.terminate()
print(good, 'ok,', bad, 'fel'); sys.exit(bad > 0)
