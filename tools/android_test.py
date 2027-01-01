"""Use VYRE on an Android emulator the way a person does, and check what happens.

    python3 tools/android_test.py build/android/release/apk
    python3 tools/android_test.py build/android/release/apk --serial emulator-5556 --short
    python3 tools/android_test.py vyre-mine.apk --only tabs,folders

Given the folder from tools/android.py it uses two APKs. The one that ends with -steered has the code of the released one
and takes orders from adb, so it goes through every check. The one that ends with -test is the released one with a
throwaway signature. It takes no orders, so it is only looked at from the outside. Every check prints a line that starts
with "ok" or "FEL". The exit code is 1 if anything failed. Pictures are in build/android-test.

All pages come from this computer, and the phone has no network, so nothing a check does can reach a real site. The test
removes the app's data and changes settings of the phone, so it refuses everything that is not an emulator.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import android_check
import ci_report
import window_test
from window_test import FILE, Missing, Site, Stuck, until

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "build/android-test"
ADB = str(Path(os.environ.get("ANDROID_HOME") or ".") / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb"))
PHONE = '<meta name=viewport content="width=device-width">'
LONG = "".join(f"<p style='top:{y}px'>Line {y}</p>" for y in range(300, 9000, 300))
window_test.PAGES.update({
    "/ett": PHONE + """<h1 style="top:20px">Ett</h1><a id=a href="/tva" style="top:110px">The second page</a><a id=fil href="/fil" style="top:160px">A file</a>
<a id=ny href="/lank" target=_blank style="top:210px">A new window</a><span id=text style="top:260px">Some text to measure</span>""",
    "/text": PHONE + "<style>p{position:static;width:auto;margin:80px 16px}</style><h1 style='top:20px'>Text</h1><p id=text><span>"
             + "A paragraph with enough words in it to be read, as on most pages. " * 12 + "</span></p>",
    "/tva": PHONE + "<h1 style='top:20px'>Tva</h1>",
    "/tre": PHONE + "<h1 style='top:20px'>Tre</h1>",
    "/lank": PHONE + "<h1 style='top:20px'>Lank</h1>",
    "/lang": PHONE + "<h1 style='top:20px'>Lang</h1><div style='top:0;width:10px;height:9000px'></div>" + LONG,
    "/hemlig": PHONE + "<h1 style='top:20px'>Hemlig</h1><script>console.log('hemlig sida')</script>",
    "/annons": PHONE + "<h1 style='top:20px'>Annons</h1>",
    "/form": PHONE + "<h1 style='top:20px'>Form</h1><input id=q style='top:110px' size=20>",
    "/klocka": PHONE + "<h1 style='top:20px'>Klocka</h1><script>let n=0;setInterval(()=>document.title='Klocka '+n++,250)</script>",
    "/kvitto": PHONE + """<h1 style="top:20px">Kvitto</h1><a id=a href="#" style="top:110px"
