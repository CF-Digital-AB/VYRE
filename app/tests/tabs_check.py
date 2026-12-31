"""Flikar i det riktiga fönstret: sömn, frigöring, återställning, sessioner, popup och krasch.
python tabs_check.py VYRE.exe [arbetsmapp]"""
import shutil, sys, tempfile
from drive import *
exe = sys.argv[1]; base = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix='vyre-')
folder = os.path.join(base, 'tabs'); shutil.rmtree(folder, ignore_errors=True)
long = lambda n: f'<title>Sida {n}</title><script>n=0;setInterval(()=>n++,100)</script><body style="height:9000px"><h1>Sida {n}</h1><a href="/p{n+100}">vidare</a>'
def site(p):
    q = p.split('?')[0]
    if q.startswith('/p') and q[2:].isdigit(): return long(int(q[2:]))
    return {'/form': '<title>Formulär</title><form><input name=a><textarea name=b id=b></textarea><input name=c></form>',
            '/popup': '<title>Förälder</title><button id=b onclick="w=open(\'/child\',\'x\',\'width=300,height=200\')">öppna</button><script>onmessage=e=>document.title=\'Svar \'+e.data</script>',
            '/child': '<title>Barn</title><script>opener.postMessage("inloggad","*");setTimeout(()=>close(),700)</script>',
            '/pushy': '<title>Påträngande</title><script>open("/p77")</script>'}.get(q)
port, seen = server(site); here = f'http://127.0.0.1:{port}'; cdp = int(os.environ.get('PORT', 9411)); good = bad = 0
def ok(name, v):
    global good, bad
    print(('ok   ' if v else 'FEL  ') + name, flush=True)
    if v: good += 1
    else: bad += 1
def start(*a): return Vyre(exe, folder, *a, port=cdp)

open(os.path.join(os.makedirs(folder) or folder, 'installningar.txt'), 'w', encoding='utf-8').write('minne=snål\n')
v = start(here + '/p1')
p = page(cdp, '/p1'); ok('adress från kommandoraden öppnas', until(lambda: v.title().startswith('Sida 1 ')))
p.js('scrollTo(0,3000)'); p.js('document.querySelector("a").click()', True)
p.close(); p = page(cdp, '/p101'); ok('länk i samma flik', until(lambda: v.title().startswith('Sida 101')))
p.js('scrollTo(0,2500)'); time.sleep(.3); p.close()
for n in (2, 3, 4): v.do('new'); v.type(f'{here}/p{n}'); v.key(13, v.edit()); page(cdp, f'/p{n}').close(); time.sleep(.3)
ok('fyra flikar är öppna', until(lambda: v.title().startswith('Sida 4')))
ok('högst tre sidor hålls laddade', until(lambda: len(pages(cdp)) == 3, 8)); ok('den äldsta frigjordes', not any('/p101' in x['url'] for x in pages(cdp)))
v.do('switch', 0); p = page(cdp, '/p101'); ok('scrollen är tillbaka efter frigöring', until(lambda: p.js('Math.round(scrollY)') == 2500, 6)); p.close()
v.do('back'); p = page(cdp, '/p1'); ok('bakåt fungerar efter frigöring', until(lambda: v.title().startswith('Sida 1 '))); p.close()
v.do('forward'); page(cdp, '/p101').close(); ok('framåt fungerar efter frigöring', until(lambda: v.title().startswith('Sida 101')))
def frozen(part):
    q = page(cdp, part)
    a = q.js('n'); time.sleep(1.5); b = q.js('n'); q.close(); return b - a < 3
time.sleep(13); rest = [x['url'] for x in pages(cdp) if '/p101' not in x['url']]
ok('dolda sidor sover', rest and all(frozen(x) for x in rest))
i = [x[1] for x in saved_tabs(folder)].index(rest[0]); v.do('switch', i); time.sleep(.5); ok('en sovande sida vaknar', not frozen(rest[0]))

