"""Riktiga webbplatser. python web_check.py VYRE.exe arbetsmapp youtube|shield|spel
Varje del har egen profil och port, så de kan köras samtidigt."""
import shutil, sys
from drive import *
exe, base, part = sys.argv[1:4]; folder = os.path.join(base, 'web-' + part); shutil.rmtree(folder, ignore_errors=True)
cdp = {'youtube': 9421, 'shield': 9422, 'spel': 9423}[part]; good = bad = 0; shots = os.path.join(base, 'shots'); os.makedirs(shots, exist_ok=True)
def ok(name, v, note=''):
    global good, bad
    print(f'{"ok   " if v else "FEL  "}{name} {note}', flush=True)
    if v: good += 1
    else: bad += 1

if part == 'youtube':
    v = Vyre(exe, folder, 'https://www.youtube.com/watch?v=aqz-KE-bpKQ', port=cdp)
    p = page(cdp, 'youtube.com', 20); time.sleep(3)
    # Frågan om kakor: välj alltid nej.
    no = "[...document.querySelectorAll('button')].find(b=>/^(Avvisa alla|Reject all|Avböj alla)$/.test((b.innerText||b.ariaLabel||'').trim()))"
    if until(lambda: p.js(f'!!{no}'), 5): p.js(f'{no}.click()', True); time.sleep(4); print('     kakor: nej')
    try: p.js('1')
    except (OSError, ConnectionError): p = page(cdp, 'youtube.com/watch')
    vid = "document.querySelector('.html5-video-player video')"
    ok('spelaren finns', until(lambda: p.js(f'!!{vid}'), 15))
    p.js(f"{vid}.muted=true;{vid}.play().catch(()=>0)", True)
    ok('videon spelar', until(lambda: p.js(f'{vid}.currentTime>2&&!{vid}.paused'), 20), p.js(f'{vid}.videoWidth+"x"+{vid}.videoHeight'))
    ok('ingen reklam visas', not p.js("!!document.querySelector('.ad-showing')"))
    ok('spelardata är utan reklam', p.js("!window.ytInitialPlayerResponse||!('adPlacements' in ytInitialPlayerResponse)&&!('adSlots' in ytInitialPlayerResponse)"))
    a = p.js(f"[{vid}.currentTime,{vid}.getVideoPlaybackQuality().totalVideoFrames,{vid}.getVideoPlaybackQuality().droppedVideoFrames]"); c0 = usage(v.process.pid)[3]; time.sleep(10)
    b = p.js(f"[{vid}.currentTime,{vid}.getVideoPlaybackQuality().totalVideoFrames,{vid}.getVideoPlaybackQuality().droppedVideoFrames]"); m = usage(v.process.pid)
    ok('jämn uppspelning', b[0] - a[0] > 9 and b[2] - a[2] < 10, f'{b[1]-a[1]} bilder på 10 s, {b[2]-a[2]} tappade, processor {round((m[3]-c0)*10,1)} % av en kärna, minne {m[0]} MB')
    v.shot(shots + r'\youtube.png')
    p.js("document.querySelector('.ytp-fullscreen-button').click()", True); time.sleep(1.5); r = w.RECT(); u.GetWindowRect(w.HANDLE(v.hwnd), ctypes.byref(r))
    ok('helskärm fyller bildskärmen', (r.right - r.left, r.bottom - r.top) == (u.GetSystemMetrics(0), u.GetSystemMetrics(1)), f'{r.right-r.left}x{r.bottom-r.top}'); v.shot(shots + r'\youtube-full.png')
    p.js('document.exitFullscreen()'); time.sleep(1); u.GetWindowRect(w.HANDLE(v.hwnd), ctypes.byref(r)); ok('helskärm lämnas', r.right - r.left < u.GetSystemMetrics(0))
    p.js(f'{vid}.muted=false;{vid}.volume=0.01'); time.sleep(2); v.do('new'); time.sleep(14); t0 = p.js(f'{vid}.currentTime'); time.sleep(1.5)
    ok('ljudet fortsätter i en dold flik', p.js(f'{vid}.currentTime') > t0 + 1); p.close()