onclick="window.open('').document.write('<h1>Betalt</h1>');return false">The receipt</a>""",
    "/falt": PHONE + "<h1 style='top:20px'>Falt</h1>" + "".join(f"<input id=f{n} style='top:{n * 90}px' size=20>" for n in range(1, 40)),
})


window_test.PAGES["/rader"] = PHONE.replace("width>", "width,initial-scale=1>") + "<style>p{position:static;height:80px;margin:0}</style>" + "<p>A row</p>" * 60


class Gone(Exception):
    """The emulator itself has stopped."""


# ------------------------------------------------------------- The phone
READS = re.compile(r"(?:run-as \S+ sh -c '(?:\[ -d \S+ \] && )?)?(?:cat|tail|ls|pidof|dumpsys|getprop|settings get|logcat -b crash -d) [^>;]*$")


class Phone:
    def __init__(self, serial):
        if not re.fullmatch(r"emulator-\d+", serial):
            raise SystemExit("Only an emulator, never somebody's phone")
        self.serial = serial

    def adb(self, *args, ok=False, data=None, wait=60):
        """What a command says, as bytes. `ok` lets it fail."""
        try:
            done = subprocess.run([ADB, "-s", self.serial, *map(str, args)], input=data, capture_output=True, timeout=wait)
        except subprocess.TimeoutExpired:
            raise Stuck(f"adb takes more than {wait} s: {' '.join(map(str, args))[:160]}") from None
        if done.returncode and re.search(rb"device (offline|'[\w-]+' not found)", done.stderr):
            raise Gone("the emulator has stopped")
        if done.returncode and not ok:
            raise Missing(f"adb {' '.join(map(str, args))[:200]}: {(done.stderr + done.stdout).decode('utf-8', 'replace').strip()[:400]}")
        return done.stdout

    def shell(self, line, ok=False, data=None, wait=60):
        # Sometimes no answer comes from the emulator. What only asks for something can be asked again.
        if READS.match(line) and not data:
            try:
                return self.said(line, ok, None, wait / 3)
            except Stuck as error:
                print(f"     asked again: {error}", flush=True)
        return self.said(line, ok, data, wait)

    def said(self, line, ok, data, wait):
        return self.adb("shell", line, ok=ok, data=data, wait=wait).decode("utf-8", "replace").replace("\r\n", "\n")

    def setting(self, space, name, value):
        """Gives back what puts it as it was."""
        before = self.shell(f"settings get {space} {name}").strip()
        self.shell(f"settings put {space} {name} {quoted(str(value))}")
        return lambda: self.shell(f"settings delete {space} {name}" if before == "null" else f"settings put {space} {name} {quoted(before)}")

    def size(self):
        """Width and height as the screen is held now."""
        found = re.search(r"mCurrentDisplayRect=Rect\(0, 0 - (\d+), (\d+)\)|cur=(\d+)x(\d+)", self.shell("dumpsys window displays"))
        return tuple(int(n) for n in found.groups() if n)

    def top(self):
        """The app that has the screen."""
        found = re.search(r"(?:topResumedActivity|mResumedActivity|ResumedActivity)[=:].*? ([\w.]+)/", self.shell("dumpsys activity activities"))
        return found[1] if found else ""

    def shot(self, path):
        path.write_bytes(self.adb("exec-out", "screencap", "-p"))


def quoted(text):
    return "'" + text.replace("'", "'\\''") + "'"


# ------------------------------------------------------------- What VYRE tells
class State:
    """state.txt: the views `tab`, `app` and `tabs` of app/android/views.blood."""

    def __init__(self, text):
        parts, now = {}, []
        for line in text.split("\n"):
            if line.startswith("# "):
                now = parts[line[2:].strip()] = []
            elif line:
                now.append(line.split("\t"))
        self.now = {r[0]: "\t".join(r[1:]) for r in parts.get("tab", [])}
        self.app = {r[0]: "\t".join(r[1:]) for r in parts.get("app", [])}
        self.rows, self.secret = parts.get("tabs", []), parts.get("private", [])
        self.tabs = [dict(zip(("id", "title", "host", "folder", "letters"), r[1:])) for r in self.rows if r[0] == "tab"]
        self.private = [dict(zip(("id", "title", "host", "folder", "letters"), r[1:])) for r in self.secret if r[0] == "tab"]
        self.folders = [dict(zip(("id", "name", "color", "folded", "count"), r[1:])) for r in self.rows if r[0] == "folder"]

    def is_(self, name):
        return self.now.get(name) == "1"

    def titled(self, title):
        return next((t for t in self.tabs + self.private if t["title"] == title), None)

    def __str__(self):
        return "\n".join("     " + " | ".join(r)[:200] for r in ([[f"{k}={v}" for k, v in self.now.items()]] + self.rows[:9] + self.secret[:5]))


class Test:
    def __init__(self, serial, apk, folder):
        self.phone, self.apk, self.site = Phone(serial), apk, Site(folder)
        self.good = self.bad = self.pictures = 0
        self.pid = ""
        self.density = int(re.findall(r"(\d+)", self.phone.shell("wm density"))[-1]) / 160
        self.api = int(self.phone.shell("getprop ro.build.version.sdk"))
        found = re.search(r"Current WebView package \(name, version\): \((.*?)\)", self.phone.shell("dumpsys webviewupdate"))
        self.web = found[1] if found else "?, 0"
        for port in filter(None, (self.site.port, self.site.false_port)):
            self.phone.adb("reverse", f"tcp:{port}", f"tcp:{port}")

    # --------------------------------------------------------- Results
    def ok(self, name, value, note=""):
        print(f"{'ok   ' if value else 'FEL  '}{name}  {note}".rstrip(), flush=True)
        if value:
            self.good += 1
        else:
            self.bad += 1
            print(f"     before it: {self.touches()}", flush=True)
        return bool(value)

    def touches(self):
        """What Android last gave to the apps, and how long ago, and what it threw away. Tells a lost touch from one that VYRE did nothing with."""
        try:
            kept = self.phone.shell("dumpsys input | grep -A 10 RecentQueue", ok=True).split("\n")
            lost = self.phone.shell("logcat -d -v brief -s InputDispatcher", ok=True).split("\n")
        except (Missing, Stuck) as error:
            return str(error)
        out = []
        for line in kept:
            what, age = re.search(r"action=(\w+)", line), re.search(r"age=(\d+)ms", line)
            where = re.search(r"pointers=\[0: \(([\d.]+), ([\d.]+)\)", line) or re.search(r"keyCode=(\w+)", line)
            if what and age:
                out.append(f"{what[1]} {' '.join(where.groups()) if where else ''} {int(age[1]) / 1000:.1f} s ago")
        return "; ".join(out + [l[:150] for l in lost if re.search("drop|stale|ignor", l, re.I)][-3:]) or "nothing"

    def shot(self, name):
        self.pictures += 1
        try:
            self.phone.shot(SHOTS / f"{self.pictures:02}-{name}.png")
        except (Missing, Stuck) as error:
            print(f"     no picture of {name}: {error}")

    def run(self, name, check):
        print(f"--- {name}", flush=True)
        began = time.monotonic()
        try:
            check(self)
        except (Missing, Stuck, LookupError, TypeError, ValueError) as error:
            self.ok(f"{name}: {type(error).__name__}", False, str(error)[:900])
            self.shot(f"FEL-{name}")
        if name != "released" and (fall := self.crash()):
            print(fall)
            self.ok(f"{name}: VYRE did not crash", False)
        print(f"     {time.monotonic() - began:.0f} s", flush=True)

    # --------------------------------------------------------- The app
    def install(self):
        self.app = android_check.manifest(zip_read(self.apk, "AndroidManifest.xml"))[0][1]["package"]
        self.phone.adb("uninstall", self.app, ok=True)
        self.phone.adb("install", "-t", self.apk, wait=240)

    def mine(self, line, ok=False, data=None):
        """Something in the app's own folder, as the app."""
        return self.phone.shell(f"run-as {self.app} sh -c {quoted(line)}", ok=ok, data=data)

    def process(self):
        return self.phone.shell(f"pidof {self.app}", ok=True).strip()

    def clean(self, *rules):
        """As if VYRE had just been installed, but with these own rules in Shield."""
        self.phone.shell(f"pm clear {self.app}")
        self.phone.adb("logcat", "-b", "all", "-c", ok=True)
        if rules:
            self.mine("mkdir -p files/VYRE && cat > files/VYRE/shield.txt", data="".join(r + "\n" for r in rules).encode())
        self.pid = ""

    def start(self, intent="-a android.intent.action.MAIN -c android.intent.category.LAUNCHER"):
        """Starts VYRE, or brings it to the front, and waits until it answers. Gives back the seconds."""
        cold = not self.process()
        if cold:
            self.mine("rm -f files/state.txt files/lage.txt files/order.txt", ok=True)
        began = time.monotonic()
        line = f"am start -W {intent} -n {self.app}/se.cfdigital.vyre.Main"
        try:
            self.phone.shell(line, wait=25)
        except Stuck:
            # Android may forget to say that the start is over, when the app has just been cleared. VYRE tells it below.
            print("     Android never said that the start was over", flush=True)
            if not self.process():
                self.phone.shell(line.replace(" -W", ""))
        if not until(lambda: "# app" in self.mine("cat files/state.txt", ok=True) and self.mine("cat files/lage.txt", ok=True), 40, 0.2):
            raise Stuck("VYRE does not answer after its start")
        self.pid = self.pid or self.process()
        return time.monotonic() - began

    def alive(self):
        return bool(self.pid) and self.process() == self.pid

    def crash(self):
        """What Android says about a crash of this app, if there was one."""
        text = self.phone.shell("logcat -b crash -d -v brief", ok=True)
        if self.app not in text:
            return ""
        return "\n".join(["=== crash: VYRE ended", *text.split("\n")[-60:], "=== end"])

    # --------------------------------------------------------- What it tells
    def state(self):
        # The file is there after VYRE has ended too.
        text = self.mine(f"[ -d /proc/{self.pid} ] && cat files/state.txt", ok=True)
        if "# app" not in text:
            raise Missing("VYRE does not run")
        return State(text)

    def when(self, test, wait=12.0):
        """Waits until the state is as it should be. Gives back the last state, or None."""
        return until(lambda: (lambda s: s if test(s) else None)(self.state()), wait, 0.2)

    def places(self):
        """Everything with a name on the screen, the lowest first: (name, kind, left, top, right, bottom)."""
        out = []
        for line in self.mine("cat files/lage.txt", ok=True).split("\n"):
            where, _, name = line.partition("\t")
            words = where.split()
            if len(words) > 4:
                out.append((name, " ".join(words[4:]), *map(int, words[:4])))
        return out

    def kind(self, kind):
        """What is shown by this class of VYRE or Android."""
        return [r for r in self.places() if re.split(r"[ $]", r[1].split(" +")[0].split(" =")[0])[-1] == kind]

    def seen(self, name, wait=0.0):
        """The place of what has this name, or else begins with it. What lies on top comes first."""
        def look():
            rows = self.places()[::-1]
            return next((r for r in rows if r[0] == name), None) or next((r for r in rows if r[0].startswith(name)), None)
        return until(look, wait, 0.2)

    def gone(self, name, wait=6.0):
        return until(lambda: not self.seen(name), wait, 0.2)

    def names(self):
        return ", ".join(dict.fromkeys(r[0][:50] for r in self.places() if r[0]))

    def order(self, *lines):
        """Lines for the core, for what a check needs before it begins. What is checked is done by touch."""
        self.mine("cat > files/order.part && mv files/order.part files/order.txt", data=("\n".join("\t".join(map(str, l)) for l in lines)).encode())
        if not until(lambda: not self.mine("ls files/order.txt", ok=True).strip(), 8, 0.1):
            raise Stuck("the order is not taken")
        time.sleep(0.3)

    # --------------------------------------------------------- Fingers and keys
    def tap(self, name, wait=10.0, part=0.5):
        there = self.seen(name)
        r = there or self.seen(name, wait)
        if not r:
            raise Missing(f"nothing is called {name}. There is: {self.names()}")
        # A menu slides in, and a finger aims at the row where it stops. So it does at what has just come.
        if not there or re.split(r"[ $]", r[1].split(" +")[0])[-1] in ("Line", "Tile"):
            r = until(lambda: self.still(name), 4) or r
        self.touch(f"input tap {round(r[2] + (r[4] - r[2]) * part)} {(r[3] + r[5]) // 2}")

    def touch(self, line):
        """A touch that VYRE has to get. After one at the lowest edge Android looks for the gesture of Home, and a slow phone
        may still do so when the next one comes. That one is then lost to every app, and a person touches again. A touch that
        has come and that nothing is done with is not made again: that would be a fault of VYRE."""
        def came():
            found = re.match(r"touches (\d+)", self.mine("tail -n 1 files/lage.txt", ok=True))
            return found and int(found[1])
        for _ in range(3):
            before = came()
            self.phone.shell(line)
            if until(lambda: came() != before, 3, 0.05):
                return
            print(f"     Android kept a touch for itself: {line[:60]}", flush=True)

    def still(self, name):
        """The place of this, or nothing while it moves."""
        r = self.seen(name)
        time.sleep(0.4)
        return r if r and r == self.seen(name) else None

    def settled(self, wait=6.0):
        """Waits until nothing on the screen moves. What is told is a moment old, and a slow phone draws it in steps."""
        def same():
            before = self.places()
            time.sleep(0.5)
            return before and before == self.places()
        return until(same, wait, 0.1)

    def hold(self, name, wait=10.0):
        # A finger that stays has to stay on the same thing, and what is above a keyboard moves while it comes.
        r = until(lambda: self.still(name), wait) or self.seen(name)
        if not r:
            raise Missing(f"nothing is called {name}. There is: {self.names()}")
        x, y = (r[2] + r[4]) // 2, (r[3] + r[5]) // 2
        self.touch(f"input swipe {x} {y} {x} {y} 900")

    def swipe(self, x, y, u, v, ms=250):
        self.touch(f"input swipe {round(x)} {round(y)} {round(u)} {round(v)} {ms}")

    def pull(self, page, x, y, u, v, ms=300):
        """Moves the page with a finger. `input` leaves out moves when the phone is slow, and a page that got none has not been pulled."""
        for _ in range(3):
            before = page.js("scrollY")
            self.swipe(x, y, u, v, ms)
            if until(lambda: page.js("scrollY") != before, 2):
                return True
            print("     the page did not get the pull")
        return False

    def drag(self, x, y, u, v, steps=6, sure=True):
        """A slow finger that is at the end before it leaves. Use it when the length of the way is what counts.
        `sure` takes a moment after it, to see that it came."""
        if self.api < 30:
            return self.swipe(x, y, u, v, 800)
        way = [(round(x + (u - x) * n / steps), round(y + (v - y) * n / steps)) for n in range(steps + 1)]
        moves = [("DOWN", way[0])] + [("MOVE", at) for at in way[1:]] + [("UP", way[-1])]
        (self.touch if sure else self.phone.shell)("; ".join(f"input motionevent {what} {at[0]} {at[1]}" for what, at in moves))

    def swipe_back(self, part):
        """A swipe of Back that is let go when it has come so far. adb has no finger for it."""
        self.order((f"~back {part}",))
        time.sleep(0.8)

    def key(self, name):
        self.phone.shell(f"input keyevent KEYCODE_{name}")

    def type(self, text):
        self.phone.shell(f"input text {quoted(text.replace(' ', '%s'))}")

    def tap_in(self, page, what):
        """A real touch on something in the page."""
        x, y = page.js(f"(r=>{{const v=visualViewport,k=v.scale*devicePixelRatio;return[(r.x+r.width/2-v.offsetLeft)*k,(r.y+r.height/2-v.offsetTop)*k]}})"
                       f"(document.querySelector('{what}').getBoundingClientRect())")
        web = next((r for r in self.places() if r[1].endswith(" Web")), None)
        if not web:
            raise Missing("no page is on the screen")
        self.touch(f"input tap {round(web[2] + x)} {round(web[3] + y)}")

    # --------------------------------------------------------- Pages
    def full(self, path):
        return path if "://" in path else self.site.here + path

    def came(self, path, wait=20.0):
        url = self.full(path)
        return self.when(lambda s: s.now["url"] == url and not s.is_("loading") and s.now["state"] != "wrong", wait)

    def go(self, path):
        """Opens a page in the tab on show, by an order."""
        last = len(self.site.pages)
        self.order(("go", self.state().now["id"], self.full(path)))
        if not self.came(path):
            raise Missing(f"{path} did not open\n{self.state()}")
        return self.site.page("/" + self.full(path).split("/", 3)[3], last, 10)

    def fresh(self, path=None, *rules):
        """A new VYRE with one tab, and a page in it if `path` says so."""
        self.clean(*rules)
        self.start()
        return self.go(path) if path else None

    def write(self, text):
        """In the field that is open."""
        if not until(lambda: next((r for r in self.places() if "EditText" in r[1]), None), 8, 0.2):
            raise Missing(f"no field to write in. There is: {self.names()}")
        self.type(text)
        self.key("ENTER")

    def new_tab(self, path):
        last = len(self.site.pages)
        self.tap("New tab")
        self.write(self.full(path)[7:])
        if not self.came(path):
            raise Missing(f"{path} did not open in a new tab\n{self.state()}")
        return self.site.page(path, last, 10)

    def overview(self):
        self.tap("Tabs, ")
        if not self.seen("Back to the page", 8):
            raise Missing(f"the tabs are not shown. There is: {self.names()}")

    def crosses(self):
        """The crosses of the tabs on the screen, the lowest first."""
        return sorted((r for r in self.places() if r[0].startswith("Close ")), key=lambda r: -r[3])

    def writes(self):
        return "mInputShown=true" in self.phone.shell("dumpsys input_method")

    # --------------------------------------------------------- The phone around it
    def network(self, on):
        """This computer is there either way, because it is reached through adb."""
        self.phone.shell(f"cmd connectivity airplane-mode {'disable' if on else 'enable'}")

    @contextlib.contextmanager
    def online(self):
        self.network(True)
        try:
            yield
        finally:
            self.network(False)

    @contextlib.contextmanager
    def changed(self, space, name, value):
        undo = self.phone.setting(space, name, value)
        try:
            yield
        finally:
            undo()

    @contextlib.contextmanager
    def turned(self, way):
        with self.changed("system", "accelerometer_rotation", 0), self.changed("system", "user_rotation", way):
            if way % 2:
                until(lambda: self.phone.size()[0] > self.phone.size()[1], 10)
            self.settled()
            yield
        until(lambda: self.phone.size()[0] < self.phone.size()[1], 10)


