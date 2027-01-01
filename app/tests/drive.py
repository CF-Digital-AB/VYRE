"""Styr VYRE i tester utan att röra mus och tangentbord.

Fungerar bara mot ett fönster som startats med --profil. Då har fönstret ett
eget klassnamn och tar emot kommandon som meddelanden.
"""
import atexit, ctypes, ctypes.wintypes as w, json, os, struct, subprocess, time, zlib
u, g, k = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('gdi32'), ctypes.WinDLL('kernel32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.FindWindowW.restype = u.GetDC.restype = w.HANDLE
u.GetWindowLongPtrW.restype = ctypes.c_longlong
for f in (g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = w.HANDLE
g.CreateCompatibleBitmap.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_int]
g.CreateCompatibleDC.argtypes = [w.HANDLE]; g.SelectObject.argtypes = [w.HANDLE, w.HANDLE]
g.GetDIBits.argtypes = [w.HANDLE, w.HANDLE, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
g.DeleteObject.argtypes = g.DeleteDC.argtypes = [w.HANDLE]
u.PrintWindow.argtypes = [w.HANDLE, w.HANDLE, w.UINT]; u.ReleaseDC.argtypes = [w.HANDLE, w.HANDLE]; u.GetDC.argtypes = [w.HANDLE]
u.SendMessageTimeoutW.argtypes = [w.HANDLE, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, ctypes.c_void_p]
u.PostMessageW.argtypes = [w.HANDLE, w.UINT, w.WPARAM, w.LPARAM]
k.OpenProcess.restype = w.HANDLE; k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
DO = dict(new=1, close=2, reopen=3, next=4, before=5, field=6, find=7, mark=8, reload=9, back=10, forward=11, full=12, game=16, menu=17,
          memory=19, free=20, theme=22, pause=23, shield=24, wipe=26, setup=27, past=37, forget=25, extras=28, add=29, tabs=30, copy=40, keep=41, mute=42, only=44, group=46, out=47,
          fold=60, name=61, color=62, fill=63, empty=64, dissolve=65, shut=66, switch=1000, places=1001, state=1002, extra=2000, into=5000)


def class_name(folder, private=False):
    n = 7
    for b in folder.encode(): n = (n * 131 + b) % 4294967291
    return f'VYRE8.{"Privat" if private else "Main"}.{n}'


def png(path, width, height, bgra):
    raw = bytearray()
    for y in range(height):
        line = bgra[y * width * 4:(y + 1) * width * 4]
        rgb = bytearray(width * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = line[2::4], line[1::4], line[0::4]
        raw += b'\0' + rgb
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw), 3)) + chunk(b'IEND', b''))


