"""Use the built browser the way a person does, in a real window, and check what happens.

    python3 tools/window_test.py linux build/linux-x64/vyre
    python3 tools/window_test.py macos build/macos-arm64/VYRE.app

Every check prints a line that starts with "ok" or "FEL". The exit code is 1 if anything failed. Pictures and what the
program wrote are in build/window-test. All pages come from this computer, and the profile is a new temporary folder.

On Linux the test brings its own screen. It needs xvfb, xdotool, openbox, dbus-run-session and ImageMagick, and gdb for
crashes. On macOS it takes over the mouse and the keyboard for about three minutes.
"""
import argparse
import hashlib
import http.server
import itertools
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

import ci_report

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "build/window-test"
INSIDE = "VYRE_WINDOW_TEST"
# The commands in app/src/actions.blood that a test may leave in order.txt.
DO = dict(field=6, full=12, pause=23, only=44, group=46, places=1001, state=1002)
# A server that Shield knows. The build workflow lets the name lead to this computer.
KNOWN = "annons.adform.net"
GREEN = (0x2f, 0x7d, 0x5b)
FILE = b"".join(hashlib.sha256(b"%d" % i).digest() for i in range(9000))
MIDDLE_SECONDS = 150


class Missing(Exception):
    """Something that had to be there did not come."""


class Stuck(Exception):
    """The program runs but does not answer."""


def until(test, wait=6.0, step=0.05):
    end = time.monotonic() + wait
    while True:
        value = test()
        if value or time.monotonic() >= end:
            return value
        time.sleep(step)


# ------------------------------------------------------------- The site
# A page asks its server for something to run, over and over, so that the test can look inside it.
RING = """<script>(()=>{const id=%d;const ring=async()=>{try{const t=await(await fetch('/ring/'+id,{cache:'no-store'})).text();
if(t){const m=JSON.parse(t);let v;try{v=await(0,eval)(m.code)}catch(e){v='error: '+e}
await fetch('/svar/'+id+'/'+m.n,{method:'POST',body:JSON.stringify(v===undefined?null:v)})}}catch(e){}setTimeout(ring,60)};ring()})()</script>"""
STYLE = """<style>html{background:#2f7d5b;color:#fff;font:18px sans-serif}body{margin:0}
body>*{position:absolute;left:40px}a{color:#fff}</style>"""
PLAIN = """<h1 style="top:20px">%s</h1><a id=a href="/lank" target=_blank style="top:110px">A link to a new window</a>
<a id=fil href="/fil" style="top:160px">A file</a><button id=full style="top:210px"
onclick="document.documentElement.requestFullscreen()">Full screen</button>"""
PAGES = {
    "/foralder": """<button id=b style="top:40px" onclick="w=open('/barn','x','width=300,height=200')">Open</button>
<script>onmessage=e=>document.title='Svar '+e.data</script>""",
    "/tom": """<button id=t style="top:40px" onclick="w=window.open('about:blank#https://bank.example/');w.document.body.innerHTML='Not the bank'">Open</button>""",
    "/barn": "<script>opener&&opener.postMessage('hej','*');setTimeout(()=>close(),900)</script>",
    "/form": """<form action="/sokt" style="top:40px"><input id=q name=q size=30></form>
<textarea id=t style="top:120px" rows=4 cols=40></textarea>""",
    "/lang": """<div style="top:0;width:10px;height:9000px"></div><p style="top:5000px">Here is the needle in the haystack</p>""",
}


class Page:
    def __init__(self, number, url, path):
        self.number, self.url, self.path = number, url, path
        self.waiting, self.answers, self.heard, self.asked = [], {}, 0.0, itertools.count(1)

    def alive(self):
        return time.monotonic() - self.heard < 1.6

    def ask(self, code):
        n = next(self.asked)
        self.waiting.append({"n": n, "code": code})
        return n

    def js(self, code, wait=5.0):
        n = self.ask(code)
        if not until(lambda: n in self.answers, wait):
            raise Missing(f"the page {self.path} does not answer")
        return self.answers[n]


class Site:
    def __init__(self, folder):
        self.seen, self.pages, self.numbers, self.knocks = [], {}, itertools.count(1), 0
        # While the gate is shut, a slow page has been asked for but does not come.
        self.gate = threading.Event()
        self.gate.set()
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                site.answer(self)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                _, _, page, n = self.path.split("/")
                site.pages[int(page)].answers[int(n)] = json.loads(body)
                self.reply(b"")

            def reply(self, body, kind="text/plain", code=200, **more):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                for name, value in more.items():
                    self.send_header(name.replace("_", "-"), value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def server_bind(self):
                # The usual one looks up the name of the computer. macOS then asks
                # about the local network, with a panel in front of the window.
                socketserver.TCPServer.server_bind(self)
                self.server_name, self.server_port = self.server_address[:2]

            def handle_error(self, request, client_address):
                pass  # A browser hangs up whenever it likes.

        class Six(Server):
            address_family = socket.AF_INET6

        server = Server(("127.0.0.1", 0), Handler)
        self.port = server.server_address[1]
        servers = [server]
        try:
            servers.append(Six(("::1", self.port), Handler))  # "localhost" is often this one
        except OSError:
            pass
        self.false_port = 0
        if shutil.which("openssl"):
            # A certificate that nobody has a reason to trust.
            key, cert = folder / "false.key", folder / "false.crt"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "2",
                            "-subj", "/CN=127.0.0.1"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)

            class False_(Server):
                def get_request(self):
                    connection, address = super().get_request()
                    site.knocks += 1
                    return context.wrap_socket(connection, server_side=True, do_handshake_on_connect=False), address

            servers.append(False_(("127.0.0.1", 0), Handler))
            self.false_port = servers[-1].server_address[1]
        for s in servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()
        # Two sites, for a browser.
        self.here, self.there = f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"
        try:
            self.known = socket.gethostbyname(KNOWN) == "127.0.0.1"
        except OSError:
            self.known = False

    def alive(self, after=0, **what):
        """The newest page that still asks for something to run."""
        return next((p for p in reversed(list(self.pages.values())) if p.number > after and p.alive() and all(getattr(p, k) == v for k, v in what.items())), None)

    def count(self, path):
        return self.seen.count(path)

    def page(self, path, after=0, wait=5.0):
        """The page with this path. `after` leaves out those that were there before a new load."""
        found = until(lambda: self.alive(after, path=path), wait)
        if not found:
            raise Missing(f"the page {path} does not run")
        return found

    def answer(self, to):
        path = to.path
        if path.startswith("/ring/"):
            page = self.pages[int(path[6:])]
            page.heard = time.monotonic()
            to.reply(json.dumps(page.waiting.pop(0)).encode() if page.waiting else b"")
            return
        self.seen.append(path)
        plain = path.split("?")[0]
        if plain in ("/trog", "/haller"):
            self.gate.wait(20)
        if plain in ("/ikon.png", "/egen.png"):
            to.reply(ci_report.write_png(16, 16, [b"\xe6\x56\x44" * 16] * 16, 2), "image/png")
        elif plain == "/fil":
            to.reply(FILE, "application/octet-stream", Content_Disposition='attachment; filename="rapport.bin"')
        elif plain == "/omdirigering":
            to.reply(b"", code=302, Location="/framme")
        elif plain.endswith(".js"):
            to.reply(f"window.{plain[1:-3]}=1".encode(), "text/javascript")
        elif plain == "/drojer":
            time.sleep(20)  # The user has long been gone.
        elif plain == "/favicon.ico":
            to.reply(b"", code=404)
        else:
            page = Page(next(self.numbers), f"http://{to.headers.get('Host')}{path}", path)
            self.pages[page.number] = page
            name = plain[1:].capitalize()
            body = PAGES.get(plain, PLAIN % name)
            if plain == "/annons":
                body += f'<script src="http://127.0.0.1:{self.port}/egen.js"></script><script src="/vanlig.js"></script>'
                body += f'<link rel=icon sizes=32x32 href="http://127.0.0.1:{self.port}/egen.png">'
                if self.known:
                    body += f'<script src="http://{KNOWN}:{self.port}/inbyggd.js"></script>'
            text = f"<!doctype html><meta charset=utf-8><title>{name}</title><link rel=icon href=/ikon.png>{STYLE}{RING % page.number}{body}"
            to.reply(text.encode(), "text/html; charset=utf-8")