def zip_read(apk, name):
    import zipfile
    with zipfile.ZipFile(apk) as z:
        return z.read(name)


# ------------------------------------------------------------- The checks
def check_start(t):
    t.clean()
    took = t.start()
    s = t.state()
    t.ok("VYRE starts with one empty tab", s.now["state"] == "start" and len(s.tabs) == 1, f"after {took:.1f} s")
    wide, high = t.phone.size()
    for name in ("Search with ", "New tab", "Tabs, 1 open", "Menu"):
        r = t.seen(name, 5)
        if not t.ok(f"“{name.strip()}” is there and low enough for the thumb", r and r[3] > high * 0.8, "" if r else t.names()):
            continue
        across, down = (r[4] - r[2]) / t.density, (r[5] - r[3]) / t.density
        t.ok("and it is large enough for a finger", across > 47 and down > 47, f"{across:.0f} x {down:.0f} dp")
    t.shot("start")
    t.ok("nothing sticks out from the screen", not (odd := [r[0] for r in t.places() if r[2] < 0 or r[4] > wide or r[5] > high]), str(odd or ""))


def check_address(t):
    t.fresh()
    t.tap("Search with ")
    field = until(lambda: next((r for r in t.places() if "EditText" in r[1]), None), 8, 0.2)
    t.ok("a touch on the address opens a field", field)
    t.shot("address")
    t.write(f"127.0.0.1:{t.site.port}/ett")
    s = t.came("/ett")
    t.ok("an address that is typed opens", s, "" if s else "\n" + str(t.state()))
    t.ok("the title of the page arrives", t.when(lambda s: s.now["title"] == "Ett", 6))
    t.ok("the toolbar shows the site", t.seen("Address, 127.0.0.1", 5), t.names())
    t.ok("an address without encryption is not shown as safe", t.state().now["state"] == "plain")
    page = t.site.page("/ett")
    t.ok("the page fits the screen", 300 < page.js("innerWidth") < 700, f"{page.js('innerWidth')} wide")
    t.shot("page")


def check_search(t):
    t.fresh()
    t.tap("Search with Qwant")
    t.write("trains in norway")
    s = t.when(lambda s: "qwant.com" in s.now["url"] and s.now["state"] == "wrong", 20)
    t.ok("words become a search", s and re.search(r"q=trains(\+|%20)in(\+|%20)norway", s.now["url"]), t.state().now["url"])
    t.ok("without a network VYRE says so", t.seen("You are offline", 5), t.names())
    t.shot("offline")


def check_back(t):
    page = t.fresh("/ett")
    t.tap_in(page, "#a")
    t.ok("a touch on a link opens it", t.came("/tva"))
    t.key("BACK")
    t.ok("Back goes to the page before", t.came("/ett"))
    t.ok("and forward is possible", t.when(lambda s: s.is_("forward"), 4))
    t.tap("Menu")
    t.tap("Forward")
    t.ok("Forward in the menu", t.came("/tva"))
    t.key("BACK")
    t.came("/ett")
    t.key("BACK")
    t.ok("Back from the first page goes to the start page", t.when(lambda s: s.now["state"] == "start", 8), "" if t.state().now["state"] == "start" else str(t.state()))
    t.tap("Menu")
    t.key("BACK")
    t.ok("Back closes the menu and nothing else", t.gone("Settings") and t.phone.top() == t.app)
    t.key("BACK")
    t.ok("Back leaves VYRE when there is nothing left", until(lambda: t.phone.top() != t.app, 8), t.phone.top())
    t.ok("and it lives on behind", t.alive())
    t.start()
    t.ok("coming back is the same VYRE", t.alive() and len(t.state().tabs) == 1)


def check_tabs(t):
    t.fresh("/ett")
    t.tap("New tab")
    t.ok("New tab opens a field to write in", until(lambda: any("EditText" in r[1] for r in t.places()), 8))
    t.shot("new-tab")
    t.write(f"127.0.0.1:{t.site.port}/tva")
    t.ok("an address opens in the new tab", t.came("/tva"))
    t.ok("the toolbar counts them", t.seen("Tabs, 2 open", 4), t.names())
    t.settled()
    t.new_tab("/tre")
    t.overview()
    t.ok("the overview has all three", all(t.seen(n, 4) for n in ("Ett", "Tva", "Tre")) and t.seen("3 tabs"), t.names())
    t.shot("overview")
    t.tap("Ett")
    t.ok("a touch on a tab shows it", t.when(lambda s: s.now["title"] == "Ett", 6) and t.gone("Back to the page"))
    t.overview()
    t.tap("Close Tva")
    t.ok("the cross closes a tab", t.when(lambda s: not s.titled("Tva") and len(s.tabs) == 2, 6))
    t.ok("and offers to undo it", t.seen("Undo", 3), t.names())
    t.shot("undo")
    t.tap("Undo", 2)
    s = t.when(lambda s: len(s.tabs) == 3, 6)
    t.ok("Undo puts it back in its place", s and [x["title"] for x in s.tabs] == ["Ett", "Tva", "Tre"], "" if s else str(t.state()))
    t.settled()
    r = t.seen("Tre", 4)
    wide = t.phone.size()[0]
    t.swipe(wide * 0.3, (r[3] + r[5]) / 2, wide * 0.85, (r[3] + r[5]) / 2, 200)
    t.ok("a swipe closes a tab", t.when(lambda s: not s.titled("Tre") and len(s.tabs) == 2, 6), str(len(t.state().tabs)))
    t.key("BACK")
    t.ok("Back leaves the overview", t.gone("Back to the page") and t.phone.top() == t.app)


def check_thumb(t):
    """Many tabs are closed with one thumb at one place, and a selection ends where the list was."""
    t.fresh("/ett")
    t.order(*[("open", t.full(f"/tva?{n}"), "behind") for n in range(14)])
    t.when(lambda s: len(s.tabs) == 15, 8)

    def three(where):
        """Three touches at the lowest cross, each as soon as the list has closed up."""
        wide, high = t.phone.size()
        for _ in range(2):
            t.swipe(wide * 0.4, high * 0.6, wide * 0.4, high * 0.2, 120)
        time.sleep(1.2)
        before, r = len(t.state().tabs), t.crosses()[0]
        for n in range(3):
            t.phone.shell(f"input tap {(r[2] + r[4]) // 2} {(r[3] + r[5]) // 2}")
            time.sleep(0.7)
            if n == 0:
                t.shot(f"closed-{where}")
        now = len(t.state().tabs)
        t.ok(f"three touches at one place close three tabs ({where})", now == before - 3, f"{before} -> {now}")
        t.tap("Undo", 3)
        t.ok("and one Undo brings them back", t.when(lambda s: len(s.tabs) == before, 6), str(len(t.state().tabs)))

    t.overview()
    three("overview")
    before = t.kind("Row")
    t.hold(before[-1][0])
    t.ok("holding selects", t.seen("1 selected", 4), t.names())
    t.swipe_back(0.9)
    t.ok("a swipe of Back ends the selection", t.gone("1 selected") and t.seen("Back to the page"), t.names())
    t.ok("and the list stands where it did", [r[3] for r in t.kind("Row")] == [r[3] for r in before], f"{[r[3] for r in before][:4]} -> {[r[3] for r in t.kind('Row')][:4]}")
    with t.changed("secure", "show_ime_with_hard_keyboard", 1):
        t.tap("Search ")
        until(t.writes, 8)
        t.type("127")
        time.sleep(0.6)
        t.key("BACK")
        until(lambda: not t.writes(), 6)
        three("search")
        t.hold(t.kind("Row")[-1][0])
        t.seen("1 selected", 4)
        t.swipe_back(0.9)
        field = next((r for r in t.places() if "EditText" in r[1]), None)
        t.ok("a selection in a search ends in the same search", field and field[0] == "127", field[0] if field else t.names())
        t.ok("without the keyboard over what was found", not t.writes())


