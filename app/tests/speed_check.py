"""Fart i VYRE jämfört med en annan Chromium-webbläsare.
python speed_check.py vyre|annan program.exe arbetsmapp [varv]"""
import shutil, statistics, sys, urllib.request
from drive import *
kind, exe, base = sys.argv[1:4]; rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 5; folder = os.path.join(base, 'fart-' + kind); port = {'vyre': 9461, 'annan': 9462}[kind]
shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
def start():
    if kind == 'vyre': v = Vyre(exe, folder, 'https://example.com/', port=port); return v, v.process, v.began
    t = time.perf_counter(); return None, subprocess.Popen([exe, f'--user-data-dir={folder}', f'--remote-debugging-port={port}', '--remote-allow-origins=*', '--no-first-run', '--no-default-browser-check', '--window-size=1360,880', 'https://example.com/']), t
def stop(v, p):
    if v: v.close(); return
    b = Page(json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version'))['webSocketDebuggerUrl'])
    try: b.call('Browser.close', 5)
    except (OSError, ConnectionError): pass
    p.wait(15)
v, p, t = start(); q = page(port, 'example.com'); stop(v, p); time.sleep(1); first = []
for _ in range(3):
    v, p, t = start(); q = page(port, 'example.com', 20); until(lambda: q.js("document.readyState=='complete'"), 10, .005); first.append(time.perf_counter() - t)
    if _ < 2: stop(v, p); time.sleep(.7)
print(f'start till färdig sida: {statistics.median(first)*1000:.0f} ms'); load = []
for x in 'Sverige Norge Danmark Finland Island Frankrike Italien Spanien Japan Kanada'.split() * 2:
    q.call('Page.navigate', url='https://sv.wikipedia.org/wiki/' + x); until(lambda: q.js(f"location.pathname.endsWith('{x}')&&performance.getEntriesByType('navigation')[0].loadEventEnd>0"), 15, .01); load.append(q.js("performance.getEntriesByType('navigation')[0].loadEventEnd"))
print(f'laddtid på Wikipedia, median av {len(load)}: {statistics.median(load):.0f} ms (första varvet {statistics.median(load[:10]):.0f}, andra {statistics.median(load[10:]):.0f})')
q.call('Page.navigate', url=f'https://browserbench.org/Speedometer3.1/?startAutomatically=true&iterationCount={rounds}'); r = until(lambda: q.js("(e=>e&&e.innerText.trim())(document.querySelector('#result-number'))"), 85, 1)
print('Speedometer 3.1:', r, q.js("(document.querySelector('#confidence-number')||{}).innerText")); stop(v, p)