elif part == 'shield':
    port, seen = server({'/': '<title>Prov</title>'}); v = Vyre(exe, folder, f'http://127.0.0.1:{port}/', port=cdp); p = page(cdp, f':{port}'); until(lambda: v.title().startswith('Prov')); time.sleep(.3)
    get = lambda x: p.js(f"fetch('{x}',{{mode:'no-cors'}}).then(()=>'hämtad',()=>'stoppad')")
    st = lambda x: p.js(f"new Promise(r=>{{const s=document.createElement('script');s.src='{x}';s.onload=()=>r('hämtad');s.onerror=()=>r('stoppad');document.head.append(s)}})")
    for x in ('https://securepubads.g.doubleclick.net/tag/js/gpt.js', 'https://www.google-analytics.com/analytics.js', 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'): ok('stoppas: ' + x[8:50], st(x) == 'stoppad')
    ok('vanligt innehåll hämtas', get('https://www.wikipedia.org/portal/wikipedia.org/assets/img/Wikipedia-logo-v2.png') == 'hämtad')
    p.close(); v.do('pause'); time.sleep(1); p = page(cdp, f':{port}'); ok('Shield pausas för sidan', st('https://www.google-analytics.com/analytics.js') == 'hämtad'); p.close()
    v.do('pause'); time.sleep(1); p = page(cdp, f':{port}'); ok('Shield är på igen', st('https://www.google-analytics.com/analytics.js') == 'stoppad'); p.close()
    v.go('https://www.aftonbladet.se/'); time.sleep(9); v.shot(shots + r'\shield.png'); m = usage(v.process.pid); print('     aftonbladet.se:', ascii(v.title()), m[0], 'MB'); ok('nyhetssidan öppnas', 'Aftonbladet' in v.title())
    v.do('menu'); time.sleep(.3); v.shot(shots + r'\shield-meny.png', v.popup())
else:
    v = Vyre(exe, folder, 'https://webglsamples.org/aquarium/aquarium.html', port=cdp); p = page(cdp, 'aquarium'); time.sleep(6)
    info = p.js("(()=>{const g=document.createElement('canvas').getContext('webgl2');const e=g&&g.getExtension('WEBGL_debug_renderer_info');return g?g.getParameter(e?e.UNMASKED_RENDERER_WEBGL:g.RENDERER):''})()")
    ok('WebGL 2 på grafikkortet', 'Radeon' in (info or ''), info or '')
    fps = p.js("new Promise(r=>{let n=0,t=performance.now();const f=()=>{n++;const d=performance.now()-t;d<4000?requestAnimationFrame(f):r(n*1000/d)};requestAnimationFrame(f)})"); ok('3D-rörelse', fps > 50, f'{fps:.0f} bilder/s'); v.shot(shots + r'\webgl.png')
    v.do('game'); time.sleep(1); r = w.RECT(); u.GetWindowRect(w.HANDLE(v.hwnd), ctypes.byref(r)); ok('spelläget fyller skärmen', r.right - r.left == u.GetSystemMetrics(0) and p.js('innerHeight') >= u.GetSystemMetrics(1) - 1)
    fps = p.js("new Promise(r=>{let n=0,t=performance.now();const f=()=>{n++;const d=performance.now()-t;d<4000?requestAnimationFrame(f):r(n*1000/d)};requestAnimationFrame(f)})"); ok('3D i spelläge', fps > 50, f'{fps:.0f} bilder/s'); v.shot(shots + r'\spel.png'); v.do('game'); time.sleep(.5)
    ok('WebGPU', p.js("navigator.gpu?navigator.gpu.requestAdapter().then(a=>!!a):false")); ok('WebAssembly, SharedWorker och WebRTC', p.js("typeof WebAssembly=='object'&&typeof SharedWorker=='function'&&typeof RTCPeerConnection=='function'"))
    ok('spelkontroll', p.js("typeof navigator.getGamepads=='function'"))
    drm = p.js("(async()=>{const o=[];for(const k of ['com.widevine.alpha','com.microsoft.playready.recommendation'])try{await navigator.requestMediaKeySystemAccess(k,[{initDataTypes:['cenc'],videoCapabilities:[{contentType:'video/mp4;codecs=\"avc1.640028\"'}]}]);o.push(k)}catch(e){}return o.join(' ')})()"); ok('skyddad film (Netflix med flera)', bool(drm), drm)
    codec = p.js("['video/mp4;codecs=\"avc1.640028\"','video/webm;codecs=\"vp9\"','video/mp4;codecs=\"av01.0.08M.08\"','video/mp4;codecs=\"hvc1.1.6.L120.90\"','audio/mp4;codecs=\"mp4a.40.2\"'].filter(x=>MediaSource.isTypeSupported(x)).map(x=>x.split('\"')[1]).join(' ')"); ok('filmformat', 'avc1' in codec and 'av01' in codec, codec); p.close()
ok('fönstret svarar', v.alive()); ok('stängs rent', v.close() == 0); print(f'{part}: {good} ok, {bad} fel'); sys.exit(bad > 0)