def check_reopen(t):
    """What was closed is there after a restart too."""
    t.fresh("/ett")
    t.new_tab("/tva")
    t.overview()
    t.tap("Menu")
    t.tap("Close all tabs")
    t.ok("Close all tabs leaves an empty one", t.when(lambda s: len(s.tabs) == 1 and s.now["state"] == "start", 6), "" if len(t.state().tabs) == 1 else str(t.state()))
    t.key("HOME")
    time.sleep(3)
    t.phone.shell(f"am force-stop {t.app}")
    t.pid = ""
    t.start()
    t.overview()
    t.tap("Menu")
    t.tap("Reopen ")
    s = t.when(lambda s: s.titled("Ett") and s.titled("Tva"), 8)
    t.ok("closed tabs come back, also after a restart", s, "" if s else str(t.state()))


def check_folders(t):
    t.fresh("/ett")
    t.new_tab("/tva")
    t.new_tab("/tre")
    t.overview()
    t.hold("Ett")
    t.ok("holding a tab selects it", t.seen("1 selected", 4), t.names())
    t.tap("Tva")
    t.ok("a touch selects one more", t.seen("2 selected", 4), t.names())
    t.shot("selected")
    t.tap("New folder")
    s = t.when(lambda s: s.folders and s.folders[0]["count"] == "2", 6)
    t.ok("they go into a new folder", s, "" if s else str(t.state()))
    if until(lambda: any("EditText" in r[1] for r in t.places()), 5):
        t.type("Resan")
    t.ok("the folder gets the name that is typed", t.when(lambda s: s.folders and s.folders[0]["name"] == "Resan", 6), "" if t.state().folders else "no folder")
    t.shot("folder-name")
    for _ in range(3):
        if t.seen("Remove the folder, keep the tabs"):
            t.key("BACK")
            time.sleep(0.6)
    t.shot("folder")
    band = next((r for r in t.places()[::1] if r[0].startswith("Resan") and "Strip" not in r[1] and "Chip" not in r[1]), None)
    t.ok("the folder is in the list", band, t.names())
    t.tap(band[0] if band else "Resan")
    t.ok("a touch on the folder folds it", t.when(lambda s: s.folders and s.folders[0]["folded"] == "1", 6))
    t.ok("and its tabs are out of the way", t.gone("Ett", 4), t.names())
    t.shot("folded")
    t.key("HOME")
    t.start()
    t.ok("leaving VYRE changes nothing", t.state().folders and t.alive())


def check_sleep(t):
    page = t.fresh("/lang")
    page.js("scrollTo(0,3000)")
    t.ok("the place in the page is known", t.when(lambda s: True) and until(lambda: page.js("scrollY") > 2900, 3))
    time.sleep(1.6)
    t.new_tab("/tva")
    t.ok("both pages are loaded", t.when(lambda s: sum("l" in x["letters"] for x in s.tabs) == 2, 4))
    t.overview()
    t.tap("Menu")
    t.tap("Free memory now")
    t.ok("Free memory now puts the hidden page away", t.when(lambda s: sum("l" in x["letters"] for x in s.tabs) == 1, 8), str(t.state()))
    last = len(t.site.pages)
    t.tap("Lang")
    t.ok("the tab wakes when it is opened", t.came("/lang") and t.site.alive(last, path="/lang") or until(lambda: t.site.alive(last, path="/lang"), 10))
    page = t.site.page("/lang", last, 10)
    t.ok("and stands where it was left", until(lambda: abs(page.js("scrollY") - 3000) < 60, 8), f"{page.js('scrollY'):.0f}")


def check_killed(t):
    page = t.fresh("/lang")
    page.js("scrollTo(0,2400)")
    time.sleep(1.6)
    t.new_tab("/tva")
    t.order(("folder", "new", t.state().titled("Tva")["id"]))
    t.key("BACK")
    folder = t.when(lambda s: s.folders, 4)
    t.order(("new", 1))
    if t.when(lambda s: s.private, 5) or int(re.search(r", (\d+)", t.web)[1]) > 124:
        t.order(("go", t.state().now["id"], t.full("/hemlig")))
        t.ok("a private tab is open", t.when(lambda s: s.titled("Hemlig"), 15))
        t.site.page("/hemlig", 0, 10).js("document.cookie='spar=hemlig;max-age=9999';localStorage.spar='hemlig'")
    else:
        print("     this WebView is too old for private tabs")
    t.order(("show", t.state().titled("Lang")["id"]))
    t.came("/lang")
    before = t.state()
    t.key("HOME")
    # The engine writes what a page saves after a few seconds.
    time.sleep(6)
    t.mine(f"kill -9 {t.process()}")
    t.ok("Android takes the whole process", until(lambda: not t.process(), 5))
    left = t.mine("grep -rl hemlig files/VYRE 2>/dev/null", ok=True).strip()
    t.ok("VYRE has written nothing about a private tab", not left, left[:300])
    last, t.pid = len(t.site.pages), ""
    t.start()
    s = t.state()
    t.ok("the tabs are back", [x["title"] for x in s.tabs] == [x["title"] for x in before.tabs], "" if len(s.tabs) == len(before.tabs) else str(s))
    t.ok("the folder too", not folder or [(f["name"], f["count"]) for f in s.folders] == [(f["name"], f["count"]) for f in before.folders])
    t.ok("the same tab is shown, and it loads", s.now["title"] == "Lang" and until(lambda: t.site.alive(last, path="/lang"), 15), s.now["title"])
    page = t.site.page("/lang", last, 10)
    t.ok("where it was left", until(lambda: abs(page.js("scrollY") - 2400) < 60, 8), f"{page.js('scrollY'):.0f}")
    t.ok("private tabs are gone", not s.private)
    left = until(lambda: not t.mine("grep -rl hemlig . 2>/dev/null", ok=True).strip(), 8)
    t.ok("and what their pages saved", left, "" if left else t.mine("grep -rl hemlig . 2>/dev/null", ok=True)[:300])
    t.ok("only the tab on show is loaded", sum("l" in x["letters"] for x in s.tabs) == 1)


def ticks(t, when):
    """The title of /klocka changes as long as the page's own timers run."""
    was = t.when(lambda s: s.now["title"].startswith("Klocka "), 10)
    t.ok(f"the page goes on {when}", was and t.when(lambda s: s.now["title"].startswith("Klocka ") and s.now["title"] != was.now["title"], 4),
         t.state().now["title"])


def ended(t):
    """Android takes the whole process of a VYRE that nobody sees."""
    t.key("HOME")
    time.sleep(2)
    t.mine(f"kill -9 {t.process()}")
    if not until(lambda: not t.process(), 5):
        raise Stuck("the process does not end")
    t.pid = ""


def check_rebuilt(t):
    """Android may build the window again in the middle of everything, and end VYRE when nobody sees it."""
    link = "-a android.intent.action.VIEW -d " + t.full("/tva")
    t.fresh("/klocka")
    number = t.state().now["id"]
    # What the user chose is an empty VYRE when VYRE is started, and this is not to start it.
    t.order(("set", "återställ", "av"), ("new", 1))
    secret = t.when(lambda s: s.is_("private"), 5)
    if secret:
        t.go("/klocka").js("document.cookie='spar=hemlig;max-age=9999';localStorage.spar='hemlig'")
    else:
        print("     this WebView is too old for private tabs")
    if t.api >= 31:
        colours = {"android.theme.customization.system_palette": "B33B15", "android.theme.customization.color_source": "preset"}
        for what, name, value in (("bold text", "font_weight_adjustment", 300), ("new colours", "theme_customization_overlay_packages", json.dumps(colours))):
            with t.changed("secure", name, value):
                time.sleep(2.5)
                s = t.state()
                same = t.alive() and s.now["id"] == (secret or s).now["id"] and s.now["state"] == "plain"
                t.ok(f"the same tab is there with {what}", same, "" if same else str(s))
                ticks(t, f"with {what}")
    traces = lambda: t.mine("grep -rl hemlig . 2>/dev/null", ok=True).strip()
    if secret:
        t.ok("what the private page saved is on the phone", until(traces, 12, 0.5))
    t.start(link + " -f 0x10008000")
    s = t.came("/tva")
    there = s and t.alive() and len(s.tabs) == 2 and s.tabs[0]["host"]
    t.ok("a link that starts VYRE over leaves the tabs", there, "" if there else str(t.state()))
    t.order(("show", number))
    ticks(t, "after it")
    if secret:
        t.ok("the private tab is gone", not t.state().private)
        t.ok("and what its page saved", until(lambda: not traces(), 15, 0.5), traces()[:300])
    ended(t)
    t.start()
    s = t.state()
    there = len(s.tabs) == 2 and s.now["state"] != "start"
    t.ok("the tabs are back when Android has ended VYRE", there, "" if there else str(s))
    ticks(t, "again")
    t.key("HOME")
    time.sleep(2)
    held = re.findall(r"(?:Stack|RootTask) id=(\d+)|taskId=\d+: (\S+?)/", t.phone.shell("am stack list"))
    task = next((held[n - 1][0] for n in range(1, len(held)) if held[n][1] == t.app), None)
    if not task:
        raise Missing("VYRE is not among the tasks")
    t.phone.shell(f"am stack remove {task}")
    t.ok("taken from the list of apps, VYRE ends", until(lambda: not t.process(), 8))
    t.pid = ""
    t.start()
    s = t.state()
    empty = s.now["state"] == "start" and len(s.tabs) == 1
    t.ok("and then it starts empty, as the user chose", empty, "" if empty else str(s))