v.do('new'); v.type(here + '/form'); v.key(13, v.edit()); p = page(cdp, '/form'); time.sleep(.3)
p.js('b.focus()'); p.call('Input.insertText', text='Ett långt svar som inte får försvinna'); time.sleep(.3); p.close()
for n in (11, 12, 13, 14): v.do('new'); v.type(f'{here}/p{n}'); v.key(13, v.edit()); page(cdp, f'/p{n}').close()
time.sleep(5); ok('en flik med osparad text behålls', any('/form' in x['url'] for x in pages(cdp)) and len(pages(cdp)) <= 3)

v.do('new'); v.type(here + '/popup'); v.key(13, v.edit()); p = page(cdp, '/popup'); time.sleep(.3)
r = p.call('Runtime.evaluate', expression='(r=>[r.x+5,r.y+5])(b.getBoundingClientRect())', returnByValue=True)['result']['value']
for t in ('mousePressed', 'mouseReleased'): p.call('Input.dispatchMouseEvent', type=t, x=r[0], y=r[1], button='left', clickCount=1)
ok('popup når sidan som öppnade den', until(lambda: p.js('document.title') == 'Svar inloggad', 6)); ok('popup stänger sig och föräldern syns', until(lambda: v.title().startswith('Svar inloggad'), 6)); p.close()
v.do('new'); v.type(here + '/pushy'); v.key(13, v.edit()); page(cdp, '/pushy').close(); time.sleep(1); ok('fönster som ingen bett om stoppas', not any('/p77' in x['url'] for x in pages(cdp)) and v.title().startswith('Påträngande'))

v.do('new'); v.type(here + '/p50'); v.key(13, v.edit()); p = page(cdp, '/p50'); time.sleep(11)
try: p.call('Page.crash', 2)
except (OSError, RuntimeError): pass
ok('en kraschad sida öppnas igen', until(lambda: seen.count('/p50') == 2, 8) and v.alive())
engine = [q for q, x in tree(v.process.pid) if x.lower() == 'msedgewebview2.exe'][0]; h = k.OpenProcess(1, False, engine); k.TerminateProcess(w.HANDLE(h), 1); k.CloseHandle(w.HANDLE(h))
ok('hela webbmotorn startas om efter krasch', until(lambda: seen.count('/p50') == 3, 10) and v.alive()); time.sleep(.5)
v.do('close'); time.sleep(.3); v.do('reopen'); ok('stängd flik öppnas igen', until(lambda: v.title().startswith('Sida 50')))
before = [x[1] for x in saved_tabs(folder)]
second = subprocess.run([exe, '--profil', folder, here + '/p60'], timeout=10); ok('andra starten lämnar över adressen', until(lambda: v.title().startswith('Sida 60')) and second.returncode == 0)
page(cdp, '/p60').js('scrollTo(0,1200)'); time.sleep(.3); code = v.close(); ok(f'stängs rent ({code})', code == 0)
kept = saved_tabs(folder); ok('alla flikar sparades', len(kept) == len(before) + 1 and kept[-1][1].endswith('/p60') and kept[-1][3] == '1200')
v = start(); p = page(cdp, '/p60'); ok('aktiv flik och scroll återställs', until(lambda: p.js('Math.round(scrollY)') == 1200, 6)); p.close()
ok('bara den aktiva laddas vid start', len(pages(cdp)) == 1); v.do('before'); ok('en återställd flik laddas när den visas', until(lambda: len(pages(cdp)) == 2)); ok('stängs rent igen', v.close() == 0)
v = Vyre(exe, folder, here + '/p70', port=cdp, private=True); page(cdp, '/p70').close(); time.sleep(3); v.close()
ok('privat fönster lämnar inga spår', not any('/p70' in open(os.path.join(folder, f), encoding='utf-8').read() for f in ('flikar.txt', 'historik.txt')))
print(f'{good} ok, {bad} fel'); sys.exit(bad > 0)
