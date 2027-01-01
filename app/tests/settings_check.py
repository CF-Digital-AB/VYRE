"""Inställningssidan. python settings_check.py VYRE.exe arbetsmapp sida|sok|utseende|cfnote
sok hämtar riktiga sökresultat från de fem sökmotorerna."""
import shutil, sys, urllib.request
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, f'set-{part}-%d' % (time.time() % 1e6)); os.makedirs(folder)
shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True); good = bad = 0; port = {'sida': 9461, 'sok': 9462, 'utseende': 9463, 'cfnote': 9464}[part]
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1
def kept(key, value): return until(lambda: saved().get(key) == value, 5)  # det skrivs strax efter klicket
def saved():
    try: return dict(l.split('=', 1) for l in open(os.path.join(folder, 'installningar.txt'), encoding='utf-8').read().split('\n') if '=' in l)
    except OSError: return {}
def rows(v):
    """Det som går att klicka på: {(namn, värde): (nummer, valt, yta)}"""
    out = {}
    for (n, i), a in v.places().items():
        if n.startswith('val:'): _, key, value, on = n.split(':'); out[key, value] = (i, on == 'true', a)
    return out
def view(v): return next(a for k, a in v.places().items() if k[0] == 'sida')
def pick(v, key, value):
    """Rullar dit och klickar med musen."""
    for _ in range(40):
        i, on, (x, y, wide, high) = rows(v)[key, value]; top = view(v)
        if y < top[1]: wheel(v, 1)
        elif y + high > top[1] + top[3]: wheel(v, -1)
        else: v.click(x + wide // 2, y + high // 2); time.sleep(.15); return
    raise RuntimeError(f'{key} {value} går inte att nå')
def wheel(v, way):
    a = view(v); pt = w.POINT(a[0] + 50, a[1] + 50); u.ClientToScreen(w.HANDLE(v.hwnd), ctypes.byref(pt))
    u.PostMessageW(w.HANDLE(v.hwnd), 0x20a, ((120 * way) & 0xffff) << 16, (pt.y & 0xffff) << 16 | pt.x & 0xffff); time.sleep(.05)
def finish(): print(f'{good} ok, {bad} fel'); shutil.rmtree(folder, ignore_errors=True); sys.exit(bad > 0)
def tabs(v): return len([k for k in v.places() if k[0] == 'flik'])
def value(v, key): return next((k[1] for k, r in rows(v).items() if k[0] == key and r[1]), None)
def start(**k): return Vyre(exe, folder, port=port, **k)

if part == 'sida':
    open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write('flikar=en\nsidbredd=240\ntema=ljust\nsök=google\nminne=normal\nspråk=sv-SE\nshield=på\nåterställ=på\npausade=exempel.se\n')
    local, seen = server(lambda p: None if p == '/favicon.ico' else f'<title>{p[1:]}</title><h1>{p}</h1>'); here = f'http://127.0.0.1:{local}'
    v = start(); v.do('setup'); ok('sidan öppnas i startsidans flik', v.title() == 'Inställningar – VYRE', v.title()); r = rows(v)
    ok('en gammal fil med Google får Qwant', value(v, 'sök') == 'qwant'); ok('fem sökmotorer i rätt ordning', [k[1] for k in r if k[0] == 'sök'] == ['qwant', 'duckduckgo', 'google', 'bing', 'yahoo'])
    v.shot(shots + r'\installningar.png')
    for key, val in (('sök', 'duckduckgo'), ('sök', 'google'), ('minne', 'generös'), ('återställ', 'av'), ('klocka', 'av'), ('favoriter', 'av'), ('formulär', 'av'), ('tema', 'mörkt'), ('flikar', 'två'), ('flikar', 'vänster')):
        pick(v, key, val); ok(f'{key} = {val} sparas', kept(key, val))
    pick(v, 'sajt', 'exempel.se'); ok('Shield slås på igen för en webbplats', kept('pausade', '') and not any(k[0] == 'sajt' for k in rows(v)))
    pick(v, 'shield', 'av'); ok('Shield av', kept('shield', 'av')); pick(v, 'shield', 'på'); ok('Shield på', kept('shield', 'på'))
    pick(v, 'tema', 'ljust'); pick(v, 'flikar', 'en'); v.key(0x24); top = rows(v)['sök', 'qwant'][2][1]; v.key(0x23); end = rows(v)['mapp', ''][2]; a = view(v)
    ok('End visar slutet', end[1] + end[3] <= a[1] + a[3]); v.key(0x24); ok('Home visar början', rows(v)['sök', 'qwant'][2][1] == top)
    v.key(0x28); v.key(0x28); v.key(0x20); ok('piltangent och blanksteg väljer', kept('sök', 'duckduckgo'), saved()['sök'])
    for _ in range(9): v.key(0x28)
    v.shot(shots + r'\installningar-tangent.png'); v.key(0x0d)
    folder_file = os.path.join(folder, 'prov-mapp.txt'); to = os.path.join(folder, 'mina filer'); os.makedirs(to); open(folder_file, 'w', encoding='utf-8').write(to); pick(v, 'hämtningar', ''); ok('mappen för nedladdningar sparas', saved()['hämtningar'] == to)
    v.go(here + '/ett'); until(lambda: v.title().startswith('ett'), 10); ok('adressfältet går vidare från sidan', v.title().startswith('ett')); v.do('back'); time.sleep(.4); ok('bakåt kommer till inställningarna', v.title().startswith('Inställningar')); v.do('forward'); ok('framåt', until(lambda: v.title().startswith('ett'), 8))
    p = page(port, '/ett'); p.js(f'document.cookie="prov=1;max-age=9999";(()=>{{let a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["hej"]));a.download="prov.txt";document.body.append(a);a.click()}})()', gesture=True)
    ok('filen hamnar i den valda mappen', until(lambda: os.path.exists(os.path.join(to, 'prov.txt')), 8))
    v.do('setup'); ok('sidan öppnas i en ny flik från en webbsida', until(lambda: tabs(v) == 2, 5)); v.do('switch', 0); v.do('setup'); time.sleep(2.5); ok('och återanvänds sedan', tabs(v) == 2)
    pick(v, 'historik', ''); ok('knappen öppnar historiken', v.title().startswith('Historik')); v.do('forget'); ok('all historik rensas', '/ett' not in open(os.path.join(folder, 'historik.txt'), encoding='utf-8').read()); v.do('setup')
    pick(v, 'webbdata', ''); ok('kakorna rensas', until(lambda: page(port, '/ett').js('document.cookie') == '', 8))
    ok('stängs utan fel', v.close() == 0)
    v = start(); ok('kvar efter omstart', saved()['sök'] == 'duckduckgo' and saved()['klocka'] == 'av'); v.do('setup'); ok('valen visas igen', value(v, 'sök') == 'duckduckgo')
    pick(v, 'webbdata', ''); ok('rensar även när ingen sida är öppen', until(lambda: any('about:blank' in x['url'] for x in pages(port)), 10)); v.close(); finish()

if part == 'cfnote':
    v = start(); v.key(0x1b, v.edit()); time.sleep(.4); x, y, wide, high = v.places()['cfnote', 0]; pt = lambda dx: (y + high // 2) << 16 | (x + dx)
    v.shot(shots + r'\cfnote.png'); u.SendMessageW(w.HANDLE(v.hwnd), 0x200, 0, pt(wide // 2)); v.shot(shots + r'\cfnote-over.png'); ok('länken får plats i fönstret', x > 0 and wide > 20, (x, y, wide, high))
    v.click(x - 30, y + high // 2); time.sleep(.5); ok('texten bredvid är ingen länk', ('cfnote', 0) in v.places(), v.title())
    v.click(x + wide // 2, y + high // 2); ok('länken på startsidan öppnar CF Note', until(lambda: v.title().startswith('CF Note'), 12), v.title()); p = page(port, 'cfnote.app'); ok('rätt adress över https', p.js('location.origin') == 'https://www.cfnote.app', p.js('location.href')); time.sleep(1.5); v.shot(shots + r'\cfnote-sida.png')
    v.do('new'); time.sleep(.5); v.key(0x1b, v.edit()); time.sleep(.3); [u.PostMessageW(w.HANDLE(v.hwnd), m, 0, pt(wide // 2)) for m in (0x207, 0x208)]; ok('mittenknappen öppnar i en flik bakom', until(lambda: len([k for k in v.places() if k[0] == 'flik']) == 3, 4) and ('cfnote', 0) in v.places())
    v.do('setup'); pick(v, 'cfnote', ''); ok('knappen under Om öppnar en ny flik', until(lambda: v.title().startswith('CF Note'), 12) and len([k for k in v.places() if k[0] == 'flik']) == 4, v.title())
    before = [x['url'] for x in pages(port)]; ok('VYRE letar inte själv efter nya versioner', not any('github.com' in x for x in before), before)
    v.do('setup'); pick(v, 'nyare', ''); ok('knappen under Om öppnar sidan med nya versioner', until(lambda: any(x['url'].startswith('https://github.com/CF-Digital-AB/VYRE/releases') for x in pages(port)), 15) and len([k for k in v.places() if k[0] == 'flik']) == 5, v.title()); v.close(); finish()

if part == 'sok':
    names = dict(qwant='qwant.com', duckduckgo='duckduckgo.com', google='google.com', bing='bing.com', yahoo='yahoo.com')
    v = start(); v.do('setup'); ok('ny profil börjar med Qwant', value(v, 'sök') == 'qwant')
    for e, site in names.items():
        v.do('setup'); pick(v, 'sök', e); v.do('new'); v.type('wikipedia sverige'); v.key(0x0d, v.edit())
        p = until(lambda: page(port, site), 12); hit = p and until(lambda: p.js('document.body&&/wikipedia\\.org/i.test(document.body.innerText+[...document.links].map(a=>a.href).join(" "))'), 14); time.sleep(1); v.shot(shots + rf'\sok-{e}.png')
        text = (p.js('location.host+" | "+document.title+" | "+document.body.innerText.slice(0,160).replace(/\\s+/g," ")') if p else 'ingen sida'); ok(f'{e} svarar', bool(p), text); print('     träffar syns:', bool(hit))
    v.close(); finish()

if part == 'utseende':
    ok_text = {}
    for lang in ('sv-SE', 'en-US', 'zh-CN', 'id-ID'):
        open(os.path.join(folder, 'installningar.txt'), 'w', encoding='utf-8').write(f'version=2\nspråk={lang}\ntema={"mörkt" if lang == "en-US" else "ljust"}\nflikar={"vänster" if lang == "zh-CN" else "en"}\n')
        v = start(); time.sleep(.6); v.shot(shots + rf'\start-{lang}.png'); v.do('menu'); time.sleep(.3); v.shot(shots + rf'\meny-{lang}.png', v.popup()); v.do('menu'); v.do('setup'); ok_text[lang] = v.title(); v.shot(shots + rf'\sprak-{lang}-1.png'); v.key(0x22); v.shot(shots + rf'\sprak-{lang}-2.png'); v.key(0x23); v.shot(shots + rf'\sprak-{lang}-3.png')
        if lang == 'id-ID':
            u.SetWindowPos(w.HANDLE(v.hwnd), None, 0, 0, 520, 700, 0x16); time.sleep(.3); v.key(0x24); v.shot(shots + r'\smal-1.png'); v.key(0x22); v.shot(shots + r'\smal-2.png'); r = rows(v); ok('allt får plats i ett smalt fönster', all(a[2][0] >= 0 and a[2][0] + a[2][2] <= 520 for a in r.values()))
            pick(v, 'språk', 'en-US'); ok('språket byts direkt', v.title() == 'Settings – VYRE', v.title())
        v.close()
    ok('fyra språk', list(ok_text.values()) == ['Inställningar – VYRE', 'Settings – VYRE', '设置 – VYRE', 'Setelan – VYRE'], ok_text)
    v = start(private=True); v.do('setup'); ks = {k[0] for k in rows(v)}; ok('privat fönster saknar historik och tillägg', not ks & {'historik', 'tillägg', 'mapp', 'formulär'} and 'webbdata' in ks); v.close(); finish()