def check_waiting(t):
    """A tab where nothing has come yet is not an unused one."""
    def look_and_leave(name):
        t.tap(name)
        if not until(lambda: any("EditText" in r[1] for r in t.places()), 8, 0.2):
            raise Missing(f"no field to write in. There is: {t.names()}")
        time.sleep(0.5)
        t.key("BACK")
        until(lambda: not any("EditText" in r[1] for r in t.places()), 8, 0.2)
        time.sleep(0.5)

    page = t.fresh("/kvitto")
    t.site.gate.clear()
    try:
        t.start("-a android.intent.action.VIEW -d " + t.full("/trog"))
        t.when(lambda s: len(s.tabs) == 2 and s.is_("loading"), 8)
        look_and_leave("Address, ")
        s = t.state()
        t.ok("a page that takes its time keeps its tab when its address is looked at", len(s.tabs) == 2, "" if len(s.tabs) == 2 else str(s))
    finally:
        t.site.gate.set()
    s = t.came("/trog")
    t.ok("and comes", s, "" if s else str(t.state()))
    t.order(("close", t.state().now["id"]))
    t.came("/kvitto")
    t.tap_in(page, "#a")
    s = t.when(lambda s: len(s.tabs) == 2 and s.now["state"] == "blank", 8)
    t.ok("a page writes in a window of its own", s, "" if s else str(t.state()))
    look_and_leave("about:blank")
    s = t.state()
    t.ok("and the window stays when its address is looked at", len(s.tabs) == 2, "" if len(s.tabs) == 2 else str(s))


def check_language(t):
    """Android has a page of its own where the language of an app is chosen."""
    if t.api < 33:
        print("     this Android has no language for each app")
        return
    there = lambda: re.search(r"\[(.*?)\]", t.phone.shell(f"cmd locale get-app-locales {t.app} --user 0"))[1]

    def agreed(language):
        """And stays so: each of the two could answer the other for ever."""
        # Older versions of Android write "in" for Indonesian.
        both = lambda: t.state().app["choice"] == language and re.sub("^in", "id", there()).startswith(language)
        return until(both, 8, 0.3) and not until(lambda: not both(), 2.5, 0.3)

    t.fresh()
    t.order(("set", "språk", "sv"))
    t.ok("a language chosen in VYRE is Android's for it too", agreed("sv") and t.seen("Sök med ", 5), there())
    t.phone.shell(f"cmd locale set-app-locales {t.app} --user 0 --locales id")
    t.ok("one chosen in Android is VYRE's", agreed("id") and not t.seen("Sök med "), there())
    t.key("HOME")
    time.sleep(1)
    t.phone.shell(f"cmd locale set-app-locales {t.app} --user 0 --locales en")
    t.start()
    t.ok("also while VYRE is not seen", agreed("en") and t.seen("Search with ", 5), there())
    t.order(("set", "språk", "zh"))
    t.ok("the last choice counts", agreed("zh"), there())


def check_shield(t):
    host = f"http://localhost:{t.site.port}/annons"
    other = f"http://vyre.localhost:{t.site.port}/annons"
    # The address of a server that Shield knows is in the page as well. Nobody gets there without a network.
    t.site.known = True
    t.fresh(None, "127.0.0.1")
    page = t.go(host)
    t.ok("the page's own things load", until(lambda: page.js("window.vanlig") == 1, 5))
    t.ok("an own rule stops a request", page.js("window.egen") is None and "/egen.js" not in t.site.seen)
    s = t.when(lambda s: int(s.now["blocked"] or 0) >= 2, 6)
    t.ok("a known advertising server is stopped as well", s, t.state().now["blocked"])

    def sheet():
        # A page without encryption has a warning in front of its name, and the shield is in the sheet behind it.
        t.tap("Not secure")
        t.seen("Shield is ", 5)
    sheet()
    t.ok("the sheet of the site says how many", t.seen("2 ads and trackers stopped", 3) or t.seen("Shield is on, 2", 1), t.names())
    t.shot("site-sheet")
    last = len(t.site.pages)
    t.tap("Shield is on")
    t.ok("a touch pauses it for the site", t.when(lambda s: s.now["shield"] == "paused", 6), t.state().now["shield"])
    page = t.site.page("/annons", last, 12)
    t.ok("and the page gets what was stopped", until(lambda: page.js("window.egen") == 1, 6))
    page = t.go(other)
    t.ok("other sites still have it", t.state().now["shield"] == "on" and page.js("window.egen") is None, t.state().now["shield"])
    page = t.go(host)
    t.ok("it is still paused when the site is opened again", t.state().now["shield"] == "paused" and until(lambda: page.js("window.egen") == 1, 6))
    sheet()
    t.shot("site-sheet-paused")
    last = len(t.site.pages)
    t.tap("Shield is paused")
    page = t.site.page("/annons", last, 12)
    t.ok("a touch turns it on again", t.when(lambda s: s.now["shield"] == "on", 6) and page.js("window.egen") is None)


def check_private(t):
    page = t.fresh("/ett")
    page.js("document.cookie='vem=jag;max-age=9999';localStorage.vem='jag'")
    t.tap("Menu")
    t.shot("menu")
    t.tap("New private tab")
    t.write(f"127.0.0.1:{t.site.port}/hemlig")
    s = t.came("/hemlig")
    t.ok("a private tab opens a page", s and s.is_("private") and len(s.private) == 1, "" if s else str(t.state()))
    page = t.site.page("/hemlig")
    t.ok("it knows nothing of the ordinary ones", page.js("document.cookie+(localStorage.vem||'')") == "", page.js("document.cookie"))
    page.js("document.cookie='vem=hemlig;max-age=9999';localStorage.vem='hemlig'")
    t.shot("private")
    t.overview()
    t.ok("private tabs have a list of their own", t.seen("Hemlig", 4) and not t.seen("Ett"), t.names())
    t.shot("private-overview")
    t.tap("Close Hemlig")
    t.ok("the tab closes", t.when(lambda s: not s.private, 6))
    left = until(lambda: not t.mine("grep -rl hemlig . 2>/dev/null", ok=True).strip(), 10, 1)
    t.ok("and leaves nothing on the phone", left, t.mine("grep -rl hemlig . 2>/dev/null", ok=True).strip()[:300])
    t.order(("new", 1))
    page = t.go("/hemlig")
    t.ok("the next private tab begins from nothing", page.js("document.cookie+(localStorage.vem||'')") == "")
    if t.pid:
        said = t.phone.shell(f"logcat -d --pid {t.pid}", ok=True)
        t.ok("nothing private is in Android's log", "hemlig" not in said, next((l for l in said.split("\n") if "hemlig" in l), "")[:200])


def check_outside(t):
    t.fresh("/ett")
    t.key("HOME")
    until(lambda: t.phone.top() != t.app, 5)
    t.start(f"-a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d {t.full('/tva')}")
    s = t.came("/tva")
    t.ok("a link from another app opens in a new tab in front", s and len(s.tabs) == 2 and not s.is_("private"), "" if s else str(t.state()))
    t.key("BACK")
    t.ok("Back closes it", t.when(lambda s: len(s.tabs) == 1, 6))
    t.ok("and goes back to the other app", until(lambda: t.phone.top() != t.app, 6), t.phone.top())
    t.start(f"-a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT {quoted('Look at this: ' + t.full('/tre') + ' nice')}")
    t.ok("shared text opens the address in it", t.came("/tre"), "" if t.state().now["url"].endswith("/tre") else str(t.state()))
    t.order(("new", 1))
    t.start(f"-a android.intent.action.VIEW -d {t.full('/lank')}")
    s = t.came("/lank")
    t.ok("a link never opens in a private tab", s and not s.is_("private"))
    for bad in ("file:///data/data/" + t.app + "/files/VYRE/flikar.txt", "javascript:document.title='x'", "content://settings/system", "vyre://start",
                "intent://x#Intent;scheme=tel;end", "data:text/html,hej"):
        t.start(f"-a android.intent.action.VIEW -d {quoted(bad)}")
        time.sleep(1)
        s = t.state()
        wrong = s.now["url"].split(":")[0] not in ("", "http", "https")
        t.ok(f"another app cannot open {bad.split(':')[0]}:", not wrong and t.alive() and t.phone.top() == t.app, s.now["url"][:120])


def check_long(t):
    """Links for signing in can be very long, and a part of one leads somewhere else."""
    page = t.fresh("/ett")
    page.js("history.pushState(0,'','#'+'x'.repeat(150000))")
    s = t.when(lambda s: not s.now["url"], 6)
    t.ok("a page with an address too long to keep has its name and nothing to copy", s and s.now["host"] == "127.0.0.1" and t.seen("Address, 127.0.0.1", 3), t.names())
    ended(t)
    t.start()
    t.ok("and the next time the page before it opens", t.came("/ett"), t.state().now["url"][:80])
    link = "/tva#" + "y" * 20000
    t.start(f"-a android.intent.action.VIEW -d {t.full(link)}")
    t.ok("a very long link opens whole", t.came(link) and t.site.page("/tva").js("location.hash.length") == 20001, len(t.state().now["url"]))
    t.tap("Address, ")
    if not until(lambda: any("EditText" in r[1] for r in t.places()), 8, 0.2):
        raise Missing(f"no field to write in. There is: {t.names()}")
    t.key("MOVE_END")
    t.write("z")
    t.ok("and can be changed in the field", t.came(link + "z"), len(t.state().now["url"]))
    ended(t)
    t.start(f"-a android.intent.action.VIEW -d {t.full('/tre')}")
    s = t.came("/tre")
    t.ok("a link to a VYRE that Android has ended opens beside the tabs", s and len(s.tabs) == 3, "" if s and len(s.tabs) == 3 else str(t.state()))
    t.order(("show", t.state().titled("Tva")["id"]))
    t.ok("and the long address is still whole", t.came(link + "z"), len(t.state().now["url"]))