class Vyre:
    def __init__(self, exe, folder, *args, port=0, private=False, wait=10):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.name = folder, class_name(folder, private)
        env = dict(os.environ)
        if port: env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = f'--remote-debugging-port={port}'
        self.port, self.began = port, time.perf_counter()
        quiet = subprocess.STARTUPINFO(dwFlags=1, wShowWindow=4)  # visa fönstret utan att ta fokus från den som arbetar
        self.process = subprocess.Popen([exe, '--profil', folder, *(['--privat'] if private else []), *args], env=env, startupinfo=quiet)
        atexit.register(lambda p=self.process: p.poll() is None and p.kill())
        self.hwnd = 0
        while time.perf_counter() - self.began < wait:
            h = u.FindWindowW(self.name, None)
            if h and u.IsWindowVisible(w.HANDLE(h)): self.hwnd = h; break
            time.sleep(.002)
        self.shown = time.perf_counter() - self.began
        if not self.hwnd: self.process.kill(); raise RuntimeError('inget fönster')

    def do(self, name, value=0, timeout=5000, more=0):
        # Fönstret svarar 0 när det är mitt i något annat. Vanliga klick och
        # tangenter väntar i kön, men ett skickat meddelande får frågas om.
        out = ctypes.c_ulonglong()
        for _ in range(100):
            assert u.SendMessageTimeoutW(self.hwnd, 0x8004, DO[name] + more, value, 2, timeout, ctypes.byref(out)), f'{name}: ' + ('svarar inte' if self.process.poll() is None else f'programmet har slutat med kod {self.process.returncode}')
            if out.value: return
            time.sleep(.02)
        raise AssertionError(f'{name}: togs inte emot')

    def alive(self):
        return bool(u.SendMessageTimeoutW(self.hwnd, 0, 0, 0, 2, 3000, None))

    def post(self, msg, wp=0, lp=0): u.PostMessageW(self.hwnd, msg, wp, lp)

    def click(self, x, y, button='left'):
        lp = (y << 16) | (x & 0xffff)
        down, up = {'left': (0x201, 0x202), 'right': (0x204, 0x205), 'middle': (0x207, 0x208)}[button]
        self.post(0x200, 0, lp); self.post(down, 1, lp); self.post(up, 0, lp); time.sleep(.15)

    def key(self, vk, target=None): u.PostMessageW(target or self.hwnd, 0x100, vk, 1); time.sleep(.1)

    def edit(self):
        u.FindWindowExW.restype = w.HANDLE
        return u.FindWindowExW(w.HANDLE(self.hwnd), None, 'EDIT', None)

    def type(self, text):
        for c in text: u.PostMessageW(self.edit(), 0x102, ord(c), 1)
        time.sleep(.2)

    def go(self, text):
        self.do('field'); u.SendMessageTimeoutW(self.edit(), 0xb1, 0, -1, 2, 1000, None)
        self.type(text); self.key(13, self.edit())

    def title(self):
        b = ctypes.create_unicode_buffer(600); u.GetWindowTextW(w.HANDLE(self.hwnd), b, 600); return b.value

    def shot(self, path, hwnd=None):
        h = w.HANDLE(hwnd or self.hwnd); r = w.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        W, H = r.right - r.left, r.bottom - r.top
        dc = u.GetDC(None); mem = g.CreateCompatibleDC(dc); bmp = g.CreateCompatibleBitmap(dc, W, H); old = g.SelectObject(mem, bmp)
        u.PrintWindow(h, mem, 2)
        head = struct.pack('<IiiHHIIiiII', 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0); data = ctypes.create_string_buffer(W * H * 4)
        g.GetDIBits(mem, bmp, 0, H, data, ctypes.create_string_buffer(head, 44), 0)
        g.SelectObject(mem, old); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
        png(path, W, H, data.raw)

    def places(self):
        """Var allt finns just nu: {('flik', 0): (x, y, bredd, höjd), ...}"""
        self.do('places'); out = {}
        for l in open(os.path.join(self.folder, 'lage.txt'), encoding='utf-8'):
            n, i, *a = l.split(); out[n, int(i)] = tuple(map(int, a))
        return out

    def hit(self, name, number=0, button='left', dx=None):
        x, y, wide, high = self.places()[name, number]; self.click(x + (wide // 2 if dx is None else dx), y + high // 2, button)

    def box(self):
        """Tilläggets ruta, om den syns."""
        h = u.FindWindowW(self.name + '.Ruta', None)
        return h if h and u.IsWindowVisible(w.HANDLE(h)) else 0

    def popup(self):
        """Menyn eller förslagen, om någon av dem syns."""
        h = u.FindWindowW(self.name + '.Panel', None)
        return h if h and u.IsWindowVisible(w.HANDLE(h)) else 0

    def close(self, wait=8):
        self.post(0x10)
        try: self.process.wait(wait); return self.process.returncode
        except subprocess.TimeoutExpired: self.process.kill(); return 'hängde'


class MemoryInfo(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('faults', w.DWORD)] + [(n, ctypes.c_size_t) for n in ('peak_ws', 'ws', 'a', 'b', 'c', 'd', 'pagefile', 'peak_pagefile', 'private', 'private_ws', 'shared')]


def tree(pid):
    """Som tree_once, men frågar igen om Windows inte kunde ge hela listan."""
    for _ in range(20):
        found = tree_once(pid)
        if found: return found
        time.sleep(.02)
    return []


def tree_once(pid):
    """Alla processer under pid, även de som WebView2 startar."""
    class E(ctypes.Structure): _fields_ = [('size', w.DWORD), ('u', w.DWORD), ('pid', w.DWORD), ('h', ctypes.c_size_t), ('m', w.DWORD), ('t', w.DWORD), ('parent', w.DWORD), ('p', ctypes.c_long), ('f', w.DWORD), ('exe', ctypes.c_wchar * 260)]
    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    s = w.HANDLE(k.CreateToolhelp32Snapshot(2, 0)); e = E(); e.size = ctypes.sizeof(E); all_ = []
    ok = k.Process32FirstW(s, ctypes.byref(e))
    while ok: all_.append((e.pid, e.parent, e.exe)); ok = k.Process32NextW(s, ctypes.byref(e))
    k.CloseHandle(s)
    ids, grew = {pid}, True
    while grew:
        more = {p for p, q, _ in all_ if q in ids} - ids
        ids |= more; grew = bool(more)
    return [(p, x) for p, _, x in all_ if p in ids]


def usage(pid):
    """(privat arbetsminne i MB, privat minne i MB, processer, CPU-sekunder)"""
    ws = private = 0; cpu = 0.0; n = 0
    for p, _ in tree(pid):
        h = k.OpenProcess(0x1000, False, p)
        if not h: continue
        m = MemoryInfo(); m.cb = ctypes.sizeof(m)
        if k.K32GetProcessMemoryInfo(w.HANDLE(h), ctypes.byref(m), m.cb): ws += m.private_ws; private += m.private; n += 1
        t = [w.FILETIME() for _ in range(4)]
        if k.GetProcessTimes(w.HANDLE(h), *[ctypes.byref(x) for x in t]): cpu += sum((x.dwHighDateTime << 32 | x.dwLowDateTime) / 1e7 for x in t[2:])
        k.CloseHandle(w.HANDLE(h))
    return round(ws / 1048576, 1), round(private / 1048576, 1), n, round(cpu, 2)


class Page:
    """En sida genom webbmotorns felsökningsport. Används bara i tester."""
    def __init__(self, url):
        import base64, socket
        host, path = url[5:].split('/', 1); name, port = host.split(':')
        self.s = socket.create_connection((name, int(port)), 10); self.n = 0; self.left = b''; self.events = []
        self.s.sendall(f'GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n'.encode())
        while b'\r\n\r\n' not in self.left: self.left += self.s.recv(4096)
        self.left = self.left.split(b'\r\n\r\n', 1)[1]

    def take(self, n):
        while len(self.left) < n:
            more = self.s.recv(65536)
            if not more: raise ConnectionError('sidan stängdes')
            self.left += more
        out, self.left = self.left[:n], self.left[n:]; return out

    def receive(self):
        text = b''
        while True:
            a, b = self.take(2); n = b & 127
            if n == 126: n = struct.unpack('>H', self.take(2))[0]
            elif n == 127: n = struct.unpack('>Q', self.take(8))[0]
            data = self.take(n)
            if a & 15 == 8: raise ConnectionError('sidan stängdes')
            if a & 15 in (0, 1): text += data
            if a & 128 and a & 15 in (0, 1): return json.loads(text)

    def call(self, method, timeout=15, **params):
        self.n += 1; me = self.n
        d = json.dumps({'id': me, 'method': method, 'params': params}).encode(); mask = os.urandom(4)
        size = bytes([128 | len(d)]) if len(d) < 126 else b'\xfe' + struct.pack('>H', len(d)) if len(d) < 65536 else b'\xff' + struct.pack('>Q', len(d))
        self.s.sendall(b'\x81' + size + mask + bytes(c ^ mask[i & 3] for i, c in enumerate(d)))
        self.s.settimeout(timeout)
        while True:
            m = self.receive()
            if m.get('id') == me:
                if 'error' in m: raise RuntimeError(m['error'])
                return m['result']
            self.events.append(m)

    def js(self, source, gesture=False, timeout=15):
        r = self.call('Runtime.evaluate', timeout, expression=source, returnByValue=True, awaitPromise=True, userGesture=gesture)
        if 'exceptionDetails' in r: raise RuntimeError(r['exceptionDetails'].get('exception', {}).get('description', 'fel'))
        return r['result'].get('value')

    def close(self): self.s.close()


def at_desk():
    """False when the computer is locked or shows its screen saver. Extensions are told so, and a vault locks."""
    u.OpenInputDesktop.restype = w.HANDLE; desk = u.OpenInputDesktop(0, False, 1)
    if not desk: return False
    name = ctypes.create_unicode_buffer(99); u.GetUserObjectInformationW(desk, 2, name, 198, None); u.CloseDesktop(desk); return name.value == 'Default'


def pages(port):
    import urllib.request
    try: return [x for x in json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list', timeout=5)) if x['type'] == 'page']
    except OSError: return []


def page(port, part, wait=15):
    end = time.time() + wait
    while time.time() < end:
        for x in pages(port):
            if part in x['url']: return Page(x['webSocketDebuggerUrl'])
        time.sleep(.1)
    raise RuntimeError(f'{part} öppnades inte')


def until(test, wait=15, step=.1):
    end = time.time() + wait
    while time.time() < end:
        v = test()
        if v: return v
        time.sleep(step)
    return False


def server(routes):
    """En lokal webbplats. routes är en ordlista eller en funktion från sökväg till HTML."""
    import http.server, threading
    seen = []
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        def do_GET(self):
            seen.append(self.path); body = routes(self.path) if callable(routes) else routes.get(self.path.split('?')[0])
            code = 200 if body is not None else 404; body = body if isinstance(body, bytes) else (body or 'saknas').encode()
            self.send_response(code); self.send_header('Content-Type', 'application/octet-stream' if self.path.endswith('.bin') else 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1], seen


def open_saved(path, wait=3):
    """Öppnar en fil som VYRE kan vara mitt i att byta ut. Då säger Windows nej en kort stund, eller att den saknas."""
    began = time.time()
    while True:
        try: return open(path, encoding='utf-8')
        except PermissionError:
            if time.time() > began + wait: raise
        except FileNotFoundError:
            # Den förra kopian ligger kvar bredvid när filen byts. Annars finns den inte alls.
            if time.time() > began + min(wait, .5) or not os.path.exists(path + '.gammal'): raise
        time.sleep(.02)


def saved_tabs(folder):
    try: lines = open_saved(os.path.join(folder, 'flikar.txt')).read().split('\n')
    except OSError: return []
    return [l.split('\t') for l in lines if l.startswith('flik\t')]
