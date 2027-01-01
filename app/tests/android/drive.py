"""Steers a debuggable VYRE on one Android device: through its own test mode, by touch, and by asking the pages.

Every adb command names the device, so that another phone on the same computer is never touched.
"""
import base64, json, os, re, socket, subprocess, sys, time, urllib.request
from pathlib import Path

ADB = os.environ.get("ADB") or str(Path(os.environ.get("ANDROID_HOME", "C:/Tools/android-sdk")) / "platform-tools/adb")


class Page:
    """A page's own JavaScript, through the same door as the developer tools of Chromium."""

    def __init__(self, address):
        host, _, path = address.removeprefix("ws://").partition("/")
        self.s = socket.create_connection((host.split(":")[0], int(host.split(":")[1])), timeout=20)
        self.s.sendall(f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.left, self.n, self.events = b"", 0, []
        while b"\r\n\r\n" not in self.left:
            self.left += self.s.recv(4096)
        self.left = self.left.split(b"\r\n\r\n", 1)[1]

    def take(self, n):
        while len(self.left) < n:
            more = self.s.recv(1 << 16)
            if not more:
                raise ConnectionError("the page closed")
            self.left += more
        out, self.left = self.left[:n], self.left[n:]
        return out

    def read(self):
        text = b""
        while True:
            a, b = self.take(2)
            n = b & 127
            if n > 125:
                n = int.from_bytes(self.take(2 if n == 126 else 8), "big")
            part = self.take(n)
            if a & 15 == 8:
                raise ConnectionError("the page closed")
            if a & 15 in (0, 1):
                text += part
                if a & 128:
                    return json.loads(text)

    def post(self, method, **more):
        self.n += 1
        body, mask = json.dumps({"id": self.n, "method": method, "params": more}).encode(), os.urandom(4)
        n = len(body)
        head = bytes([129, 128 | n]) if n < 126 else bytes([129, 254]) + n.to_bytes(2, "big") if n < 65536 else bytes([129, 255]) + n.to_bytes(8, "big")
        self.s.sendall(head + mask + bytes(c ^ mask[i & 3] for i, c in enumerate(body)))
        return self.n

    def send(self, method, **more):
        n = self.post(method, **more)
        while True:
            got = self.read()
            if got.get("id") == n:
                if "error" in got:
                    raise RuntimeError(got["error"])
                return got["result"]
            self.events.append(got)

    def js(self, text, hand=False):
        """`hand`: as if a finger had just touched the page."""
        r = self.send("Runtime.evaluate", expression=text, userGesture=hand, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description") or r["exceptionDetails"]["text"])
        return r["result"].get("value")

    def do(self, text, hand=True):
        """Does not wait for an answer: for what opens a dialog."""
        self.post("Runtime.evaluate", expression=text, userGesture=hand)

    def close(self):
        self.s.close()


class Vyre:
    def __init__(self, serial, app, port=9502):
        self.serial, self.app, self.port, self.bound = serial, app, port, None

    def adb(self, *a, text=True, ok=False, give=None):
        r = subprocess.run([ADB, "-s", self.serial, *a], capture_output=True, timeout=60, input=give)
        if r.returncode and not ok:
            raise SystemExit(f"adb {a}: {r.stderr.decode('utf-8', 'replace')}{r.stdout.decode('utf-8', 'replace')}")
        return r.stdout.decode("utf-8", "replace") if text else r.stdout

    def sh(self, line, **more):
        return self.adb("shell", line, **more)

    def own(self, line, **more):
        """In the app's own folder."""
        return self.adb("shell", f"run-as {self.app} sh -c '{line}'", ok=True, **more)

    def start(self, clear=False, link=None):
        self.sh("settings put global hide_error_dialogs 1; setprop debug.vyre.test 1")
        if clear:
            self.sh(f"pm clear {self.app}")
        self.own("rm -f files/state.txt files/lage.txt")
        self.sh(f"am start -W -n {self.app}/se.cfdigital.vyre.Main" + (f" -a android.intent.action.VIEW -d '{link}'" if link else ""))
        if not self.until(lambda: "# app" in self.own("cat files/state.txt"), 40):
            raise SystemExit("VYRE does not answer:\n" + self.log()[-3000:] + self.crashed()[-5000:])

    def stop(self):
        self.sh(f"am force-stop {self.app}")

    def pid(self):
        return self.sh(f"pidof {self.app}", ok=True).strip()

    def until(self, what, most=20, step=.3):
        end = time.monotonic() + most
        while time.monotonic() < end:
            got = what()
            if got:
                return got
            time.sleep(step)
        return what()

    # What the app says about itself.

    def state(self):
        """The tab on show, and under "tabs" the rows of all."""
        out, part = {"tabs": [], "app": {}}, ""
        for line in self.own("cat files/state.txt").splitlines():
            if line.startswith("# "):
                part = line[2:]
                continue
            f = line.split("\t")
            if part == "tab" and len(f) > 1:
                out[f[0]] = f[1]
            elif part == "app" and len(f) > 1:
                out["app"][f[0]] = f[1]
            elif f[0] == "tab":
                out["tabs"].append(f[1:])
        return out

    def order(self, *fields):
        self.own("cat > files/order.part && mv files/order.part files/order.txt", give="\t".join(map(str, fields)).encode())
        self.until(lambda: not self.own("ls files | grep order.txt"), 15, .1)

    def things(self):
        """What can be seen and touched: {name: (x, y)}, and every text."""
        out = {}
        for line in self.own("cat files/lage.txt").splitlines():
            f = line.split("\t", 1)
            if len(f) == 2:
                l, t, r, b = map(int, f[0].split()[:4])
                out.setdefault(f[1], ((l + r) // 2, (t + b) // 2))
        return out

    def find(self, name, most=8):
        def look():
            all_ = self.things()
            return all_.get(name) or next((p for n, p in all_.items() if n.startswith(name)), None)
        return self.until(look, most, .2)

    def tap(self, name, most=8):
        at = self.find(name, most)
        if not at:
            raise AssertionError(f"nothing is called {name}: {list(self.things())}")
        self.sh(f"input tap {at[0]} {at[1]}")

    def sees(self, *words, most=8):
        """Every one of these words is somewhere on the screen."""
        return bool(self.until(lambda: all(any(w in n for n in self.things()) for w in words), most, .2))

    def android(self, *names):
        """Presses a button in one of Android's own windows, which VYRE cannot see."""
        def look():
            self.sh("uiautomator dump /sdcard/fonster.xml", ok=True)
            seen = self.sh("cat /sdcard/fonster.xml; rm -f /sdcard/fonster.xml", ok=True)
            for name in names:
                m = re.search(r'text="' + re.escape(name) + r'"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', seen)
                if m:
                    return [int(x) for x in m.groups()]
        at = self.until(look, 20, .5)
        if at:
            self.sh(f"input tap {(at[0] + at[2]) // 2} {(at[1] + at[3]) // 2}")
        return bool(at)

    def log(self):
        pid = self.pid()
        return self.adb("logcat", "-d", "-v", "brief", "--pid", pid, "VYRE:V", "AndroidRuntime:E", "chromium:E", "*:S") if pid else ""

    def crashed(self):
        return self.adb("logcat", "-d", "-b", "crash", "-v", "brief")

    def shot(self, path):
        Path(path).write_bytes(self.adb("exec-out", "screencap", "-p", text=False))

    # The pages.

    def pages(self):
        pid = self.pid()
        if self.bound != pid:
            self.adb("forward", f"tcp:{self.port}", f"localabstract:webview_devtools_remote_{pid}")
            self.bound = pid
        try:
            return [p for p in json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=10)) if p["type"] == "page"]
        except (OSError, ValueError):
            return []

    def page(self, part="", most=15):
        """The page whose address has `part` in it, or the one that is seen."""
        def look():
            for p in self.pages():
                if part and part in p["url"] or not part and json.loads(p.get("description") or "{}").get("visible"):
                    return Page(p["webSocketDebuggerUrl"])
        found = self.until(look, most)
        if not found:
            raise AssertionError(f"no page with {part}: {[p['url'] for p in self.pages()]}")
        return found

    def go(self, url, title=None):
        """Opens an address in the tab on show and waits for the page."""
        self.order("go", self.state()["id"], url)
        part = url.split("://")[-1].split("#")[0]
        return self.until(lambda: (lambda s: part in s.get("url", "") and s.get("loading") == "0" and (title is None or title in s["title"]))(self.state()), 25)


good = bad = 0


def ok(name, yes, note=""):
    global good, bad
    print(f"{'ok  ' if yes else 'FEL '} {name}{'' if yes else '   ' + str(note)[:600]}", flush=True)
    if yes:
        good += 1
    else:
        bad += 1
    return yes


def done():
    print(good, "ok,", bad, "bad")
    sys.exit(bad > 0)