def check_many(t):
    """A thousand tabs with long ways back are more than ten million characters."""
    lines = ["VYRE 2", "aktiv\t0", f"flik\t{t.full('/ett')}\tEtt\t0\t0\t0"]
    for n in range(1, 1000):
        way = [f"https://s{n}.example/{k}?" + "x" * 340 for k in range(30)]
        lines.append("\t".join(["flik", way[29], f"Sida {n}", "0", "0", "29", *way]))
    t.clean()
    t.mine("mkdir -p files/VYRE && cat > files/VYRE/flikar.txt", data="\n".join([*lines, "slut\t1000", ""]).encode())
    t.start()
    s = t.came("/ett")
    t.ok("a thousand tabs are all there after a start", s and len(s.tabs) == 1000, len(t.state().tabs))
    t.tap("Address, ")
    t.write(t.full("/tva")[7:])
    came = t.came("/tva")
    last = until(lambda: (lambda x: x if "/tva" in x else "")(t.mine("head -n 5 files/VYRE/flikar.txt")) and t.mine("tail -n 1 files/VYRE/flikar.txt").strip(), 8)
    kept = t.mine("grep -c ^flik files/VYRE/flikar.txt", ok=True).strip()
    t.ok("and in the file when it is written again", came and last == "slut\t1000" and kept == "1000", f"{last} {kept} {t.mine('head -n 5 files/VYRE/flikar.txt')[:300]}")


def check_windows(t):
    page = t.fresh("/ett")
    t.tap_in(page, "#ny")
    s = t.came("/lank")
    t.ok("a link to a new window becomes a tab", s and len(s.tabs) == 2, "" if s else str(t.state()))
    t.key("BACK")
    t.ok("Back closes it and shows the page it came from", t.when(lambda s: len(s.tabs) == 1 and s.now["title"] == "Ett", 8), str(t.state()))
    page = t.go("/ett")
    page.js("void open('/tva')")
    time.sleep(1.5)
    t.ok("a window that nobody asked for is stopped", len(t.state().tabs) == 1 and t.seen("Shield stopped a window", 4), t.names())


def check_rotation(t):
    page = t.fresh("/lang")
    page.js("scrollTo(0,3000)")
    number, wide = page.number, page.js("innerWidth")
    with t.turned(1):
        t.ok("the page turns with the phone", until(lambda: page.js("innerWidth") > wide * 1.4, 12), f"{wide} -> {page.js('innerWidth')}")
        t.ok("without loading again", t.site.page("/lang").number == number and t.alive())
        across, high = t.phone.size()
        r = t.seen("Menu", 6)
        t.ok("the toolbar is still at the bottom", r and r[3] > high * 0.7 and r[4] <= across, str(r))
        t.shot("landscape")
        t.overview()
        t.shot("landscape-overview")
        t.tap("Back to the page")
    t.ok("and back again", until(lambda: page.js("innerWidth") == wide, 12) and t.alive(), str(page.js("innerWidth")))


def check_half(t):
    """Low windows: half an upright screen, and the phone on its side."""
    words = ("Settings", "Downloads", "History", "Favorites")
    tiles = ("Forward", "Find", "Save", "Share", "Reload")

    def menu(where):
        t.seen("Settings", 5)
        wide, high = t.phone.size()
        rows = {r[0]: r for r in t.kind("TextView")}
        tall = {n: round((rows[n][5] - rows[n][3]) / t.density) if n in rows else 0 for n in words}
        t.ok(f"no word in the menu is broken ({where})", all(12 < n < 30 for n in tall.values()), str(tall))
        seen = {r[0]: r for r in t.kind("Tile") if r[0] in tiles}
        t.ok("the row that is used most is seen", len(seen) == 5 and all(r[5] <= high and r[5] - r[3] > 60 * t.density for r in seen.values()), str(seen))
        t.shot(f"menu-{where}")
    t.fresh("/ett")
    try:
        t.phone.shell("wm size 1080x1180")
        time.sleep(2)
        t.tap("Menu")
        menu("half")
        r = t.seen("Close")
        x, y = (r[2] + r[4]) / 2, r[5] - 6 * t.density
        t.swipe(x, y + 200, x, y + 500, 200)
        t.swipe(x, y + 500, x, y + 300, 200)
        t.swipe(x, y, x, y + 700, 200)
        t.ok("a finger on the grip takes the menu away, also when it has been scrolled", t.gone("Settings"))
    finally:
        t.phone.shell("wm size reset")
    time.sleep(2)
    with t.turned(1):
        # The button has to be where it is on a phone on its side before a finger goes there.
        until(lambda: (lambda r, s: s[0] > s[1] and r and r[4] > s[1])(t.seen("Menu"), t.phone.size()), 10)
        time.sleep(0.5)
        t.tap("Menu", 10)
        menu("side")
        wide, high = t.phone.size()
        t.phone.shell(f"input tap {wide // 8} {high // 2}")
        t.ok("a touch beside the menu closes it", t.gone("Settings", 3))
        with t.changed("secure", "show_ime_with_hard_keyboard", 1):
            t.tap("Address, ")
            until(t.writes, 8)
            seen = {n: r for n in ("Copy address", "Share", "Clear the field") if (r := next((r for r in t.places() if r[0] == n), None))}
            t.ok("what can be done with the address is seen", len(seen) == 3 and all(r[5] - r[3] > 45 * t.density for r in seen.values()), str(seen))
            t.shot("address-side")
            t.key("BACK")
        t.gone("Copy address")
        t.tap("Menu", 10)
        t.seen("Settings", 5)
    time.sleep(1.5)
    menu("turned")


