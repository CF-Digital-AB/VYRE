"""Hundra riktiga sidor i VYRE och i en jämförelsewebbläsare.
python hundred_check.py vyre VYRE.exe arbetsmapp [antal]
python hundred_check.py annan chrome.exe arbetsmapp [antal]
Jämförelsen använder en egen tillfällig profil och rör inte den vanliga."""
import shutil, sys
from drive import *
kind, exe, base = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 100
names = '''Sverige Stockholm Norge Danmark Finland Island Tyskland Frankrike Italien Spanien Portugal Polen Estland Lettland Litauen Irland Skottland Wales England Belgien
Schweiz Rumänien Bulgarien Grekland Turkiet Egypten Marocko Kenya Nigeria Ghana Sydafrika Indien Kina Japan Vietnam Thailand Indonesien Australien Kanada Mexiko
Brasilien Argentina Chile Peru Colombia Kuba Jamaica Göteborg Malmö Uppsala Linköping Örebro Västerås Norrköping Helsingborg Jönköping Lund Umeå Gävle Borås
Solen Månen Mars Jupiter Saturnus Venus Merkurius Neptunus Uranus Universum Dator Internet Programmering Matematik Fysik Kemi Biologi Historia Geografi Musik
Film Teater Litteratur Konst Arkitektur Fotboll Ishockey Handboll Tennis Golf Schack Cykel Bil Tåg Flygplan Fartyg Katt Hund Häst Varg'''.split()[:N]
from urllib.parse import quote
urls = [f'https://sv.wikipedia.org/wiki/{quote(x)}' for x in names]
folder = os.path.join(base, 'hundra-' + kind); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
def line(name, m): print(f'{name:34} {m[0]:8.1f} MB arbetsminne {m[1]:8.1f} MB privat {m[2]:4} processer', flush=True)
if kind == 'vyre':
    v = Vyre(exe, folder, port=9451); time.sleep(1); line('tomt fönster', usage(v.process.pid)); t = time.perf_counter()
    for i, x in enumerate(urls):
        subprocess.run([exe, '--profil', folder, x], timeout=20, check=True)
        until(lambda: len([y for y in saved_tabs(folder)]) >= 0 and names[i].split('_')[0].lower() in v.title().lower(), 12, .03)
        if i + 1 in (1, 10, 50): line(f'{i+1} flikar öppnade', usage(v.process.pid))
    print(f'öppna {N} sidor efter varandra: {time.perf_counter()-t:.1f} s'); line(f'{N} flikar direkt efter', usage(v.process.pid)); peak = usage(v.process.pid)
    time.sleep(16); m = usage(v.process.pid); line(f'{N} flikar efter 16 s', m); print('laddade sidor:', len(pages(9451)), 'sparade flikar:', len(saved_tabs(folder)))
    os.makedirs(os.path.join(base, 'shots'), exist_ok=True); v.shot(os.path.join(base, r'shots\hundra.png'))
    c = usage(v.process.pid)[3]; time.sleep(5); print(f'processor i vila: {(usage(v.process.pid)[3]-c)/5*100:.2f} % av en kärna')
    for i in (3, 40): t = time.perf_counter(); v.do('switch', i); q = page(9451, urls[i].rsplit('/', 1)[1]); until(lambda: q.js("document.readyState!='loading'&&!!document.querySelector('h1')"), 10, .01); print(f'frigjord flik {i+1} läsbar igen efter {(time.perf_counter()-t)*1000:.0f} ms'); q.close()
    v.do('free'); time.sleep(3); line('efter "Frigör minne nu"', usage(v.process.pid)); print('avslutas:', v.close())
    v = Vyre(exe, folder, port=9451); print(f'start med {N} sparade flikar: fönster efter {v.shown*1000:.0f} ms'); time.sleep(6); line(f'omstart med {N} flikar', usage(v.process.pid)); v.close()
else:
    p = subprocess.Popen([exe, f'--user-data-dir={folder}', '--remote-debugging-port=9452', '--no-first-run', '--no-default-browser-check', 'about:blank']); until(lambda: pages(9452), 20); time.sleep(2); line('tomt fönster', usage(p.pid))
    import urllib.request
    ver = json.load(urllib.request.urlopen('http://127.0.0.1:9452/json/version')); print(ver['Browser']); t = time.perf_counter()
    for i, x in enumerate(urls):
        r = json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9452/json/new?' + x, method='PUT'), timeout=20)); q = Page(r['webSocketDebuggerUrl'])
        until(lambda: q.js("document.readyState=='complete'"), 12, .03); q.close()
        if i + 1 in (1, 10, 50): line(f'{i+1} flikar öppnade', usage(p.pid))
    print(f'öppna {N} sidor efter varandra: {time.perf_counter()-t:.1f} s'); line(f'{N} flikar direkt efter', usage(p.pid)); time.sleep(16); line(f'{N} flikar efter 16 s', usage(p.pid)); print('laddade sidor:', len(pages(9452)))
    c = usage(p.pid)[3]; time.sleep(5); print(f'processor i vila: {(usage(p.pid)[3]-c)/5*100:.2f} % av en kärna')
    b = Page(ver['webSocketDebuggerUrl'])
    try: b.call('Browser.close', 5)
    except (OSError, ConnectionError): pass
    p.wait(15)