# ------------------------------------------------------------- Linux: screen, mouse and keyboard
class X11:
    shortcut = "ctrl"
    names = {"Enter": "Return", ",": "comma"}

    def __init__(self):
        self.window, self.inset = "", (0, 0)
        self.keeper = subprocess.Popen(["openbox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not until(lambda: self.tool("get_desktop"), 5):
            print("     openbox did not start in time")
        # It answers before it is ready to show windows.
        time.sleep(1.5)

    def tool(self, *args):
        try:
            return subprocess.run(["xdotool", *map(str, args)], capture_output=True, text=True, timeout=5).stdout.strip()
        except subprocess.TimeoutExpired:
            return ""

    def numbers(self, *args):
        return {k: int(v) for k, _, v in (s.partition("=") for s in self.tool(*args).split("\n")) if v.lstrip("-").isdigit()}

    def frame(self, window=None):
        g = self.numbers("getwindowgeometry", "--shell", window or self.window)
        return (g["X"], g["Y"], g["WIDTH"], g["HEIGHT"]) if "WIDTH" in g else None

    def find(self, pid):
        """The largest visible window of the program."""
        frames = {w: self.frame(w) for w in self.tool("search", "--onlyvisible", "--pid", pid).split()}
        frames = {w: f for w, f in frames.items() if f and f[2] > 200}
        self.window = max(frames, key=lambda w: frames[w][2] * frames[w][3], default="")
        return bool(self.window)

    def screen(self):
        return tuple(map(int, self.tool("getdisplaygeometry").split()))

    def front(self, _pid):
        self.tool("windowactivate", self.window)
        until(lambda: self.tool("getactivewindow") == self.window, 2)

    def at(self, x, y):
        return "mousemove", "--window", self.window, round(x + self.inset[0]), round(y + self.inset[1])

    def move(self, x, y):
        self.tool(*self.at(x - 3, y - 2), *self.at(x, y))

    def click(self, x, y, button=1):
        self.tool(*self.at(x - 3, y - 2), *self.at(x, y), "sleep", "0.04", "click", button)

    def wheel(self, down):
        self.tool("click", "--repeat", abs(down), "--delay", 30, 5 if down > 0 else 4)

    def press(self, keys):
        self.tool("key", "+".join(self.names.get(k, k) for k in keys.split("+")))

    def type(self, text):
        self.tool("type", "--delay", "15", text)

    def name(self):
        return self.tool("getwindowname", self.window)

    def resize(self, wide, high):
        self.tool("windowsize", self.window, wide, high)

    def quit(self, first):
        """The first time with the button in the corner, then the way the window manager does it."""
        if first:
            self.click(self.frame()[2] - 2 * self.inset[0] - 23, 20)
        else:
            self.press("alt+F4")

    def shot(self, path):
        subprocess.run(["import", "-window", "root", path], timeout=10, stderr=subprocess.DEVNULL)

    def points(self, x, y, wide, high):
        """The colours in a part of the window."""
        self.move(x, y)
        at = self.numbers("getmouselocation", "--shell")
        part = f"{wide}x{high}+{at['X']}+{at['Y']}"
        self.move(x, y + high + 40)
        data = subprocess.run(["import", "-window", "root", "-crop", part, "-depth", "8", "rgb:-"],
                              capture_output=True, timeout=10).stdout
        return list(zip(data[0::3], data[1::3], data[2::3]))

    def around(self):
        return ""

    def hidden(self, pid):
        return ", ".join(f"{w} {self.frame(w)} {self.tool('getwindowname', w)!r}" for w in self.tool("search", "--pid", pid).split())

    def stop(self):
        self.keeper.terminate()


# ------------------------------------------------------------- macOS: screen, mouse and keyboard
# 1 and 16 leave out windows that do not show and the desktop. The answer has the front window first.
JXA = """ObjC.import('Cocoa');ObjC.import('CoreGraphics');
function windows(){const r=$.CGWindowListCopyWindowInfo(17,0);let l;try{l=ObjC.deepUnwrap(ObjC.castRefToObject(r))}catch(e){l=ObjC.deepUnwrap(r)}
return l.map(w=>({id:w.kCGWindowNumber,pid:w.kCGWindowOwnerPID,owner:w.kCGWindowOwnerName||'',layer:w.kCGWindowLayer,name:w.kCGWindowName||'',
x:w.kCGWindowBounds.X,y:w.kCGWindowBounds.Y,w:w.kCGWindowBounds.Width,h:w.kCGWindowBounds.Height}))}
function run(argv){let out=null,ox=0,oy=0;const post=e=>$.CGEventPost(0,e);
for(const s of JSON.parse(argv[0])){const k=s[0];
if(k=='wait')delay(s[1]);
else if(k=='from'){ox=s[1];oy=s[2]}
else if(k=='mouse'){const e=$.CGEventCreateMouseEvent(null,s[1],{x:ox+s[2],y:oy+s[3]},s[4]);if(s[1]!=5)$.CGEventSetIntegerValueField(e,1,1);post(e)}
else if(k=='key'){const e=$.CGEventCreateKeyboardEvent(null,s[1],s[2]);$.CGEventSetFlags(e,s[3]);post(e)}
else if(k=='wheel')post($.CGEventCreateScrollWheelEvent2(null,1,1,s[1],0,0));
else if(k=='front')$.NSRunningApplication.runningApplicationWithProcessIdentifier(s[1]).activateWithOptions(3);
else if(k=='who')out=$.NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier;
else if(k=='screen'){const f=$.NSScreen.mainScreen.frame;out=[f.size.width,f.size.height]}
else if(k=='windows')out=windows()}
return JSON.stringify(out)}"""
# The places of the keys on a keyboard from the United States, and the flags of the keys that are held.
CODES = {c: n for n, c in enumerate("asdfhgzxcv")} | {
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25,
    "7": 26, "-": 27, "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35, "Enter": 36, "l": 37, "j": 38, "k": 40, ";": 41,
    ",": 43, "/": 44, "n": 45, "m": 46, ".": 47, "Tab": 48, " ": 49, "Escape": 53}
HELD = {"cmd": (55, 0x100000), "shift": (56, 0x20000), "alt": (58, 0x80000), "ctrl": (59, 0x40000)}


class Mac:
    shortcut = "cmd"

    def __init__(self):
        self.pid, self.inset, self.box = 0, (0, 0), None

    def script(self, *steps):
        done = subprocess.run(["osascript", "-l", "JavaScript", "-e", JXA, json.dumps(steps)], capture_output=True, text=True, timeout=30)
        if done.returncode:
            raise Missing("osascript: " + done.stderr.strip()[:400])
        return json.loads(done.stdout.strip() or "null")

    def look(self):
        mine = [w for w in self.script(["windows"]) if w["pid"] == self.pid and w["layer"] == 0 and w["w"] > 200]
        self.box = max(mine, key=lambda w: w["w"] * w["h"], default=None)
        return self.box

    def frame(self):
        w = self.look()
        return (w["x"], w["y"], w["w"], w["h"]) if w else None

    def find(self, pid):
        self.pid = pid
        return bool(self.look())

    def screen(self):
        return tuple(self.script(["screen"]))

    def front(self, pid):
        self.script(["front", pid])
        if not until(lambda: self.script(["who"]) == pid, 2):
            self.click(self.box["w"] // 2, 20)

    def from_(self):
        if not self.look():
            raise Missing("the window is not on the screen")
        return ["from", self.box["x"] + self.inset[0], self.box["y"] + self.inset[1]]

    def move(self, x, y):
        self.script(self.from_(), ["mouse", 5, x - 3, y - 2, 0], ["wait", 0.02], ["mouse", 5, x, y, 0], ["wait", 0.05])

    def click(self, x, y, button=1):
        down, up, number = {1: (1, 2, 0), 2: (25, 26, 2), 3: (3, 4, 1)}[button]
        self.script(self.from_(), ["mouse", 5, x - 3, y - 2, 0], ["wait", 0.02], ["mouse", 5, x, y, 0], ["wait", 0.04],
                    ["mouse", down, x, y, number], ["wait", 0.04], ["mouse", up, x, y, number], ["wait", 0.02])

    def wheel(self, down):
        self.script(*[s for _ in range(abs(down)) for s in (["wheel", -3 if down > 0 else 3], ["wait", 0.03])])

    def stroke(self, key, held=()):
        steps, flags = [], 0
        for h in held:
            flags |= HELD[h][1]
            steps += [["key", HELD[h][0], True, flags], ["wait", 0.01]]
        steps += [["key", CODES[key], True, flags], ["wait", 0.01], ["key", CODES[key], False, flags], ["wait", 0.01]]
        for h in reversed(held):
            flags &= ~HELD[h][1]
            steps += [["key", HELD[h][0], False, flags], ["wait", 0.01]]
        return steps

    def press(self, keys):
        *held, key = keys.split("+")
        self.script(*self.stroke(key, held))

    def type(self, text):
        steps = []
        for c in text:
            key = {":": ";", "?": "/"}.get(c, c.lower())
            steps += self.stroke(key, ("shift",) if key != c else ())
        self.script(*steps)

    def name(self):
        return (self.look() or {}).get("name", "")

    def quit(self, first):
        """The first time with the keyboard, then with the red button."""
        if first:
            self.press("cmd+q")
        else:
            self.click(18, 20)

    def shot(self, path):
        w = self.look()
        part = ["-R", ",".join(str(int(v)) for v in (w["x"], w["y"], w["w"], w["h"]))] if w else []
        subprocess.run(["screencapture", "-x", *part, path], timeout=20, stderr=subprocess.DEVNULL)

    def points(self, x, y, wide, high):
        self.move(x, y + high + 40)
        w, path = self.box, SHOTS / "points.tmp"
        part = ",".join(str(int(v)) for v in (w["x"] + self.inset[0] + x, w["y"] + self.inset[1] + y, wide, high))
        subprocess.run(["screencapture", "-x", "-t", "png", "-R", part, path], timeout=20, stderr=subprocess.DEVNULL)
        try:
            _, _, rows = ci_report.read_png(path.read_bytes())
        except OSError:
            raise Missing("screencapture gave no picture") from None
        path.unlink()
        return [p for r in rows for p in zip(r[0::3], r[1::3], r[2::3])]

    def note(self):
        """The small window over a page that fills the screen."""
        return next((w for w in self.script(["windows"]) if w["pid"] == self.pid and w["layer"] == 25 and w["w"] > 100), None)

    def around(self):
        """What lies in front of the window. A dialog there takes the clicks."""
        out = []
        for w in self.script(["windows"]):
            if w["pid"] == self.pid and w["layer"] == 0:
                break
            if w["w"] > 60 and w["h"] > 60 and w["owner"] not in ("Dock", "Window Server", "Control Center"):
                out.append(f"{w['owner']} {w['w']:.0f}x{w['h']:.0f}")
        return ", ".join(out)

    def stop(self):
        pass


# ------------------------------------------------------------- After a crash
def told(command, wait=40):
    try:
        done = subprocess.run(list(map(str, command)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=wait)
        return done.stdout.decode("utf-8", "replace").split("\n")
    except (OSError, subprocess.TimeoutExpired) as error:
        return [str(error)]


def core_file(pid, folder):
    """The memory that Linux saved of a program that crashed."""
    pattern = Path("/proc/sys/kernel/core_pattern").read_text().strip()
    if pattern.startswith("|"):
        out = folder / f"core.{pid}"
        if not shutil.which("coredumpctl"):
            return None
        until(lambda: told(["coredumpctl", "dump", pid, "--output", out]) and out.is_file() and out.stat().st_size, 10, 1)
        return out if out.is_file() else None
    place = Path(pattern if pattern.startswith("/") else folder / pattern)
    name = re.sub("%.", "*", place.name.replace("%p", str(pid)))
    return next(iter(sorted(place.parent.glob(name + ("" if "%p" in place.name else "*")))), None)


def linux_crash(program, pid, folder):
    if not shutil.which("gdb"):
        return ["gdb is not installed"]
    core = core_file(pid, folder)
    if not core:
        return ["no core file"]
    lines = told(["gdb", "-nx", "-batch", "-ex", "set width 300", "-ex", "bt 35", program, core])
    return [s for s in lines if s.startswith(("#", "Program terminated", "Core was"))] or lines[-20:]


def macos_crash(program, began):
    """The report that macOS writes, with names for our own functions."""
    folder = Path.home() / "Library/Logs/DiagnosticReports"

    def newest():
        found = [p for p in folder.glob("VYRE*.ips") if p.stat().st_mtime >= began - 1]
        return max(found, key=lambda p: p.stat().st_mtime, default=None)
    path = until(newest, 20, 0.5)
    if not path:
        return ["macOS wrote no crash report"]
    report = json.loads(path.read_text(encoding="utf-8", errors="replace").split("\n", 1)[1])
    images, out = report.get("usedImages", []), []
    for key in ("exception", "termination", "asi"):
        if key in report:
            out.append(f"{key}: {json.dumps(report[key])[:700]}")
    names = program.parents[3] / "VYRE.dSYM/Contents/Resources/DWARF/VYRE"
    threads = report.get("threads", [])
    at = report.get("faultingThread", 0)
    stacks = [("the exception came from", report.get("lastExceptionBacktrace", []))]
    if at < len(threads):
        stacks.append((f"thread {at}", threads[at].get("frames", [])))
    for title, frames in stacks:
        if frames:
            out.append(title)
        for n, f in enumerate(frames[:30]):
            image = images[f.get("imageIndex", 0)] if images else {}
            base, offset = image.get("base", 0), f.get("imageOffset", 0)
            name = f.get("symbol") or hex(offset)
            if image.get("name") == "VYRE" and names.is_file():
                name = told(["atos", "-o", names, "-arch", "arm64", "-l", hex(base), hex(base + offset)], 15)[0]
            out.append(f"#{n} {image.get('name', '?')} {name} + {f.get('symbolLocation', 0)}")
    return out


# ------------------------------------------------------------- The program
class State:
    """What write_state in app/src/main.blood has written."""
    def __init__(self, text):
        self.tabs = []
        for line in text.split("\n"):
            head, *rest = line.split("\t")
            words = head.split()
            values = {k: v == "true" if v in ("true", "false") else int(v) if v.isdigit() else v
                      for k, _, v in (w.partition("=") for w in words if "=" in w)}
            if words[:1] == ["window"]:
                self.window = values | {"notice": rest[0]}
            elif words:
                self.tabs.append(values | {"current": words[1] == "*", "life": words[2], "url": rest[0], "title": rest[1]})
        self.at = next(i for i, t in enumerate(self.tabs) if t["current"])
        self.now = self.tabs[self.at]

    def __str__(self):
        tabs = [f"{'*' if t['current'] else '-'} {t['life']} {'loading ' if t['loading'] else ''}{t['url']} \"{t['title']}\"" for t in self.tabs]
        return "\n".join("     " + s[:200] for s in tabs[:8] + [" ".join(f"{k}={v}" for k, v in self.window.items())])


class Test:
    def __init__(self, system, program, folder):
        self.system, self.program, self.folder = system, program, folder
        self.profile, self.downloads = folder / "profil", folder / "downloads"
        self.profile.mkdir()
        # As if it was made by hand. VYRE closes it to others.
        self.profile.chmod(0o755)
        self.downloads.mkdir()
        self.site = Site(folder)
        self.desk = X11() if system == "linux" else Mac()
        self.good = self.bad = self.starts = self.pictures = self.falls = 0
        self.logs, self.process = [], None
        settings = dict(version=2, flikar="en", sidbredd=240, tema="ljust", sök="qwant", minne="generös", språk="en-US", shield="på",
                        återställ="på", klocka="av", hämtningar=self.downloads)
        (self.profile / "installningar.txt").write_text("".join(f"{k}={v}\n" for k, v in settings.items()), encoding="utf-8")
        # An own rule. Shield only stops it for pages that come from another place than 127.0.0.1.
        (self.profile / "shield-egna.txt").write_text("127.0.0.1\n", encoding="utf-8")

    # --------------------------------------------------------- Results
    def ok(self, name, value, note=""):
        print(f"{'ok   ' if value else 'FEL  '}{name}  {note}".rstrip(), flush=True)
        if value:
            self.good += 1
        else:
            self.bad += 1
        return bool(value)

    def shot(self, name):
        self.pictures += 1
        try:
            self.desk.shot(SHOTS / f"{self.pictures:02}-{name}.png")
        except (Missing, subprocess.SubprocessError, OSError) as error:
            print(f"     no picture of {name}: {error}")

    # --------------------------------------------------------- Start, crash and end
    def launch(self, *args):
        self.starts += 1
        path = SHOTS / f"output-{self.starts}.txt"
        self.logs.append(path)
        with path.open("wb") as log:
            return subprocess.Popen([self.program, "--profil", self.profile, *args], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                    cwd=self.folder)

    def start(self, *args):
        """Starts the program and waits for its window. Gives back the seconds it took."""
        (self.profile / "order.txt").unlink(missing_ok=True)
        self.desk.inset, self.began, clock = (0, 0), time.time(), time.monotonic()
        self.process = self.launch(*args)
        if not until(lambda: self.dead() or self.desk.find(self.process.pid), 5):
            # A look at what it does while it is slow says more than one afterwards.
            self.report_hang()
            if not until(lambda: self.dead() or self.desk.find(self.process.pid), 25):
                print("     windows: " + (self.desk.hidden(self.process.pid) if self.system == "linux" else self.desk.around()))
                raise Stuck("no window within 30 s")
            print(f"     the window came after {time.monotonic() - clock:.1f} s")
        if self.dead():
            raise Missing("the program ended before its window came")
        took = time.monotonic() - clock
        # The place of the content in the window, if something draws a frame around it.
        area, frame = self.area("sida"), self.desk.frame()
        side = (frame[2] - area[0] - area[2]) / 2
        above = frame[3] - area[1] - area[3]
        self.desk.inset = (side, above if self.system == "macos" else above / 2)
        self.desk.front(self.process.pid)
        return took

    def dead(self):
        return self.process is None or self.process.poll() is not None

    def report_fall(self):
        code = self.process.returncode
        what = f"signal {signal.Signals(-code).name}" if code < 0 else "a trap in Blood" if code == 101 else f"exit code {code}"
        print(f"=== crash: {what}")
        print("\n".join(self.logs[-1].read_text(encoding="utf-8", errors="replace").rstrip().split("\n")[-15:]))
        if code < 0:
            try:
                lines = linux_crash(self.program, self.process.pid, self.folder) if self.system == "linux" else macos_crash(self.program, self.began)
            except (OSError, LookupError, TypeError, ValueError) as error:
                lines = [f"the crash report could not be read: {error}"]
            print("\n".join(s[:300] for s in lines))
        print("=== end", flush=True)

    def report_hang(self):
        """Where every thread is, when the program does not answer."""
        pid = self.process.pid
        print("=== crash: the program does not answer")
        if self.system == "linux":
            lines = told(["gdb", "-nx", "-batch", "-ex", "set width 300", "-ex", "bt 30", "-p", pid])
            lines = [s for s in lines if s.startswith("#")] or lines[-10:]
        else:
            lines = [s for s in told(["sample", pid, "1", "-mayDie"]) if s.strip()][:70]
        print("\n".join(s[:220] for s in lines))
        print("=== end", flush=True)

    def end(self):
        """Stops a program that did not end by itself."""
        if not self.dead():
            self.process.kill()
            self.process.wait(5)

    # --------------------------------------------------------- What the program tells
    def do(self, name, number=0):
        """The program looks for a command ten times a second, and removes it when it has obeyed."""
        path, new = self.profile / "order.txt", self.profile / "order.new"
        for part in ("start", "end"):
            if part == "end":
                new.write_text(f"{DO.get(name, name)} {number}\n", encoding="ascii")
                os.replace(new, path)
            if not until(lambda: not path.exists() or self.dead(), 5, 0.02):
                path.unlink(missing_ok=True)
                raise Stuck(f"the command {name} is not taken")
        if self.dead():
            raise Missing("the program is not running")

    def told(self, name, command):
        path = self.profile / name
        for _ in range(4):
            path.unlink(missing_ok=True)
            self.do(command)
            # Nothing comes while the program is busy with a question of its own.
            if until(path.exists, 0.5, 0.02):
                return path.read_text(encoding="utf-8")
        raise Stuck(f"{name} is not written")

    def state(self):
        return State(self.told("state.txt", "state"))

    def when(self, test, wait=6.0):
        """Waits until the state is as it should be. Gives back the last state, or None."""
        return until(lambda: (lambda s: s if test(s) else None)(self.state()), wait)

    def places(self):
        out = {}
        for line in self.told("lage.txt", "places").split("\n"):
            if line:
                name, number, *area = line.split()
                out[name, int(number)] = tuple(map(int, area))
        return out

    def area(self, name, number=None):
        found = [a for (n, i), a in self.places().items() if n == name and number in (None, i)]
        if not found:
            raise Missing(f"{name} is not on the screen")
        return found[0]

    def hit(self, area, part=0.5):
        x, y, wide, high = area
        self.desk.click(x + wide * part, y + high / 2)

    def hit_in(self, page, what):
        """A real click on something in the page."""
        x, y = page.js(f"(r=>[r.x+r.width/2,r.y+r.height/2])(document.querySelector('{what}').getBoundingClientRect())")
        area = self.area("sida")
        self.desk.click(area[0] + x, area[1] + y)

    def key(self, key):
        self.desk.press(f"{self.desk.shortcut}+{key}")

    # --------------------------------------------------------- Pages
    def full_url(self, path):
        return path if "://" in path else self.site.here + path

    def came(self, path, wait=7.0):
        url = self.full_url(path)
        return self.when(lambda s: s.now["url"] == url and not s.now["loading"], wait)

    def write_address(self, text):
        self.desk.type(text)
        self.desk.press("Enter")

    def go(self, path):
        """Opens a page of the site in the current tab, whatever is there."""
        url, last = self.full_url(path), len(self.site.pages)
        for by_page in (True, False):
            # A page that is on its way in still has the address of the one before it, or of a tab that was closed.
            s = self.when(lambda s: not s.now["loading"] and s.now["life"] != "opening", 4) or self.state()
            here = self.site.alive(url=s.now["url"])
            if by_page and not here:
                continue
            if by_page:
                here.ask(f"setTimeout(()=>location.href='{url}',0)")
            else:
                self.do("field")
                self.write_address(url)
            if self.came(path, 5):
                return self.site.page(urllib.parse.urlsplit(url).path, last)
        raise Missing(f"{path} did not open")

    def fresh(self, path):
        """One tab with one page, as the start of a check."""
        s = self.state()
        if s.window["full"]:
            self.do("full")
        if s.window["panel"] != "closed" or s.window["editing"]:
            self.desk.press("Escape")
        if len(s.tabs) > 1:
            self.do("only")
        return self.go(path)

    def new_tab(self, path):
        last = len(self.site.pages)
        self.key("t")
        if not self.when(lambda s: s.now["url"] == "vyre://start" and s.window["editing"], 4):
            raise Missing("no new tab to write in")
        self.write_address(self.full_url(path)[7:])
        if not self.came(path):
            raise Missing(f"{path} did not open in a new tab")
        return self.site.page(path, last)


# ------------------------------------------------------------- The checks
def page_middle(t):
    x, y, wide, high = t.area("sida")
    return x + wide // 2, y + high // 2


def page_colour(t):
    return t.desk.points(*page_middle(t), 3, 3)[0]


def drawn(t):
    """Whether the green of the test pages is on the screen. The colours of a screen are never quite the same."""
    return until(lambda: all(abs(x - y) < 40 for x, y in zip(page_colour(t), GREEN)), 3)


def check_start(t):
    took = t.start(t.site.here + "/ett")
    t.ok("the window appears", True, f"after {took:.2f} s")
    t.ok("the address on the command line opens", until(lambda: t.site.count("/ett"), 10))
    s = t.when(lambda s: s.now["title"] == "Ett" and not s.now["loading"], 10)
    t.ok("the page loads and its title arrives", s and s.now["life"] == "awake", "" if s else "\n" + str(t.state()))
    mode = t.profile.stat().st_mode & 0o777
    t.ok("only the user can look into the profile", mode == 0o700, oct(mode))
    name = until(lambda: (lambda n: n if "Ett" in n else "")(t.desk.name()), 2) or t.desk.name()
    t.ok("the window has the title of the page", "Ett" in name, name)
    t.ok("the icon of the page arrives", t.when(lambda s: s.now["icon"], 4))
    t.ok("the page is drawn", drawn(t), str(page_colour(t)))
    area = t.area("sida")
    colours = len(set(t.desk.points(8, area[1] - 34, area[2] // 2, 20)))
    t.ok("the tools above the page are drawn", colours > 8, f"{colours} colours")
    t.shot("start")


def check_address(t):
    # A busy Mac sometimes loses one of the keys that the test presses, so there is a second try, and it says so.
    for attempt in (1, 2):
        t.fresh("/ett")
        t.hit(t.area("falt"), 0.35)
        editing = t.when(lambda s: s.window["editing"], 3)
        t.write_address(f"127.0.0.1:{t.site.port}/tva")
        opened = t.came("/tva")
        note = "" if attempt == 1 else f"at the second try, the first opened {missed}"
        if editing and opened:
            break
        missed = t.state().now["url"]
    t.ok("a click opens the address field", editing, note)
    t.ok("an address that is typed opens", opened, note)


def check_engine(t):
    """Safari gets new versions of WebKit without macOS, and then the one that VYRE runs is older."""
    agent = t.fresh("/ett").js("navigator.userAgent")
    told = re.search(r"Version/([\d.]+) Safari/", agent)
    if sys.platform != "darwin":
        t.ok("sites are told a version", told, agent)
        return
    safari, engine = (plistlib.loads(Path(p).read_bytes()) for p in (
        "/Applications/Safari.app/Contents/Info.plist", "/System/Library/Frameworks/WebKit.framework/Resources/Info.plist"))
    numbers = [[int(n) for n in about["CFBundleVersion"].split(".")[:2]] for about in (safari, engine)]
    version = safari["CFBundleShortVersionString"]
    behind = numbers[1] < numbers[0]
    t.ok("sites are told about a Safari that is no newer than the engine", told and (told[1] != version if behind else told[1] == version),
         f"Safari {version} has {safari['CFBundleVersion']}, VYRE runs {engine['CFBundleVersion']} and says {agent}")


def check_history(t):
    t.fresh("/ett")
    t.go("/tva")
    x, y, _, high = t.area("falt")
    t.desk.click(x - 101, y + high / 2)
    s = t.came("/ett")
    t.ok("the back button", s and s.now["forward"])
    t.desk.click(x - 63, y + high / 2)
    s = t.came("/tva")
    t.ok("the forward button", s and s.now["back"])
    n = t.site.count("/tva")
    t.desk.click(x - 25, y + high / 2)
    t.ok("the reload button", until(lambda: t.site.count("/tva") > n, 4))


def check_way_to_a_page(t):
    """A page never stands under the address of another one, so a new address waits for its page."""
    site, slow, here = t.site, t.site.there + "/trog", t.full_url("/ett")
    t.fresh("/ett")
    x, y, _, high = t.area("falt")

    def write(url):
        t.do("field")
        t.write_address(url)

    def waits(begin):
        """Asks for the slow page. Gives back the state while it does not come, or None if nobody asked the server."""
        site.gate.clear()
        n = site.count("/trog")
        begin()
        asked = until(lambda: site.count("/trog") > n, 5)
        time.sleep(0.5)
        return t.state() if asked else None

    try:
        s = waits(lambda: write(slow))
        t.ok("a page keeps its address while a typed one is on its way", s and s.now["loading"] and s.now["url"] == here, s and s.now["url"] or "")
        t.ok("and the typed one is known", s and s.now["wanted"] == slow, s and s.now["wanted"] or "")
        t.desk.click(x - 25, y + high / 2)
        t.when(lambda s: not s.now["loading"], 4)
        time.sleep(0.5)
        s = t.state()
        t.ok("a load that is stopped leaves the address as it was", not s.now["loading"] and s.now["url"] == here, s.now["url"])
        site.gate.set()
        last = len(site.pages)
        write(slow)
        t.ok("the address comes with its page", t.came(slow))
        # WebKit does not keep a page that still fetches something, so the way back has to ask for it again.
        site.gate.clear()
        site.page("/trog", last).ask("void fetch('/haller')")
        until(lambda: site.count("/haller"), 3)
        write(t.full_url("/tva"))
        if not t.came("/tva"):
            raise Missing("/tva did not open")
        s = waits(lambda: t.desk.click(x - 101, y + high / 2))
        if s:
            t.ok("a page keeps its address while the one before it is on its way", s.now["url"] == t.full_url("/tva"), s.now["url"])
        else:
            print("     WebKit had kept the page, so a slow way back is not tried")
        site.gate.set()
        s = t.came(slow)
        t.ok("the way back gives the address of the page that came", s and s.now["forward"])
    finally:
        site.gate.set()


def check_tabs(t):
    t.fresh("/ett")
    t.key("t")
    s = t.when(lambda s: len(s.tabs) == 2 and s.now["url"] == "vyre://start" and s.window["editing"], 4)
    t.ok(f"{t.desk.shortcut}+T opens a tab to write in", s)
    t.shot("new-tab")
    t.write_address(f"127.0.0.1:{t.site.port}/tre")
    t.ok("an address opens in the new tab", t.came("/tre"))
    t.hit(t.area("flik", 0), 0.35)
    t.ok("a click on a tab shows it", t.when(lambda s: s.at == 0, 3))
    t.key("2")
    t.ok(f"{t.desk.shortcut}+2 shows the second tab", t.when(lambda s: s.at == 1, 3))
    t.ok("the page in it is drawn again", drawn(t), str(page_colour(t)))
    t.key("w")
    t.ok(f"{t.desk.shortcut}+W closes a tab", t.when(lambda s: len(s.tabs) == 1, 3))
    t.key("shift+t")
    t.ok("a closed tab comes back", t.when(lambda s: len(s.tabs) == 2 and s.now["url"].endswith("/tre"), 4))


def check_new_windows(t):
    page = t.fresh("/ett")
    t.hit_in(page, "#a")
    s = t.came("/lank")
    t.ok("a link to a new window becomes a tab", s and len(s.tabs) == 2 and s.at == 1)
    page = t.fresh("/foralder")
    t.hit_in(page, "#b")
    t.ok("a window that a click opens becomes a tab", t.when(lambda s: len(s.tabs) == 2, 4))
    t.ok("it can talk to the page that opened it", t.when(lambda s: s.tabs[0]["title"] == "Svar hej", 5))
    t.ok("it can close itself", t.when(lambda s: len(s.tabs) == 1 and s.now["url"].endswith("/foralder"), 5))
    page = t.fresh("/tom")
    t.hit_in(page, "#t")
    s = t.when(lambda s: len(s.tabs) == 2 and "#" in s.now["url"], 4) or t.state()
    t.ok("an empty window does not get the name of the site in its address", len(s.tabs) == 2 and s.now["host"] == "", str(s))
    page = t.fresh("/ett")
    page.js("void open('/pop')")
    time.sleep(1)
    s = t.state()
    t.ok("a window that nobody asked for is stopped", len(s.tabs) == 1 and not t.site.count("/pop"), s.window["notice"])


def check_form(t):
    page = t.fresh("/form")
    t.hit_in(page, "#q")
    t.write_address("two words")
    t.ok("a form is filled in and sent", until(lambda: t.site.count("/sokt?q=two+words"), 5))
    page = t.go("/form")
    t.hit_in(page, "#t")
    t.desk.type("a long text")
    t.ok("text can be typed in a page", until(lambda: page.js("t.value") == "a long text", 3), str(page.js("t.value")))
    t.ok("the browser knows that it is not saved", t.when(lambda s: s.now["unsaved"], 3))


def check_scroll_and_find(t):
    page = t.fresh("/lang")
    t.desk.move(*page_middle(t))
    t.desk.wheel(3)
    t.ok("the wheel scrolls the page", until(lambda: page.js("scrollY") > 20, 3), str(page.js("scrollY")))
    t.key("f")
    t.ok(f"{t.desk.shortcut}+F opens the field for searching", t.when(lambda s: s.window["panel"] == "seek" and s.window["editing"], 3))
    t.desk.type("needle")
    t.ok("the text is found and shown", until(lambda: page.js("scrollY") > 3000, 4), str(page.js("scrollY")))
    t.shot("find")
    t.desk.press("Escape")
    t.ok("Escape ends the search", t.when(lambda s: s.window["panel"] == "closed" and not s.window["editing"], 3))


def check_redirect(t):
    page = t.fresh("/ett")
    page.ask("setTimeout(()=>location.href='/omdirigering',0)")
    t.ok("a page that has moved is followed", t.came("/framme"))


def check_shield(t):
    site, url = t.site, f"http://localhost:{t.site.port}/annons"
    page = t.fresh(url)
    t.ok("a script from the site itself runs", page.js("window.vanlig") == 1)
    t.ok("Shield stops a script by a rule of the user", not site.count("/egen.js") and page.js("window.egen") is None)
    if site.known:
        t.ok("Shield stops a script from a server it knows", not site.count("/inbyggd.js"))
    else:
        print(f"     {KNOWN} does not lead to this computer, so Shield's own list is not tried")
    if sys.platform == "darwin":
        time.sleep(1)
        t.ok("Shield stops the icon of a page too", not site.count("/egen.png"))
    t.do("pause")
    t.ok("a paused site gets everything", until(lambda: site.count("/egen.js") and (site.count("/inbyggd.js") or not site.known), 6))
    if sys.platform == "darwin":
        t.ok("a paused site gets its icon", until(lambda: site.count("/egen.png"), 4))
    before, own = site.count("/vanlig.js"), site.count("/egen.js")
    t.do("pause")
    again = until(lambda: site.count("/vanlig.js") > before, 6)
    time.sleep(0.5)
    t.ok("Shield works again when the pause is over", again and site.count("/egen.js") == own)


def check_alert(t):
    page = t.fresh("/ett")
    page.ask("setTimeout(()=>{alert('Hej');fetch('/efter')},0)")
    if until(lambda: t.site.count("/efter"), 1):
        print("     the page did not wait for its alert, since VYRE answers by itself in a test profile")
        return
    t.shot("alert")
    t.desk.press("Enter")
    t.ok("Enter closes the alert of a page, and the page goes on", until(lambda: t.site.count("/efter"), 4))


def check_certificate(t):
    if not t.site.false_port:
        return
    page = t.fresh("/ett")
    page.ask(f"setTimeout(()=>location.href='https://127.0.0.1:{t.site.false_port}/hemligt',0)")
    tried = until(lambda: t.site.knocks, 5)
    time.sleep(1)
    t.ok("a site with a false certificate gets nothing", tried and not t.site.count("/hemligt"), "" if tried else "it was never asked")


def check_download(t):
    page = t.fresh("/ett")
    for name in ("rapport.bin", "rapport (2).bin"):
        path = t.downloads / name
        t.hit_in(page, "#fil")
        there = until(lambda: path.is_file() and path.stat().st_size == len(FILE), 6)
        t.ok(f"the download {name} is in the folder that was chosen", there and path.read_bytes() == FILE,
             "" if there else str(sorted(p.name for p in t.downloads.iterdir())))
    # The page may have one left from the way here. Nobody answers questions in a test, so the rest get a no.
    page.js("for (let n = 0; n < 5; n++) { const f = document.createElement('iframe'); f.hidden = true; f.src = '/fil?' + n; document.body.append(f) }")
    until(lambda: all(t.site.count(f"/fil?{n}") for n in range(5)), 5)
    time.sleep(1)
    saved = sorted(p.name for p in t.downloads.iterdir())
    t.ok("a page does not save many files by itself", 2 <= len(saved) <= 3, ", ".join(saved))
    t.hit_in(page, "#fil")
    t.ok("a click saves a file again", until(lambda: len(list(t.downloads.iterdir())) == len(saved) + 1, 6))
    if t.system == "macos":
        bare = [p.name for p in t.downloads.iterdir() if subprocess.run(["xattr", "-p", "com.apple.quarantine", p], stdout=subprocess.DEVNULL).returncode]
        t.ok("macOS knows that the files were downloaded", not bare, ", ".join(bare))
    s = t.when(lambda s: not s.now["downloads"], 3)
    t.ok("the page stays and no download is left open", s and s.now["url"].endswith("/ett"))


def check_menu(t):
    t.fresh("/ett")
    t.hit(t.area("meny"))
    t.ok("the menu opens", t.when(lambda s: s.window["panel"] == "menu", 3))
    t.shot("menu")
    t.desk.press("Escape")
    t.ok("Escape closes the menu", t.when(lambda s: s.window["panel"] == "closed", 3))


def choose(t, key, value):
    """Clicks on a choice on the settings page, and rolls down to it first if that is needed."""
    for _ in range(12):
        places = t.places()
        view = next(a for (n, _), a in places.items() if n == "sida")
        area = next((a for (n, _), a in places.items() if n.startswith(f"val:{key}:{value}:")), None)
        if not area:
            raise Missing(f"{key} {value} is not on the settings page")
        if area[1] + area[3] <= view[1] + view[3]:
            t.hit(area)
            return
        t.desk.move(view[0] + view[2] // 2, view[1] + 60)
        t.desk.wheel(1)
    raise Missing(f"{key} {value} cannot be reached")


def check_settings(t):
    t.fresh("/ett")
    t.key(",")
    t.ok("the settings page opens", t.when(lambda s: s.now["url"] == "vyre://settings", 4))
    t.shot("settings")
    choose(t, "flikar", "vänster")
    moved = until(lambda: t.area("sida")[0] == 240, 3)
    t.ok("the tabs move to the side", moved and len({a[0] for (n, _), a in t.places().items() if n == "flik"}) == 1)
    t.ok("the choice is saved", until(lambda: "flikar=vänster\n" in (t.profile / "installningar.txt").read_text(encoding="utf-8"), 4))
    t.hit(t.area("flik", 0), 0.4)
    page = t.site.page("/ett") if t.came("/ett") else None
    t.ok("the page fills what is left", page and until(lambda: page.js("innerWidth") == t.area("sida")[2] and page.js("innerHeight") == t.area("sida")[3], 3),
         f"{page.js('innerWidth')} x {page.js('innerHeight')} in {t.area('sida')}" if page else "")
    t.shot("side")
    t.key(",")
    t.when(lambda s: s.now["url"] == "vyre://settings", 4)
    choose(t, "flikar", "en")
    t.ok("and back above the page", until(lambda: t.area("sida")[0] == 0, 3))


def check_folder(t):
    t.fresh("/ett")
    t.new_tab("/tva")
    t.do("group")
    t.ok("a new folder asks for its name", t.when(lambda s: s.window["editing"], 3))
    t.write_address("Jobb")
    saved = t.profile / "flikar.txt"
    t.ok("the folder gets the name", until(lambda: saved.is_file() and "\tJobb\n" in saved.read_text(encoding="utf-8"), 7, 0.2))
    t.shot("folder")
    t.hit(t.area("flik", 0), 0.35)
    t.when(lambda s: s.at == 0, 3)
    t.hit(t.area("mapp"), 0.3)
    t.ok("a click folds it", until(lambda: sum(n == "flik" for n, _ in t.places()) == 1, 3))


def check_find_tab(t):
    t.fresh("/ett")
    t.new_tab("/tva")
    t.key("k")
    t.ok("the search among tabs opens", t.when(lambda s: s.window["panel"] == "open" and s.window["editing"], 3))
    t.desk.type("ett")
    t.shot("find-tab")
    t.desk.press("Enter")
    t.ok("Enter shows the tab that was found", t.when(lambda s: s.at == 0, 3))


def fills(t):
    frame, screen = t.desk.frame(), t.desk.screen()
    # A screen with a camera in it has a strip at the top that windows leave alone.
    return frame and frame[2] >= screen[0] and frame[3] >= screen[1] - 40


def check_full_screen(t):
    page = t.fresh("/ett")
    before = t.desk.frame()

    def switch():
        if t.system == "linux":
            t.desk.press("F11")
        else:
            t.do("full")
    switch()
    t.ok("the window fills the screen", t.when(lambda s: s.window["full"], 3) and until(lambda: fills(t), 5), str(t.desk.frame()))
    switch()
    t.when(lambda s: not s.window["full"], 3)
    t.ok("and gets its size back", until(lambda: t.desk.frame() == before, 5), f"{before} {t.desk.frame()}")
    t.hit_in(page, "#full")
    # On macOS WebKit shows the page in a window of its own, and the one of VYRE stays as it is.
    own = t.system == "macos"
    full = (own or t.when(lambda s: s.window["full"], 4)) and until(lambda: fills(t), 5)
    if not own:
        said = t.when(lambda s: "127.0.0.1" in s.window["toast"] and "Esc" in s.window["toast"], 2)
        t.ok("and VYRE says whose page it is and how to leave", said, str(said or t.state()))
    t.ok("a page fills the screen", full and until(lambda: page.js("innerHeight") >= t.desk.screen()[1] - 40, 3), str(page.js("innerHeight")))
    if own:
        note = until(t.desk.note, 3)
        t.ok("a small window says whose page it is", note and "127.0.0.1" in note["name"].replace("\u200b", ""), str(note))
        t.ok("the window of VYRE does not fill the screen", not t.state().window["full"])
    t.shot("full-screen")
    time.sleep(0.5)
    # The small window is still there, and must not take the key.
    t.desk.press("Escape")
    if own:
        t.ok("the small window goes when the page is small again", until(lambda: not t.desk.note(), 2))
    s = own or t.when(lambda s: not s.window["full"], 4)
    t.ok("Escape leaves it", s and until(lambda: t.desk.frame() == before, 5), f"{before} {t.desk.frame()}")
    if own:
        time.sleep(1)
        t.hit_in(page, "#full")
        there = until(t.desk.note, 6)
        t.ok("the small window goes by itself, and the page stays", there and until(lambda: not t.desk.note(), 7) and fills(t))
        t.desk.press("Escape")
        t.ok("Escape leaves it then too", until(lambda: t.desk.frame() == before, 5), f"{before} {t.desk.frame()}")


def check_size(t):
    if t.system != "linux":
        return
    page = t.fresh("/ett")
    wide, high = t.desk.frame()[2:]
    # GTK may draw a thin frame of its own around the content.
    edges = round(2 * t.desk.inset[0])
    t.desk.resize(900, 640)
    t.ok("the page follows the size of the window", until(lambda: page.js("innerWidth") == t.area("sida")[2] == 900 - edges, 4),
         f"{page.js('innerWidth')} {t.area('sida')}, {edges} for the frame")
    t.shot("small")
    t.desk.resize(wide, high)
    until(lambda: page.js("innerWidth") == wide - edges, 3)


def check_hand_over(t):
    t.fresh("/ett")
    second = t.launch(t.site.here + "/andra")
    try:
        code = second.wait(6)
    except subprocess.TimeoutExpired:
        second.kill()
        code = "none, it was still running"
    t.ok("a second start ends by itself", code == 0, f"exit code {code}")
    s = t.came("/andra")
    t.ok("and gives its address to the first", s and len(s.tabs) == 2)


def check_memory(t):
    t.fresh("/ett")
    use = t.state().window
    mb = use["memory"] / 1048576
    t.ok("the numbers for memory make sense", 30 < mb < 4000 and 2 <= use["processes"] < 40, f"{mb:.0f} MB in {use['processes']} processes")


def leave(t, first):
    """Closes the window the way a person does, and checks that the program ends."""
    clock = time.monotonic()
    t.desk.quit(first)
    gone = until(lambda: t.dead() or not t.desk.find(t.process.pid), 3)
    t.ok("the window closes at once" if first else "the window closes in the other way too", gone, f"after {time.monotonic() - clock:.1f} s")
    until(t.dead, max(0.1, 6 - (time.monotonic() - clock)))
    code = t.process.returncode if t.dead() else "none, it still runs"
    t.ok("the program ends within 6 s with code 0", code == 0, f"exit code {code} after {time.monotonic() - clock:.1f} s")
    if not t.dead():
        t.report_hang()
        t.end()
    elif code:
        t.report_fall()


def check_restore(t):
    t.fresh("/ett")
    page = t.new_tab("/lang")
    page.js("scrollTo(0,1500)")
    frame = t.desk.frame()
    leave(t, True)
    text = (t.profile / "flikar.txt").read_text(encoding="utf-8")
    kept = [s.split("\t") for s in text.split("\n") if s.startswith("flik\t")]
    t.ok("the tabs are saved", [k[1] for k in kept] == [t.site.here + "/ett", t.site.here + "/lang"] and "aktiv\t1\n" in text, str([k[1] for k in kept]))
    t.ok("the place on the page is saved", kept and kept[-1][3] == "1500", kept[-1][3] if kept else "")
    asked, last = t.site.count("/ett"), len(t.site.pages)
    t.start()
    s = t.came("/lang", 10)
    t.ok("the next start opens them again", s and len(s.tabs) == 2 and s.at == 1)
    t.ok("only the tab that shows is loaded", t.site.count("/ett") == asked)
    page = t.site.page("/lang", last)
    t.ok("the page is where it was", until(lambda: abs(page.js("scrollY") - 1500) < 5, 5), str(page.js("scrollY")))
    t.ok("the window is where it was", until(lambda: t.desk.frame() == frame, 2), f"{frame} {t.desk.frame()}")
    t.do("field")
    t.write_address(t.site.here + "/drojer")
    s = t.when(lambda s: s.now["wanted"] == t.site.here + "/drojer", 5) or t.state()
    t.ok("a slow page is on its way", s.now["wanted"] and s.now["url"] == t.site.here + "/lang", str(s))
    leave(t, False)
    kept = [s.split("\t") for s in (t.profile / "flikar.txt").read_text(encoding="utf-8").split("\n") if s.startswith("flik\t")]
    t.ok("and it is saved after the page that was shown", kept and kept[-1][1] == t.site.here + "/drojer" and kept[-1][-2:] == [t.site.here + "/lang", t.site.here + "/drojer"], str(kept))
    (t.profile / "flikar.txt").write_text(text, encoding="utf-8")


def check_private(t):
    rules = t.profile / ("WebKitGTK/filters" if t.system == "linux" else "Shield")
    before = {p.name for p in rules.rglob("*")}
    t.start("--privat", t.site.here + "/osynlig")
    t.ok("a private window opens", t.came("/osynlig", 10))
    t.shot("private")
    # The rules of Shield have the names of the sites where it is paused.
    t.do("pause")
    t.ok("a private window loads the page again without Shield", until(lambda: t.site.count("/osynlig") > 1, 6))
    time.sleep(1)
    left = {p.name for p in rules.rglob("*")} - before
    t.ok("a private window leaves no rules of its own", before and not left, " ".join(left) if before else f"nothing in {rules}")
    leave(t, True)
    found = [p.name for p in t.profile.glob("*.txt*") if p.is_file() and b"/osynlig" in p.read_bytes() and p.name not in ("state.txt", "lage.txt")]
    t.ok("a private window leaves no trace", not found, " ".join(found))


BAD = {"linux": re.compile(r"CRITICAL \*\*|ERROR \*\*|blood (trap|failure)"),
       "macos": re.compile(r"uncaught exception|unrecognized selector|Exception|Assertion failure|\*\*\* [-+]\[|blood (trap|failure)")}


def check_output(t):
    lines = {}
    for path in t.logs:
        for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
            # The number of the process and the time are different in every line.
            line = re.sub(r"\(\S+:\d+\): |\d\d:\d\d:\d\d\.\d+: |^\d{4}-\d\d-\d\d \S+ |\[\d+:\w+\] ", "", line).strip()
            if line:
                lines[line] = lines.get(line, 0) + 1
    bad = [s for s in lines if BAD[t.system].search(s)]
    t.ok("the program has nothing serious to complain about", not bad, f"{len(bad)} different lines" if bad else "")
    for line in bad[:20] + [s for s in lines if s not in bad][:12]:
        print(f"     {lines[line]} x {line[:260]}")
    if t.system == "linux":
        if os.environ.get("CI"):
            t.ok("web pages run in a sandbox", not any("without a sandbox" in s for s in lines))
        # The cookies and the cache have to be in the profile. These are the places WebKit chooses by itself.
        home = Path.home()
        out = [str(p.relative_to(home)) for p in home.rglob("*") if re.search("webkit|vyre", p.name, re.I) and home / "run" not in p.parents]
        t.ok("nothing is saved outside the profile", not out, " ".join(out[:5]))


MIDDLE = (check_address, check_engine, check_history, check_way_to_a_page, check_tabs, check_new_windows, check_download, check_menu,
          check_settings, check_form, check_shield, check_scroll_and_find, check_full_screen, check_hand_over, check_alert, check_folder, check_find_tab,
          check_redirect, check_size, check_certificate, check_memory)


def attempt(t, check):
    """Runs a check. A crash or a program that has hung costs the rest of that check, and then the program is started again."""
    bad, name = t.bad, check.__name__[6:].replace("_", " ")
    try:
        check(t)
    except Stuck as error:
        t.ok(f"{name}: interrupted", False, str(error))
        if not t.dead():
            t.report_hang()
            t.shot(f"FEL-{name.replace(' ', '-')}")
            t.end()
            return
    except (Missing, OSError, subprocess.SubprocessError, LookupError, TypeError, ValueError, StopIteration) as error:
        t.ok(f"{name}: interrupted", False, f"{type(error).__name__}: {error}")
    if t.bad == bad or t.dead():
        return
    t.shot(f"FEL-{name.replace(' ', '-')}")
    try:
        print(t.state())
        if t.desk.around():
            print("     in front of the window: " + t.desk.around())
    except (Missing, Stuck, subprocess.SubprocessError) as error:
        print(f"     {error}")


def fell(t):
    """After a check: has the program ended without being asked?"""
    if t.process and t.dead() and t.process.returncode != -signal.SIGKILL:
        t.ok("the program keeps running", False)
        t.report_fall()


def run(t):
    attempt(t, check_start)
    fell(t)
    clock = time.monotonic()
    for i, check in enumerate(MIDDLE):
        if time.monotonic() - clock > MIDDLE_SECONDS or t.falls > 3:
            names = ", ".join(c.__name__[6:].replace("_", " ") for c in MIDDLE[i:])
            t.ok("every check could run", False, "left out: " + names)
            break
        if t.dead():
            t.falls += 1
            attempt(t, check_new_start)
            if t.dead():
                fell(t)
                continue
        attempt(t, check)
        fell(t)
    if t.dead():
        attempt(t, check_new_start)
    if not t.dead():
        attempt(t, check_restore)
        t.end()
    attempt(t, check_private)
    t.end()
    attempt(t, check_output)


def check_new_start(t):
    t.start(t.site.here + "/ett")
    if not t.came("/ett", 10):
        raise Missing("the first page did not load")


def own_screen():
    """Linux: runs the test again on a screen, a message bus and a home folder that are only for this test."""
    tools = {"Xvfb": "xvfb", "xdotool": "xdotool", "openbox": "openbox", "dbus-run-session": "dbus-daemon", "import": "imagemagick"}
    missing = [package for tool, package in tools.items() if not shutil.which(tool)]
    if missing:
        raise SystemExit("Install these packages first: " + " ".join(missing))
    read, write = os.pipe()
    with tempfile.TemporaryDirectory(prefix="vyre-", ignore_cleanup_errors=True) as home:
        screen = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "1280x860x24", "-nolisten", "tcp"], pass_fds=[write],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(write)
        number = b""
        while not number.endswith(b"\n"):
            more = os.read(read, 16)
            if not more:
                raise SystemExit("Xvfb did not start")
            number += more
        run_dir = Path(home) / "run"
        run_dir.mkdir(mode=0o700)
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_") and k not in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
        env.update({INSIDE: "1", "DISPLAY": f":{number.decode().strip()}", "HOME": home, "XDG_RUNTIME_DIR": str(run_dir), "NO_AT_BRIDGE": "1",
                    "GSETTINGS_BACKEND": "memory", "GDK_BACKEND": "x11", "LIBGL_ALWAYS_SOFTWARE": "1", "DEBUGINFOD_URLS": ""})
        try:
            return subprocess.run(["dbus-run-session", "--", sys.executable, *sys.argv], env=env).returncode
        finally:
            screen.terminate()
            screen.wait(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("system", choices=("linux", "macos"))
    parser.add_argument("program", type=Path)
    args = parser.parse_args()
    if sys.platform != {"linux": "linux", "macos": "darwin"}[args.system]:
        raise SystemExit(f"This test has to run on {args.system}.")
    program = args.program.resolve()
    if program.suffix == ".app":
        program = program / "Contents/MacOS/VYRE"
    if not program.is_file():
        raise SystemExit(f"{program} does not exist. Build it with tools/ci.py first.")
    if args.system == "linux" and INSIDE not in os.environ:
        sys.exit(own_screen())
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (resource.getrlimit(resource.RLIMIT_CORE)[1],) * 2)
    shutil.rmtree(SHOTS, ignore_errors=True)
    SHOTS.mkdir(parents=True)
    clock = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="vyre-", ignore_cleanup_errors=True) as work:
        t = Test(args.system, program, Path(work).resolve())
        try:
            run(t)
        finally:
            t.end()
            t.desk.stop()
    print(f"{t.good} ok, {t.bad} failed, {time.monotonic() - clock:.0f} s")
    sys.exit(t.bad > 0)


if __name__ == "__main__":
    main()