def edge(t):
    """The colours down the right edge, where nothing of Android's is drawn. The bottom is the toolbar's."""
    raw = t.phone.adb("exec-out", "screencap")
    w, h = int.from_bytes(raw[:4], "little"), int.from_bytes(raw[4:8], "little")
    pixels = raw[len(raw) - w * h * 4:]
    return {pixels[at:at + 3].hex() for at in (((h * part // 20) * w + w - 3) * 4 for part in range(3, 15))}


def check_buttons(t):
    """Android's three buttons under VYRE, on a screen of 384 x 832 dp."""
    bars = "cmd overlay enable-exclusive --category com.android.internal.systemui.navbar."
    t.phone.shell(f"wm size 1080x2340; wm density 450; {bars}threebutton")
    try:
        time.sleep(3)
        t.fresh("/ett")
        found = until(lambda: re.search(r"type=navigationBars,? frame=\[0,(\d+)\]\[1080,2340\]", t.phone.shell("dumpsys window")), 8)
        low = int(found[1]) if found else 0
        t.ok("Android shows its buttons", 0 < low < 2240, found[0] if found else "")
        for name in ("Address, ", "New tab", "Tabs, ", "Menu"):
            r = t.seen(name, 5)
            t.ok(f"“{name.strip(' ,')}” is above them", r and r[5] <= low, f"{r and r[5]} and {low}")
        t.shot("three-buttons")
        t.overview()
        t.shot("three-buttons-overview")
        t.tap("Menu")
        r = t.seen("Select tabs", 5)
        t.ok("the menu is above them too", r and r[5] <= low, f"{r and r[5]} and {low}")
        t.shot("three-buttons-menu")
        t.key("BACK")
        t.key("BACK")
        t.ok("Android's own Back works", t.gone("Back to the page") and t.phone.top() == t.app)
        with t.turned(1):
            t.fresh()
            # VYRE answers a moment before a slow phone has drawn the picture.
            t.ok("beside the start page the landscape goes on behind them", until(lambda: len(edge(t)) > 1, 5), str(edge(t)))
            t.overview()
            time.sleep(1)
            t.shot("three-buttons-turned")
            t.ok("beside a list it does not", len(edge(t)) == 1, str(edge(t)))
    finally:
        t.phone.shell(f"wm size reset; wm density reset; {bars}gestural")
        time.sleep(2)


def check_text(t):
    t.fresh("/text")
    long = t.site.page("/text").js("document.querySelector('#text').getBoundingClientRect().height")
    page = t.go("/ett")

    def width():
        return page.js("document.querySelector('#text').getBoundingClientRect().width")
    before = width()
    with t.changed("system", "font_scale", "2.0"):
        t.ok("a word in the page grows with Android's text", until(lambda: width() > before * 1.7, 12), f"{before:.0f} -> {width():.0f}")
        t.ok("without loading again", page.alive() and t.alive())
        page = t.go("/text")
        now = page.js("document.querySelector('#text').getBoundingClientRect().height")
        t.ok("a paragraph does too", now > long * 2, f"{long:.0f} -> {now:.0f}")
        page = t.go("/ett")
        wide, high = t.phone.size()

        def inside(where):
            odd = [r[0] for r in t.places() if r[2] < 0 or r[4] > wide or r[3] < 0 or r[5] > high]
            t.ok(f"nothing sticks out from {where}", not odd, str(odd or ""))
        for name in ("Address, ", "New tab", "Tabs, ", "Menu"):
            t.ok(f"“{name.strip(' ,')}” is still there", t.seen(name, 4), t.names())
        inside("the toolbar")
        t.shot("large-text")
        t.overview()
        inside("the overview")
        t.shot("large-text-overview")
        t.tap("Menu")
        inside("the menu")
        t.shot("large-text-menu")


def renderers(t):
    """The processes that draw the pages of this app, and nobody else's."""
    out = set()
    for block in t.phone.shell("dumpsys activity services").split("* ServiceRecord{")[1:]:
        if "SandboxedProcessService" in block.split("\n")[0] and f"{t.pid}:{t.app}/" in block:
            out |= set(re.findall(r"app=ProcessRecord\{\w+ (\d+):", block))
    return out


def check_dying(t):
    t.fresh("/ett")
    t.new_tab("/tva")
    # A page that ends in the first three seconds has lost its memory to Android while VYRE was away. It counts as nobody's fault.
    time.sleep(3)
    for turn in (1, 2):
        found, last = renderers(t), len(t.site.pages)
        if not t.ok("the process that draws the pages is found", found):
            return
        t.phone.shell("su 0 kill -9 " + " ".join(found))
        if turn == 1:
            t.ok("the page comes back by itself", until(lambda: t.site.alive(last, path="/tva"), 20))
            t.ok("VYRE and its tabs are still there", t.alive() and len(t.state().tabs) == 2, "" if t.alive() else t.crash())
            t.came("/tva")
        else:
            t.ok("the second time VYRE says so", t.seen("The page stopped", 10), t.names())
            t.shot("stopped")
            t.tap("Open again")
            t.ok("and opens it when it is asked to", until(lambda: t.site.alive(last, path="/tva"), 20) and t.alive())


def check_certificate(t):
    if not t.site.false_port:
        print("     openssl is not installed, so no bad certificate")
        return
    t.fresh("/ett")
    seen = len(t.site.seen)
    t.order(("go", t.state().now["id"], f"https://127.0.0.1:{t.site.false_port}/falsk"))
    s = t.when(lambda s: s.now["state"] == "wrong", 20)
    t.ok("a page with a bad certificate does not open", s and "/falsk" not in t.site.seen[seen:], "" if s else str(t.state()))
    t.ok("VYRE says what is wrong", t.seen("The connection to ", 5), t.names())
    t.shot("certificate")
    ways = [r[0] for r in t.places() if re.search(r"anyway|continue|proceed|ignore|trust", r[0], re.I)]
    t.ok("there is no way past it", not ways, str(ways or ""))
    t.tap("Go back")
    t.ok("Go back shows the page before", t.came("/ett"), str(t.state().now))


def check_download(t):
    page = t.fresh("/ett")
    t.phone.shell("rm -f /sdcard/Download/rapport*.bin")
    t.tap_in(page, "#fil")
    t.ok("VYRE asks before it downloads", t.seen("Download rapport.bin?", 10), t.names())
    t.shot("download")
    time.sleep(0.6)  # a question takes no touches at once
    # Android's own downloader waits for a network, also when it does not need one.
    with t.online():
        t.tap("Download")
        wanted = hashlib.sha256(FILE).hexdigest()
        got = until(lambda: wanted in t.phone.shell("sha256sum /sdcard/Download/rapport.bin", ok=True), 60, 1)
    t.ok("the file is in the Download folder, whole", got, t.phone.shell("ls -l /sdcard/Download", ok=True)[:300])
    t.phone.shell("rm -f /sdcard/Download/rapport*.bin")


def check_keyboard(t):
    """A field in the page is not hidden by the keyboard."""
    with t.changed("secure", "show_ime_with_hard_keyboard", 1):
        page = t.fresh("/form")
        t.tap_in(page, "#q")
        t.ok("a touch in a field of the page opens the keyboard", until(lambda: "mInputShown=true" in t.phone.shell("dumpsys input_method"), 10))
        t.type("hej")
        t.ok("and what is typed gets there", until(lambda: page.js("document.querySelector('#q').value") == "hej", 6), page.js("document.querySelector('#q').value"))
        t.shot("keyboard")
        t.key("BACK")
        t.ok("Back closes only the keyboard", until(lambda: "mInputShown=true" not in t.phone.shell("dumpsys input_method"), 6) and t.state().now["title"] == "Form")
        # It says so before it is out of the way.
        time.sleep(0.6)
        t.key("BACK")
        t.when(lambda s: s.now["state"] == "start", 6)
        t.tap("Search with ")
        until(lambda: "mInputShown=true" in t.phone.shell("dumpsys input_method"), 8)
        time.sleep(1)
        t.shot("field-on-keyboard")
        t.key("BACK")
        t.seen("Tabs, 1 open", 5)


    with t.changed("secure", "show_ime_with_hard_keyboard", 1), t.changed("global", "animator_duration_scale", 1):
        page = t.go("/falt")
        wide, high = t.phone.size()
        t.pull(page, wide / 2, high * 0.7, wide / 2, high * 0.3, 400)
        t.ok("the toolbar folds", t.seen("Show the toolbar", 4))
        time.sleep(1)
        low = page.js("[...document.querySelectorAll('input')].filter(e=>e.getBoundingClientRect().bottom<innerHeight-8).pop().id")
        t.tap_in(page, "#" + low)
        until(t.writes, 8)
        time.sleep(1.5)
        end, room = page.js(f"document.querySelector('#{low}').getBoundingClientRect().bottom"), page.js("innerHeight")
        t.ok("the lowest field is moved up over the keyboard", page.js("document.activeElement.id") == low and end <= room, f"{low} ends at {end:.0f} of {room:.0f}")
        t.shot("lowest-field")
        t.key("BACK")
        until(lambda: not t.writes(), 6)
        time.sleep(0.6)
        # A sheet over a field gets the keyboard's place, and gives it back.
        t.tap("New tab")
        until(t.writes, 8)
        t.hold("YouTube, favorite")
        t.ok("holding a favorite opens its menu without the keyboard", t.seen("Edit", 4) and until(lambda: not t.writes(), 4))
        t.key("BACK")
        t.ok("one Back closes only the menu", t.gone("Edit") and any("EditText" in r[1] for r in t.places()), t.names())
        t.ok("and the keyboard is there again", until(t.writes, 6))


def check_folding(t):
    """The toolbar that folds while a page is scrolled. Android's animations are slow here, so that they can be met halfway."""
    page = t.fresh("/lang")
    wide, high = t.phone.size()

    def thin():
        return t.seen("Show the toolbar")

    def whole():
        """All of it, and no gap between it and the page."""
        pill, web = t.kind("Pill"), t.kind("Web")
        return pill and web and not thin() and abs(pill[0][3] - web[0][5]) < 3
    up = t.seen("Address, ", 5)[3]
    t.pull(page, wide / 2, high * 0.7, wide / 2, high * 0.5)
    if not t.ok("the toolbar folds", until(thin, 5)):
        return
    time.sleep(0.8)
    down = thin()[3]
    with t.changed("global", "animator_duration_scale", 20):
        time.sleep(0.5)
        # While the page still moves it is decided again and again where the toolbar goes.
        page.js("void(window.moves=setInterval(()=>scrollBy(0,1),40))")
        t.tap("Show the toolbar")
        time.sleep(4)
        page.js("clearInterval(window.moves)")
        t.ok("a touch brings all of it, also while the page moves", until(whole, 3), str(t.kind("Web") + t.kind("Pill") + t.kind("Slim")))
        t.shot("whole-toolbar")
        if t.api > 29:
            # Between half and all of the way: it goes on by itself when the finger leaves.
            t.drag(wide / 2, high * 0.5, wide / 2, high * 0.5 - 42 * t.density, sure=False)
            t.phone.shell(f"input motionevent DOWN {wide // 2} {high // 2}")
            time.sleep(0.5)
            first = thin()
            time.sleep(0.5)
            last = thin()
            t.phone.shell(f"input motionevent UP {wide // 2} {high // 2}")
            t.ok("a finger on the page stops it where it is", first and last and up < first[3] == last[3] < down, f"{up} < {first and first[3]} = {last and last[3]} < {down}")
    page = t.go("/rader")
    t.pull(page, wide / 2, high * 0.7, wide / 2, high * 0.5)
    t.seen("Show the toolbar", 5)
    page.js("scrollTo(0,99999)")
    time.sleep(0.8)
    t.tap("Show the toolbar", 5)
    t.ok("the toolbar is whole at the end of the page", until(whole, 4))
    # The toolbar begins to fold after 16 dp, and the first 8 or more of a pull do not move the page.
    t.drag(wide / 2, high * 0.5, wide / 2, high * 0.5 - 36 * t.density)
    time.sleep(1)
    left = page.js("document.documentElement.scrollHeight-scrollY-innerHeight")
    t.ok("a short pull at the end of a page shows the last of it", left < 2, f"{left:.0f} are hidden")


def check_spoken(t):
    """What a screen reader says about a screen, and what it offers."""
    t.fresh("/ett")
    t.new_tab("/tva")
    r = t.seen("Address, ", 5)
    t.ok("the address offers the way to the next tab", "+Previous tab" in r[1], r[1])
    t.overview()

    def pane(name):
        return any(f"={name}" in r[1] for r in t.places())
    t.ok("the overview has a name", until(lambda: pane("Tabs, 2 open"), 4), str([r[1] for r in t.places()]))
    r = t.seen("Search 2 tabs", 4)
    t.ok("its search offers nothing of the page", r and "+" not in r[1], str(r))
    t.tap("Private 0")
    t.ok("the private side has a name of its own", until(lambda: pane("No private tabs"), 4), str([r[1] for r in t.places() if "=" in r[1]]))
    r = next((r for r in t.kind("Key") if r[0] == "New private tab"), None)
    t.ok("and its plus says what it opens", r and "+" not in r[1], t.names())
    t.key("BACK")
    t.gone("Back to the page", 5)
    t.settled()
    t.tap("Menu")
    t.tap("History")
    r = t.seen("Search in history", 5) or t.seen("Search", 1)
    t.ok("the search of History offers nothing of the page either", r and "+" not in r[1], f"{r} {t.names()}")


def check_bold(t):
    """Android's bold text. Its own text views follow by themselves, and what VYRE draws has to do the same."""
    t.fresh("/ett")
    t.tap("Menu")
    t.tap("Settings")
    t.seen("General", 5)

    def ink():
        time.sleep(1.5)
        raw = t.phone.adb("exec-out", "screencap")
        return sum(b < 110 for b in raw[17::4])
    # A run that was stopped in the middle may have left it on.
    t.phone.shell("settings put secure font_weight_adjustment 0")
    before = ink()
    try:
        with t.changed("secure", "font_weight_adjustment", 300):
            bold = ink()
            t.shot("bold-settings")
            t.ok("the settings get bold text", bold > before * 1.15, f"{before} -> {bold} dark dots")
    finally:
        # Android only listens to a new value, not to one that is taken away.
        t.phone.shell("settings put secure font_weight_adjustment 0; settings delete secure font_weight_adjustment")
    after = ink()
    t.ok("and lose it again", abs(after - before) < before * 0.03, f"{before} -> {after}")


def check_looks(t):
    """Pictures of the places a person goes to, in light and dark."""
    t.fresh("/ett")
    try:
        for night in ("no", "yes"):
            t.phone.shell(f"cmd uimode night {night}")
            time.sleep(1.5)
            look = "dark" if night == "yes" else "light"
            t.shot(f"{look}-page")
            for name in ("Settings", "History", "Favorites", "Downloads"):
                t.tap("Menu")
                if name == "Settings":
                    t.seen(name, 5)
                    t.shot(f"{look}-menu")
                t.tap(name)
                t.ok(f"{name} opens from the menu ({look})", t.gone("New private tab", 5) and t.seen("Back", 5), t.names())
                t.shot(f"{look}-{name.lower()}")
                t.key("BACK")
                t.seen("Address, ", 5)
        t.ok("a change of theme does not load the page again", t.site.page("/ett").js("performance.getEntriesByType('navigation').length") == 1 and t.site.count("/ett") >= 1 and t.alive())
    finally:
        t.phone.shell("cmd uimode night no")


# ------------------------------------------------------------- The released APK, from the outside
class Outside:
    """Reads the names on the screen with Android's own tool, as a screen reader does."""

    def __init__(self, t, apk):
        self.t, self.apk, self.phone = t, apk, t.phone
        self.app = android_check.manifest(zip_read(apk, "AndroidManifest.xml"))[0][1]["package"]

    def nodes(self):
        text = self.phone.shell("uiautomator dump /data/local/tmp/vyre.xml > /dev/null 2>&1; cat /data/local/tmp/vyre.xml; rm -f /data/local/tmp/vyre.xml", ok=True)
        for node in re.findall(r"<node [^>]*>", text):
            name = re.search(r'content-desc="([^"]*)"', node)[1] or re.search(r' text="([^"]*)"', node)[1]
            yield name, tuple(map(int, re.search(r'bounds="\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]"', node).groups()))

    def seen(self, name, wait=12.0):
        return until(lambda: next((box for n, box in self.nodes() if n.startswith(name)), None), wait, 0.5)

    def tap(self, name):
        box = self.seen(name)
        if not box:
            raise Missing(f"nothing is called {name}. There is: {', '.join(n for n, _ in self.nodes() if n)}")
        self.phone.shell(f"input tap {(box[0] + box[2]) // 2} {(box[1] + box[3]) // 2}")

    def start(self, more="-a android.intent.action.MAIN -c android.intent.category.LAUNCHER"):
        said = self.phone.shell(f"am start -W {more} -n {self.app}/se.cfdigital.vyre.Main")
        took = re.search(r"TotalTime: (\d+)", said)
        return int(took[1]) if took else 0

    def runs(self):
        return bool(self.phone.shell(f"pidof {self.app}", ok=True).strip()) and self.phone.top() == self.app


def check_released(t, apk, times):
    o = Outside(t, apk)
    try:
        # Android goes on with an app for a while after it has been installed, so the first start is the hard one.
        took = []
        for n in range(times):
            t.phone.adb("uninstall", o.app, ok=True)
            t.phone.adb("logcat", "-b", "all", "-c", ok=True)
            t.phone.adb("install", apk, wait=240)
            took.append(o.start())
            if not until(o.runs, 10):
                t.shot("no-start")
                said = t.phone.shell("logcat -d -v brief", ok=True).split("\n")
                print("\n".join(["=== crash: the released APK did not start", *[s[:300] for s in said if o.app in s][-40:], "=== end"]))
                t.ok("the released APK starts at once after it was installed", False, f"start {n + 1} of {times}")
                break
        else:
            t.ok("the released APK starts at once after it was installed", True, f"{times} times, {min(took)} to {max(took)} ms")
        t.ok("its toolbar is there", o.seen("Menu") and o.seen("New tab"))
        t.shot("released")
        o.tap("Search with ")
        time.sleep(1)
        t.phone.shell(f"input text 127.0.0.1:{t.site.port}/ett")
        t.phone.shell("input keyevent KEYCODE_ENTER")
        t.ok("an address that is typed opens", until(lambda: t.site.alive(path="/ett"), 20) and o.seen("Address, 127.0.0.1"))
        o.start(f"-a android.intent.action.VIEW -d {t.full('/tva')}")
        t.ok("a link from another app opens", until(lambda: t.site.alive(path="/tva"), 20) and o.seen("Tabs, 2 open"))
        t.shot("released-page")
        t.phone.shell("input keyevent KEYCODE_HOME")
        time.sleep(3)
        t.phone.shell(f"am force-stop {o.app}")
        last = len(t.site.pages)
        o.start()
        t.ok("the tabs are there after a restart", o.seen("Tabs, 2 open") and until(lambda: t.site.alive(last), 20))
        # The test mode is asked for, and must not be there.
        t.phone.shell(f"am force-stop {o.app}")
        t.phone.shell("setprop debug.vyre.test 1")
        o.start()
        o.seen("Menu")
        time.sleep(1)
        inside = t.phone.shell(f"su 0 ls /data/data/{o.app}/files", ok=True).split()
        t.ok("it takes no orders and tells nothing", "VYRE" in inside and not {"state.txt", "lage.txt"} & set(inside), " ".join(inside))
        t.ok("its files are closed to adb", "not debuggable" in t.phone.adb("shell", f"run-as {o.app} ls 2>&1", ok=True).decode())
        text = t.phone.shell("logcat -b crash -d", ok=True)
        t.ok("it has not crashed", o.app not in text, text[-600:] if o.app in text else "")
    finally:
        t.phone.adb("uninstall", o.app, ok=True)


# ------------------------------------------------------------- All of it
CHECKS = [check_start, check_address, check_search, check_back, check_tabs, check_thumb, check_reopen, check_folders, check_sleep, check_killed, check_rebuilt,
          check_waiting, check_language, check_shield, check_private, check_outside, check_long, check_many, check_windows, check_rotation, check_half,
          check_buttons, check_text, check_dying, check_certificate, check_download, check_keyboard, check_folding, check_spoken, check_bold, check_looks]
SHORT = (check_start, check_address, check_back, check_tabs, check_killed, check_shield, check_rotation)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("apk", type=Path, help="the folder from tools/android.py, or one APK that can be steered")
    parser.add_argument("--serial", default="emulator-5554")
    parser.add_argument("--short", action="store_true", help="only what every version of Android must be able to do")
    parser.add_argument("--only", default="", help="the names of some checks, with commas between; `released` is one")
    parser.add_argument("--starts", type=int, default=3, help="how many times the released APK is installed and started")
    args = parser.parse_args()
    released = next(iter(args.apk.glob("*-test.apk")), None) if args.apk.is_dir() else None
    steered = next(iter(args.apk.glob("*-steered.apk")), None) if args.apk.is_dir() else args.apk
    if not steered or args.apk.is_dir() and not released:
        raise SystemExit("Expected one APK that ends with -steered and one that ends with -test")
    names = [n for n in args.only.split(",") if n]
    checks = [c for c in (SHORT if args.short else CHECKS) if not names or c.__name__[6:] in names]
    if unknown := set(names) - {c.__name__[6:] for c in CHECKS} - {"released"}:
        parser.error(f"no check is called {', '.join(sorted(unknown))}")
    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob("*"):
        old.unlink()
    with tempfile.TemporaryDirectory(prefix="vyre-") as folder:
        t = Test(args.serial, steered, Path(folder))
        print(f"     Android API {t.api}, WebView {t.web}, pages of {t.phone.shell('getconf PAGE_SIZE').strip()} bytes, "
              f"{t.phone.shell('getprop ro.product.cpu.abilist').strip()}")
        undo = [t.phone.setting("global", name, value) for name, value in (("window_animation_scale", 0), ("transition_animation_scale", 0),
                                                                           ("animator_duration_scale", 0), ("hide_error_dialogs", 1))]
        t.phone.shell("setprop debug.vyre.test 1; wm size reset; wm density reset; svc power stayon true; input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard")
        t.network(False)
        try:
            if checks:
                t.install()
            for check in checks:
                t.run(check.__name__[6:], check)
            if released and (not names or "released" in names):
                t.run("released", lambda t: check_released(t, released, args.starts))
        except Gone as error:
            t.ok("the emulator lasts to the end", False, str(error))
        finally:
            with contextlib.suppress(Gone):
                t.network(True)
                for act in undo:
                    act()
                t.phone.shell("setprop debug.vyre.test 0", ok=True)
                for port in filter(None, (t.site.port, t.site.false_port)):
                    t.phone.adb("reverse", "--remove", f"tcp:{port}", ok=True)
                if checks:
                    t.phone.adb("uninstall", t.app, ok=True)
    print(f"{t.good} passed, {t.bad} failed")
    return 1 if t.bad else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
