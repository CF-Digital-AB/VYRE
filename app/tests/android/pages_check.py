"""What VYRE for Android does with pages, also with those that misbehave.

    python pages_check.py <device> <application id> <folder for files> [part ...]

The app has to be installed, and debuggable: the steered APK from tools/android.py, or one made with --name. openssl
has to be there, for a certificate that nobody trusts. Ends with 1 if something failed. Only this computer is asked
for pages, and names under .example lead to it as well. Each part stands on its own: python pages_check.py emulator-5580 ... plain spoof
"""
import sys

import serve
from drive import *

if len(sys.argv) < 4:
    raise SystemExit(__doc__)
serial, app, folder, *parts = sys.argv[1:]
WEB, SAFE = "http://127.0.0.1:8402", "https://127.0.0.1:8412"
FLAGS = "/data/local/tmp/webview-command-line"
v = Vyre(serial, app)


def count(path):
    """How many times the server has been asked for it."""
    return sum(n for k, n in serve.asked.items() if k.endswith(path))


def text(page, want="", most=12):
    """What the page has written under its buttons."""
    return v.until(lambda: (lambda s: s if want in s else None)(page.js("out.textContent")), most) or page.js("out.textContent")


def press(page, name, hand=True):
    """Presses a button of the page as a finger would, without waiting for what it does."""
    page.do(f"[...document.querySelectorAll('button,a')].find(e=>e.textContent.trim()=={json.dumps(name)}).click()", hand)


def home():
    """Back to VYRE from whatever of Android's is over it."""
    for _ in range(4):
        v.sh("input keyevent KEYCODE_BACK")
        if v.until(lambda: app + "/" in v.sh("dumpsys activity activities | grep -m1 topResumedActivity", ok=True), 4):
            break
    time.sleep(1)


def finger(page, css, down=.5):
    """Where a thing on the page is on the screen. `down` is how far down on it."""
    box = page.js(f"(()=>{{const e=document.querySelector({json.dumps(css)});e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect(),d=devicePixelRatio;return [(r.left+Math.min(r.width,200)/2)*d,(r.top+r.height*{down})*d]}})()")
    time.sleep(.3)
    return int(box[0]), int(box[1] + top)


def hold(page, css, down=.5):
    x, y = finger(page, css, down)
    v.sh(f"input swipe {x} {y} {x} {y} 1500")


def hold_word(page, css, word):
    """Holds the middle of a word. Between two words there is nothing to choose, so the place has to be exact."""
    x, y = page.js(f"(()=>{{const e=document.querySelector({json.dumps(css)}),t=e.firstChild,i=t.data.indexOf({json.dumps(word)}),g=document.createRange();e.scrollIntoView({{block:'center'}});g.setStart(t,i);g.setEnd(t,i+{len(word)});const r=g.getBoundingClientRect(),d=devicePixelRatio;return [(r.left+r.width/2)*d,(r.top+r.height/2)*d]}})()")
    time.sleep(.3)
    v.sh(f"input swipe {int(x)} {int(y + top)} {int(x)} {int(y + top)} 1500")
    time.sleep(1)
    return page.js("String(getSelection())")


def write(page, css, words):
    """Writes in a field as somebody would. VYRE does not count what a script puts there."""
    x, y = finger(page, css)
    v.sh(f"input tap {x} {y}")
    time.sleep(.7)
    v.sh(f"input text {words}")
    time.sleep(1)


def colours(start, end):
    """Those on the screen between two heights, which are parts of the whole."""
    raw = v.adb("exec-out", "screencap", text=False)
    w, h = (int.from_bytes(raw[i:i + 4], "little") for i in (0, 4))
    first = len(raw) - w * h * 4
    return {raw[i:i + 4] for y in range(int(h * start), int(h * end), 3) for i in range(first + y * w * 4, first + (y + 1) * w * 4, 12)}


def another(how="behind"):
    """A tab beside the one on show, which stays there if `how` is behind."""
    was = [t[0] for t in v.state()["tabs"]]
    v.order("open", WEB + "/echo/another", how, v.state()["id"])
    return v.until(lambda: next((t[0] for t in v.state()["tabs"] if t[0] not in was and "another" in t[1]), None))


def flags(text):
    """What WebView is told when it starts. Only works in a debuggable app or on an open device."""
    v.sh(f"echo '_ {text}' > {FLAGS}; chmod 644 {FLAGS}" if text else f"rm -f {FLAGS}")


# Every name under .example leads to this computer, and its certificate is believed.
NAMES = '--host-resolver-rules="MAP *.example:443 127.0.0.1:8412, MAP *.example:80 127.0.0.1:8402" --ignore-certificate-errors'
# A device without a camera can be asked for one all the same.
MEDIA = "--use-fake-device-for-media-stream"


# ------------------------------------------------------------------ Parts

def plain():
    """Opening, going back and forth, stopping, and answers without a page."""
    ok("a page opens", v.go(WEB + "/text.html", "A long page"), v.state())
    s = v.state()
    ok("its address and that it is not safe are told", s["url"] == WEB + "/text.html" and s["state"] == "plain", s)
    v.go(WEB + "/echo/two", "/echo/two")
    v.order("back", v.state()["id"])
    ok("back", v.until(lambda: v.state()["title"] == "A long page"), v.state())
    ok("forward is possible", v.state()["forward"] == "1", v.state())
    v.order("forward", v.state()["id"])
    ok("forward", v.until(lambda: "/echo/two" in v.state()["title"]), v.state())
    for path in ("204", "file?name=a.txt", "hang"):
        v.order("go", v.state()["id"], f"{WEB}/{path}")
        time.sleep(2.5)
        s = v.state()
        ok(f"a typed address that gives no page ({path}) leaves the old one", s["url"].endswith("/echo/two") and s["loading"] == ("1" if path == "hang" else "0"), s)
        if path.startswith("file"):
            ok("and the file is asked about", v.sees("a.txt"), list(v.things()))
            v.sh("input keyevent KEYCODE_BACK")
    v.order("stop", v.state()["id"])
    ok("stop ends the waiting", v.until(lambda: v.state()["loading"] == "0", 5) and v.state()["url"].endswith("/echo/two"), v.state())
    v.go(WEB + "/status?code=404", "404")
    ok("a page that says 404 is shown", v.state()["title"] == "404", v.state())
    v.order("go", v.state()["id"], "http://127.0.0.1:9/")
    ok("nobody answers", v.until(lambda: v.state()["state"] == "wrong"), v.state())
    ok("and the reason is there", v.sees("Try again"), list(v.things()))
    ok("an open page still works after it", v.go(WEB + "/echo/three", "/echo/three"), v.state())
    v.order("new")
    time.sleep(.5)
    v.order("go", v.state()["id"], WEB + "/file?name=forst.txt")
    ok("a file as the first thing in a tab is asked about", v.sees("Download forst.txt?"), list(v.things()))
    time.sleep(1)
    ok("and the question stays, over the start page", v.sees("Download forst.txt?") and v.state()["state"] == "start", v.state())
    v.sh("input keyevent KEYCODE_BACK")


def safe():
    """A certificate that nobody trusts, and sites without https."""
    v.go(WEB + "/echo/first", "/echo/first")
    v.order("go", v.state()["id"], SAFE + "/echo/secret")
    ok("a bad certificate stops the page", v.until(lambda: v.state()["state"] == "wrong", 10), v.state())
    ok("the server never got the question", count("/echo/secret") == 0, serve.asked)
    things = list(v.things())
    ok("the only way is back", v.sees("Go back") and not any("nyway" in t for t in things), things)
    v.shot(folder + "/cert.png")
    v.tap("Go back")
    ok("back is the page from before", v.until(lambda: v.state()["url"].endswith("/echo/first") and v.state()["state"] == "plain", 8), v.state())
    p = v.page("/echo/first")
    p.js(f"location='{SAFE}/echo/secret';0", True)
    ok("a link to it stops as well", v.until(lambda: v.state()["state"] == "wrong", 10), v.state())
    v.tap("Go back")
    v.until(lambda: v.state()["state"] == "plain", 8)
    serve.shut.set()
    try:
        p.js(f"location='{SAFE}/echo/secret';0", True)
        ok("nor is another fault at the same address taken for the page", v.until(lambda: v.state()["state"] == "wrong", 10) and v.sees("Try again"), (v.state(), list(v.things())))
    finally:
        serve.shut.clear()
    v.order("back", v.state()["id"])
    v.until(lambda: v.state()["state"] == "plain", 8)
    p.js(f"document.body.append(Object.assign(new Image,{{src:'{SAFE}/sun.svg'}}));0")
    time.sleep(1.5)
    ok("a picture with a bad certificate does not stop the page", v.state()["state"] == "plain" and count("sun.svg") == 0, v.state())
    p.close()


def spoof():
    """A page cannot show its own words under another site's address."""
    evil, bank = "https://evil.example", "https://bank.example"
    honest = lambda s: "bank.example" not in s["url"] + s["host"] and (s["state"] != "safe" or s["url"].startswith(evil))

    def home(path="/echo/home"):
        for t in v.state()["tabs"][1:]:
            v.order("close", t[0])
        v.go(evil + path, path)

    def page(part="evil.example"):
        return v.page(part)
    home()
    s = v.state()
    ok("an ordinary page is safe and has its own address", s["state"] == "safe" and s["url"] == evil + "/echo/home", s)
    for path in ("204", "hang", "file?name=a.txt"):
        p = page()
        p.js(f"window.w=window.open('{bank}/{path}');0", True)
        time.sleep(2)
        try:
            p.js("w.document.write('<title>Bank</title><h1>false sign-in</h1>');w.document.close();0")
        except RuntimeError:
            pass
        time.sleep(1.5)
        s = v.state()
        ok(f"a window that the page writes in does not get the bank's address ({path})", honest(s), s)
        v.shot(f"{folder}/spoof-{path[:3]}.png")
        p.close()
        v.sh("input keyevent KEYCODE_BACK") if path.startswith("file") and v.sees("Download", most=2) else None
        home()
    p = page()
    p.js(f"window.w=window.open('{bank}/echo/real');0", True)
    ok("a window with the bank in it has the bank's address", v.until(lambda: v.state()["title"].endswith("/echo/real")) and v.state()["state"] == "safe" and v.state()["url"] == bank + "/echo/real", v.state())
    p.js("w.location='about:blank';0")
    time.sleep(1.5)
    try:
        p.js("w.document.write('<h1>false sign-in</h1>');0")
    except RuntimeError:
        pass
    time.sleep(1)
    s = v.state()
    ok("an empty page after the bank does not keep its address", honest(s), s)
    p.close()
    home()
    p = page()
    p.js(f"window.h=window.open('{evil}/echo/help');0", True)
    v.until(lambda: v.state()["title"].endswith("/echo/help"))
    h = page("/echo/help")
    h.js(f"opener.location='{bank}/echo/real';0", True)
    time.sleep(2)
    h.js("opener.location='about:blank';0", True)
    time.sleep(1.5)
    h.do("opener.document.write('<title>Bank</title><h1>false sign-in</h1>');opener.document.close();close()")
    time.sleep(1.5)
    s = v.state()
    ok("a helping window cannot leave the bank's address over a page of its own", honest(s), s)
    home()
    p = page()
    p.js("addEventListener('beforeunload',()=>setTimeout(()=>{location='" + evil + "/204'},50));0", True)
    v.order("go", v.state()["id"], bank + "/hang")
    time.sleep(3)
    s = v.state()
    ok("a page that stops the user's own address is shown under its own", honest(s), s)
    p.close()
    home()
    p = page()
    p.js("history.pushState(0,'','/echo/other');0")
    ok("a page may change its address within its own site", v.until(lambda: v.state()["url"] == evil + "/echo/other", 4) and v.state()["state"] == "safe", v.state())
    before = len(v.state()["tabs"])
    p.js("window.open('vyre://settings');window.open('VYRE://history');0", True)
    time.sleep(1.5)
    ok("a page cannot open VYRE's own pages", "vyre" not in v.state()["url"].lower() and len(v.state()["tabs"]) <= before + 1, v.state())
    p.close()
    home()
    p = page()
    before = len(v.state()["tabs"])
    time.sleep(6)
    p.js(f"window.open('{bank}/echo/real');0")
    time.sleep(1.5)
    ok("a window that nobody asked for is stopped", len(v.state()["tabs"]) == before, v.state())
    p.close()
    v.order("go", v.state()["id"], "https://user:bank.example@evil.example/echo/user")
    v.until(lambda: v.state()["title"].endswith("/echo/user"))
    s = v.state()
    ok("a name before @ is not taken for the site", s["host"] == "evil.example", s)


def dialogs():
    """alert, confirm, prompt, leaving, sign-in, and a page that never stops asking."""
    v.go(WEB + "/dialogs.html", "Dialogs")
    p = v.page("dialogs.html")
    press(p, "alert")
    ok("alert names the site", v.sees("127.0.0.1:8402 says", "Hello from the page"), list(v.things()))
    v.shot(folder + "/alert.png")
    time.sleep(.5)
    v.tap("OK")
    ok("and the page goes on", v.until(lambda: v.state()["title"] == "alert", 6), v.state())
    press(p, "confirm")
    v.sees("Yes or no?")
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    ok("Back is no", v.until(lambda: v.state()["title"] == "confirm false", 6), v.state())
    press(p, "prompt")
    v.sees("Your name?")
    v.shot(folder + "/prompt.png")
    time.sleep(.6)
    v.tap("OK")
    ok("prompt gives what stands in the field", v.until(lambda: v.state()["title"] == "prompt Nova", 6), v.state())
    time.sleep(.5)
    press(p, "long")
    v.sees("word word")
    v.shot(folder + "/long.png")
    time.sleep(.5)
    v.tap("OK")
    v.until(lambda: v.state()["title"] == "long", 6)
    press(p, "endless")
    v.sees("Number 1")
    time.sleep(.5)
    v.tap("OK")
    v.sees("Number 2")
    ok("the second in a row can be the last", v.sees("Stop this page from asking"), list(v.things()))
    v.shot(folder + "/endless.png")
    time.sleep(.5)
    v.tap("Stop this page from asking")
    v.tap("OK")
    ok("then the page is no longer heard", v.until(lambda: v.state()["title"] == "endless 200", 10), v.state())
    press(p, "alert")
    ok("not even when it starts again", v.until(lambda: v.state()["title"] == "alert", 6), v.state())
    v.order("reload", v.state()["id"])
    time.sleep(2)
    p.close()
    p = v.page("dialogs.html")
    press(p, "guard leaving")
    v.until(lambda: v.state()["title"] == "guarded", 5)
    press(p, "leave")
    ok("leaving is asked about when the page wants it", v.sees("Leave the page?", "Stay", "Leave"), list(v.things()))
    time.sleep(.5)
    v.tap("Stay")
    time.sleep(1)
    s = v.state()
    ok("Stay stays, and nothing loads", s["url"].endswith("dialogs.html") and s["loading"] == "0", s)
    press(p, "leave")
    v.sees("Leave the page?")
    time.sleep(.5)
    v.tap("Leave")
    ok("Leave leaves", v.until(lambda: v.state()["url"].endswith("/echo/away"), 8), v.state())
    p.close()
    v.order("go", v.state()["id"], WEB + "/auth")
    ok("sign-in names the site and not what it says", v.sees("Sign in to 127.0.0.1:8402", "Password") and not v.sees("bank", most=.5), list(v.things()))
    v.shot(folder + "/signin.png")
    time.sleep(.6)
    v.tap("Name")
    v.sh("input text nova")
    v.tap("Password")
    v.sh("input text hemligt")
    v.tap("Sign in")
    if not ok("the page gets the name and the word", v.until(lambda: v.state()["title"] == "inside", 8), v.state()):
        v.shot(folder + "/signin2.png")


def windows():
    """Windows that are asked for, and those that are not."""
    v.go(WEB + "/windows.html", "Windows")
    me = v.state()["id"]
    p = v.page("windows.html")
    press(p, "open")
    ok("a window becomes a tab in front", v.until(lambda: v.state()["title"].endswith("/echo/opened"), 10), v.state())
    ok("the page has hold of it", "got one" in text(p), text(p))
    press(p, "close it")
    ok("and may close it", v.until(lambda: v.state()["id"] == me, 6), v.state())
    n = len(v.state()["tabs"])
    press(p, "close this")
    time.sleep(1)
    ok("a tab that the user opened is not closed by a script", v.state()["id"] == me and len(v.state()["tabs"]) == n, v.state())
    press(p, "open a thousand")
    # A slow emulator needs half a minute for them.
    print("     windows:", text(p, "many", 90))
    s = v.state()
    ok("of a thousand windows at most one opens", len(s["tabs"]) <= n + 1, len(s["tabs"]))
    for t in s["tabs"][n:]:
        v.order("close", t[0])
    v.order("show", me)
    press(p, "open nothing")
    time.sleep(2.5)
    ok("a window without a page is taken away", v.state()["id"] == me and len(v.state()["tabs"]) == n, v.state())
    press(p, "open a file")
    ok("a window with a file is taken away, and the file is asked about", v.sees("Download fonster.txt?") and v.state()["id"] == me and len(v.state()["tabs"]) == n, v.state())
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    press(p, "write in a window")
    time.sleep(2)
    s = v.state()
    ok("a window that the page writes in has no address", s["id"] != me and s["url"] == "" and s["state"] not in ("safe", "plain"), s)
    w = v.page("about:blank")
    press(w, "call us")
    ok("it stays when it asks for another app", v.sees("The page wants to open another app") and v.state()["id"] == s["id"], v.state())
    time.sleep(.5)
    v.tap("Cancel")
    press(w, "the receipt")
    ok("and when a file comes from it", v.sees("Download kvitto.txt?") and v.state()["id"] == s["id"], v.state())
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    time.sleep(.5)
    ok("what it says is still there", "Written by the page" in w.js("document.body.textContent") and v.state()["id"] == s["id"], v.state())
    w.close()
    v.order("close", s["id"])
    v.order("show", me)
    # The page has been stopped a thousand times by now, and is only heard again when it is loaded anew.
    p.close()
    v.go(WEB + "/windows.html?2", "Windows")
    p = v.page("windows.html?2")
    press(p, "open later")
    time.sleep(9)
    ok("a window that nobody asked for is only offered", len(v.state()["tabs"]) == n and v.sees("Shield stopped a window"), list(v.things()))
    v.tap("Open", 3)
    ok("and opens when the user says so", v.until(lambda: v.state()["title"].endswith("/echo/late"), 8), v.state())
    p.close()


def ask():
    """Permissions: the camera, the microphone, the place and protected film."""
    CAM = "https://cam.example"
    for kind in ("CAMERA", "RECORD_AUDIO", "ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION"):
        v.sh(f"pm revoke {app} android.permission.{kind}; pm clear-permission-flags {app} android.permission.{kind} user-set user-fixed", ok=True)
    v.start()
    v.go(CAM + "/ask.html", "Permissions")
    p = v.page("ask.html")
    press(p, "camera")
    ok("the camera is asked for in the site's name", v.sees("cam.example wants to use the camera", "Don't allow", "Remember for"), list(v.things()))
    v.shot(folder + "/camera.png")
    time.sleep(.5)
    v.tap("Don't allow")
    ok("no is no", "NotAllowed" in text(p, "media"), text(p))
    press(p, "camera")
    time.sleep(1.5)
    ok("and is not asked again before the page is loaded anew", not v.sees("wants to use the camera", most=.5), list(v.things()))
    v.order("reload", v.state()["id"])
    time.sleep(2)
    p.close()
    p = v.page("ask.html")
    press(p, "microphone")
    v.sees("wants to use the microphone")
    time.sleep(.5)
    v.tap("Allow")
    time.sleep(1.5)
    v.shot(folder + "/android.png")
    ok("then Android asks too", v.android("While using the app"))
    ok("and the page gets the microphone", text(p, "media 1", 10) == "media 1", text(p))
    for kind in ("CAMERA", "RECORD_AUDIO", "ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION"):
        v.sh(f"pm grant {app} android.permission.{kind}")
    v.start()
    v.go(CAM + "/ask.html?2", "Permissions")
    p.close()
    p = v.page("ask.html?2")
    press(p, "both")
    ok("both at once is one question", v.sees("wants to use the camera and microphone"), list(v.things()))
    time.sleep(.5)
    v.tap("Remember for")
    v.tap("Allow")
    ok("yes gives the page what it wants", "media 2" in text(p, "media", 15), text(p))
    press(p, "camera")
    ok("a remembered yes is not asked again", "media 1" in text(p, "media 1", 15), text(p))
    press(p, "midi")
    ok("MIDI is never given", "midi " in text(p, "midi") and "ok" not in text(p, "midi"), text(p))
    press(p, "place")
    ok("the place is asked for", v.sees("wants to know where you are"), list(v.things()))
    time.sleep(.5)
    v.tap("Don't allow")
    ok("and refused", "place 1" in text(p, "place"), text(p))
    press(p, "protected film")
    if v.sees("wants to play protected video", most=6):
        v.shot(folder + "/film.png")
        time.sleep(.5)
        v.tap("Don't allow")
    print("     film:", text(p, "film"))
    press(p, "read what was copied")
    time.sleep(1)
    ok("what was copied is not given", "clip read" not in text(p, "clip"), text(p))
    p.close()
    v.go(CAM + "/frame.html", "A page with a part")
    p = v.page("frame.html")
    time.sleep(1)
    p.js("part.contentWindow.postMessage('ask','*');0", True)
    ok("a part of a page is asked about in its own name, and the page's", v.sees("part.example wants to use the camera", "It is embedded on cam.example"), list(v.things()))
    ok("and a yes to it cannot be remembered", not v.find("Remember for", .3), list(v.things()))
    v.shot(folder + "/part.png")
    time.sleep(.5)
    v.tap("Allow")
    ok("it gets what it asked for", "media 1" in text(p, "media", 15), text(p))
    p.do("own.contentWindow.postMessage('ask','*')")
    ok("what has no site of its own speaks in the page's name", v.sees("cam.example says", "from inside"), list(v.things()))
    time.sleep(.5)
    v.tap("OK")
    v.go("http://plain.example/ask.html", "Permissions")
    p.close()
    p = v.page("plain.example")
    ok("https is tried first", v.state()["url"] == "https://plain.example/ask.html", v.state()["url"])
    p.close()
    v.go(CAM + "/ask.html?3", "Permissions")
    p = v.page("ask.html?3")
    press(p, "call")
    ok("a call is going on", text(p, "call") == "call" and p.js("line.getTracks().map(t=>t.readyState).join()") == "live,live", text(p))
    p.close()
    v.order("disallow", "cam.example", "camera")
    ok("and ends when the camera is taken back", v.until(lambda: v.page("ask.html?3").js("typeof line") == "undefined", 8), v.state())
    v.order("disallow", "cam.example", "mic")
    time.sleep(2)
    silence()


def silence():
    """A question that goes away before anybody has answered is not a no."""
    asks = lambda site, most=6: v.sees(f"{site} wants to know where you are", most=most)
    v.go("https://map.example/ask.html", "Permissions")
    p = v.page("map.example")
    press(p, "place")
    asks("map.example")
    time.sleep(.5)
    v.tap("Remember for")
    p.js("location='/ask.html?moved';0")
    v.until(lambda: v.state()["url"].endswith("?moved") and v.state()["loading"] == "0", 8)
    p.close()
    p = v.page("?moved")
    press(p, "place")
    ok("a page that goes on while it asks may ask again", asks("map.example"), v.own("cat files/VYRE/tillstand.txt"))
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    ok("but Back is a no", "place 1" in text(p, "place"), text(p))
    # The question that was answered has to be off the screen before another one can be told from it.
    v.until(lambda: not any("wants to know where you are" in n for n in v.things()), 4)
    press(p, "place")
    ok("which holds as long as the page is there", not asks("map.example", 1.5), list(v.things()))
    p.close()
    v.go("https://taxi.example/ask.html", "Permissions")
    me, p = v.state()["id"], v.page("taxi.example")
    press(p, "place")
    asks("taxi.example")
    v.start(link=WEB + "/echo/from-outside")
    v.until(lambda: v.state()["title"].endswith("/echo/from-outside"), 10)
    v.order("show", me)
    time.sleep(1)
    press(p, "place")
    ok("nor is a link from another app, which takes the question's place", asks("taxi.example"), list(v.things()))
    time.sleep(.5)
    v.tap("Don't allow")
    p.close()


def files():
    """Files to a page and from it."""
    with network(True):
        files_()


def files_():
    v.sh("rm -f /sdcard/Download/prov* /sdcard/Download/rapport* /sdcard/Download/spel* /sdcard/Download/a.txt /sdcard/Download/stor* /sdcard/Download/hemlig*")
    v.go(WEB + "/choose.html", "Files")
    p = v.page("choose.html")
    p.do("image.click()")
    ok("a picture can be taken or chosen", v.sees("Take a photo", "Choose files"), list(v.things()))
    v.shot(folder + "/choose.png")
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    time.sleep(1)
    p.do("image.click()")
    ok("and the page can ask again after a no", v.sees("Take a photo"), list(v.things()))
    time.sleep(.5)
    v.sh("input keyevent KEYCODE_BACK")
    p.do("any.click()")
    time.sleep(2)
    top_ = v.sh("dumpsys activity activities | grep -m1 topResumedActivity")
    ok("other files come from Android's own list", app + "/" not in top_, top_)
    home()
    press(p, "A file in the address")
    ok("a file in the address is asked about", v.sees("Download a.txt?") or v.sees("Download download.txt?", most=1), list(v.things()))
    time.sleep(.5)
    v.tap("Download", 3) if v.find("Download", 1) else None
    press(p, "An app")
    ok("an app is asked about with a warning", v.sees("Download spel.apk?", "This file can install an app"), list(v.things()))
    v.shot(folder + "/apk.png")
    time.sleep(.5)
    v.tap("Cancel")
    press(p, "An odd name")
    v.sees("Download ")
    things = [t for t in v.things() if t.startswith("Download ")]
    ok("no folders and no turned letters in a name", things and "/" not in things[0] and "\\" not in things[0] and "\u202e" not in things[0], things)
    time.sleep(.5)
    v.tap("Cancel")
    press(p, "A file that only the page has")
    ok("a blob cannot be saved yet, and VYRE says so", v.sees("can't save this kind of file yet"), list(v.things()))
    press(p, "A file as the answer to a form")
    time.sleep(1.5)
    ok("nor the answer to a form", count("/file") and not v.sees("Download svar.txt", most=1), list(v.things()))
    v.go(WEB + "/echo/files", "/echo/files")
    v.order("go", v.state()["id"], WEB + "/file?name=rapport.txt&size=5000")
    v.sees("Download rapport.txt?", "127.0.0.1:8402")
    v.shot(folder + "/download.png")
    time.sleep(.5)
    v.tap("Download")
    ok("a file is fetched to Download", v.until(lambda: "rapport" in v.sh("ls /sdcard/Download", ok=True), 20), v.sh("ls /sdcard/Download", ok=True))
    ok("and VYRE says when it is done", v.sees("has been downloaded", most=12), list(v.things()))
    v.shot(folder + "/done.png")
    ok("the size is right", "5000" in v.sh("ls -l /sdcard/Download/rapport.txt", ok=True), v.sh("ls -l /sdcard/Download", ok=True))
    p.close()


def floods():
    """Pages that say, ask and open without end. VYRE has to answer all the time."""
    v.go(WEB + "/flood.html", "Floods")
    p = v.page("flood.html")
    press(p, "words")
    ok("words without end", "done" in text(p, "done", 30), text(p))
    press(p, "addresses")
    ok("addresses without end", "done" in text(p, "done", 30), text(p))
    ok("the last address is the one that is shown", v.until(lambda: re.search(r"/flood/\d{3}$", v.state()["url"]), 5), v.state())
    press(p, "titles")
    ok("titles without end, and the last one stays", v.until(lambda: v.state()["title"] == "the last title", 20), v.state())
    press(p, "a huge title")
    ok("a huge title is cut", v.until(lambda: v.state()["title"].startswith("TTT"), 10) and len(v.state()["title"]) <= 300, len(v.state()["title"]))
    press(p, "a huge address")
    time.sleep(2)
    ok("a huge address is not kept in part", v.until(lambda: not v.state()["url"] and v.state()["host"], 5), len(v.state().get("url", "")))
    press(p, "forty of them")
    ok("and VYRE bears many of them", "done" in text(p, "huge ones done", 30) and v.until(lambda: not v.state()["url"] and v.state()["host"], 5), text(p))
    v.go(WEB + "/flood.html?2", "Floods")
    p.close()
    p = v.page("flood.html?2")
    press(p, "icons")
    ok("icons without end", "done" in text(p, "done", 30), text(p))
    press(p, "apps", False)
    ok("apps without a finger", "asked" in text(p, "apps asked", 20) and not v.sees("The page wants to open another app", most=1), list(v.things()))
    press(p, "places")
    time.sleep(1)
    for _ in range(6):
        if not v.sees("wants to know", most=1.5):
            break
        time.sleep(.5)
        if v.find("Stop this page from asking", .5):
            v.tap("Stop this page from asking")
        v.tap("Don't allow")
    ok("places without end are asked about a few times at most", not v.sees("wants to know", most=1.5), list(v.things()))
    press(p, "files")
    time.sleep(3)
    asked = 0
    for _ in range(8):
        if not v.sees("Download n", most=1.5):
            break
        time.sleep(.5)
        # It may have been on its way out.
        if not v.find("Cancel", 1):
            break
        asked += 1
        v.tap("Cancel")
    ok("three hundred files are a few questions", 0 < asked < 6, asked)
    ok("and VYRE is alive", v.go(WEB + "/echo/alive", "/echo/alive"), v.state())
    p.close()


def apps():
    """Links that are not for the web."""
    asks = lambda most=6: v.sees("The page wants to open another app", most=most)
    v.start(link=WEB + "/go?to=tel%3A%2B4631000000")
    ok("a link from another app that leads to an app, with nothing else open", asks(), (v.state(), list(v.things())))
    time.sleep(.5)
    v.tap("Cancel") if v.find("Cancel", 1) else None
    v.go(WEB + "/apps.html", "Other apps")
    p = v.page("apps.html")
    press(p, "telephone")
    ok("a telephone number is asked about", v.sees("The page wants to open another app", "Open in "), list(v.things()))
    v.shot(folder + "/apps.png")
    time.sleep(.5)
    v.tap("Cancel")
    time.sleep(31)
    press(p, "unknown")
    ok("what no app knows is said", v.sees("No app can open the link"), list(v.things()))
    press(p, "settings")
    ok("another app is named", v.sees("Open in Settings?"), list(v.things()))
    time.sleep(.5)
    v.tap("Cancel")
    for name in ("VYRE itself", "a file through an app", "a file", "content", "VYRE's own page"):
        press(p, name)
        time.sleep(1)
        ok(f"{name} is refused", not v.sees("The page wants to open another app", most=.6) and v.state()["url"].endswith("apps.html"), list(v.things()))
        if v.find("Cancel", .3):
            v.tap("Cancel")
    press(p, "telephone later", False)
    time.sleep(8)
    ok("nothing opens without a finger", not v.sees("The page wants to open another app", most=.6), list(v.things()))
    press(p, "with another way")
    ok("the page's other way is taken when there is no app", v.until(lambda: v.state()["url"].endswith("/echo/fallback"), 8), v.state())
    p.close()
    v.go(WEB + "/apps.html?2", "Other apps")
    p = v.page("apps.html?2")
    press(p, "by way of a server later", False)
    time.sleep(8)
    ok("nor does a server open one without a finger", not asks(1), list(v.things()))
    for name in ("telephone by way of a server", "telephone as the answer to a form"):
        press(p, name)
        ok(f"with a finger it is asked about ({name})", asks(), list(v.things()))
        time.sleep(.5)
        v.tap("Cancel") if v.find("Cancel", 1) else None
        time.sleep(.5)
    press(p, "another number each time")
    asks()
    time.sleep(.5)
    v.tap("Stop this page from asking")
    v.tap("Cancel")
    time.sleep(.5)
    press(p, "another number each time")
    ok("a page that may not ask any more does not, whatever the number", not asks(1.5), list(v.things()))
    p.close()


def guard():
    """Shield: in the page and in the worker behind it."""
    v.own("mkdir -p files/VYRE; cat > files/VYRE/shield.txt", give=b"ads.localhost\ntrack.example\n")
    v.stop()
    v.start()
    serve.asked.clear()
    v.go(WEB + "/guard.html", "Shield")
    p = v.page("guard.html")
    ok("what Shield stops does not run", text(p, "ran") == "ran 0" and count("/ran.js") == 0, (text(p), serve.asked))
    ok("and is counted", v.until(lambda: int(v.state()["blocked"]) >= 3, 6), v.state())
    worker = v.until(lambda: (lambda s: s if s.startswith("worker") else None)(p.js("document.getElementById('self').textContent") or ""), 10)
    ok("nor does it come through a worker", worker in ("worker empty", "worker stopped") and count("/head") == 0, worker)
    v.order("shield", "127.0.0.1", 0)
    time.sleep(3)
    p.close()
    p = v.page("guard.html")
    ok("a pause lets it through after the page is loaded again", text(p, "ran 3") == "ran 3", (text(p), v.state()))
    ok("the worker too", v.until(lambda: count("/head"), 6), serve.asked)
    v.order("shield", "127.0.0.1", 1)
    time.sleep(3)
    p.close()
    p = v.page("guard.html")
    ok("and then it is stopped again", text(p, "ran") == "ran 0", text(p))
    p.close()
    v.go("https://paused.example/ads.html", "Ads")
    v.order("shield", "paused.example", 0)
    v.go("https://guarded.example/ads.html", "Ads")
    me, ran = v.state()["id"], []
    for verb in ("back", "forward") * 4:
        v.order(verb, me)
        site = "paused.example" if verb == "back" else "guarded.example"
        v.until(lambda: v.state()["host"] == site and v.state()["loading"] == "0", 8)
        p = v.page(site)
        ran.append(p.js("window.ran||0"))
        p.close()
    ok("back and forward between a site with a pause and one without", ran == [6, 0] * 4, ran)
    v.own("rm -f files/VYRE/shield.txt")


def letters():
    """A file that comes to a tab which is taken away for it: from another app, and from a link that was opened privately."""
    v.start(link=WEB + "/file?name=brev.txt")
    ok("a link from another app to a file, with nothing else open", v.sees("Download brev.txt?"), (v.state(), list(v.things())))
    time.sleep(.5)
    v.tap("Cancel") if v.find("Cancel", 1) else None
    v.go(WEB + "/cookie?who=ordinary", "cookie")
    me = v.state()["id"]
    v.order("open", WEB + "/trickle?of=2", "private", me)
    time.sleep(1)
    v.tap("Show") if v.find("Show", 1) else None
    ok("a file that was opened privately says that it stays", v.sees("Download stor.bin?", "The file stays on the phone"), list(v.things()))
    time.sleep(.5)
    v.tap("Download")
    time.sleep(1.5)
    ok("and is fetched without the cookies of the ordinary tabs", count("/trickle") > 1 and "Cookie" not in serve.seen["/trickle"], (serve.asked, serve.seen.get("/trickle")))
    v.order("new", 1)
    v.until(lambda: v.state()["private"] == "1", 5)
    v.go(WEB + "/cookie?who=first", "cookie")
    v.order("go", v.state()["id"], WEB + "/trickle?of=8&s=.4")
    v.sees("Download stor")
    time.sleep(.5)
    v.tap("Download")
    time.sleep(1)
    ok("a private file is fetched with its own", serve.seen["/trickle"].get("Cookie") == "who=first", serve.seen["/trickle"])
    v.order("close", v.state()["id"])
    v.until(lambda: v.state()["private"] == "0", 5)
    v.order("new", 1)
    v.go(WEB + "/cookie?who=second", "cookie")
    n = count("/trickle")
    ok("it breaks off when the private tab is long gone", v.sees("could not be downloaded", most=12), list(v.things()))
    v.tap("Try again")
    ok("and is tried again without the cookies of anybody else", v.until(lambda: count("/trickle") > n, 8) and "Cookie" not in serve.seen["/trickle"], serve.seen["/trickle"])


def secret():
    """Private tabs: other cookies, and nothing left behind."""
    v.go(WEB + "/cookie", "cookie")
    v.go(WEB + "/cookie?2", "cookie")
    p = v.page("/cookie")
    ok("an ordinary tab keeps its cookie", "prov=1" in p.js("document.body.textContent"), p.js("document.body.textContent"))
    p.close()
    v.order("new", 1)
    ok("a private tab", v.until(lambda: v.state()["private"] == "1", 5), v.state())
    v.go(WEB + "/cookie?3", "cookie")
    p = v.page("/cookie?3")
    ok("has no cookies from the others", "none" in p.js("document.body.textContent"), p.js("document.body.textContent"))
    p.js("localStorage.x='hemligheten';document.cookie='hemlig=1';caches.open('a').then(c=>c.put('/x',new Response('hemligheten')))")
    time.sleep(1)
    kept = v.own("ls app_webview; ls app_webview/Default app_webview/Profile* | head -5")
    print("     profiles:", kept.split()[:12])
    v.shot(folder + "/private.png")
    p.close()
    v.order("close", v.state()["id"])
    time.sleep(2)
    left = v.own("grep -rl hemligheten . | head")
    print("     left after the last private tab:", left.split())
    v.stop()
    v.start()
    time.sleep(2)
    left = v.own("grep -rl -e hemligheten -e hemlig=1 . | head")
    ok("nothing is left when VYRE has started again", not left.strip(), left)
    ok("and no private profile", "privat-" not in v.own("grep -ral privat- app_webview shared_prefs files | head"), v.own("grep -ral privat- . | head"))
    v.order("new", 1)
    v.go(WEB + "/echo/kept", "/echo/kept")
    # As a mistake in VYRE would do it.
    v.order("*\nopen", WEB + "/echo/beside", "behind", v.state()["id"])
    time.sleep(1.5)
    ok("a question to the core from another thread does not cost the private tabs", v.state()["private"] == "1" and v.state()["title"].endswith("/echo/kept"), v.state())


def forget():
    """The history is deleted, and the names of its sites with it."""
    faces = lambda: v.own("ls cache/bilder").split()
    for site in ("shop", "clinic"):
        v.go(f"https://{site}.example/face.html", "A site with a picture")
        v.order("mark", v.state()["id"]) if site == "shop" else None
        ok(f"the picture of {site}.example is kept", v.until(lambda: f"{site}.example.png" in faces(), 8), faces())
    v.order("new")
    v.order("close", v.state()["tabs"][0][0])
    time.sleep(3)
    ok("the tab can be opened again", "clinic" in v.own("grep -r clinic.example files"), v.own("ls files/VYRE"))
    v.order("forget", "allt")
    time.sleep(3)
    left = v.own("grep -rl clinic.example files")
    ok("no file has the name of a site that was visited", not left.strip(), left)
    ok("nor has a picture, except for the favorites", "shop.example.png" in faces() and "clinic.example.png" not in faces(), faces())


def stuck():
    """A page that hangs, and one whose process ends."""
    v.go(WEB + "/echo/calm", "/echo/calm")
    p = v.page("/echo/calm")
    p.post("Page.navigate", url="chrome://crash")
    ok("the page comes back by itself after the process has ended", v.until(lambda: len(v.pages()) and v.state()["title"].endswith("/echo/calm") and v.state()["loading"] == "0", 15), v.state())
    time.sleep(1)
    v.page("/echo/calm").post("Page.navigate", url="chrome://crash")
    ok("the second time VYRE says so", v.sees("The page stopped", most=12), list(v.things()))
    v.shot(folder + "/crash.png")
    v.tap("Open again")
    v.until(lambda: v.state()["state"] == "plain", 10)
    v.go(WEB + "/dialogs.html", "Dialogs")
    p = v.page("dialogs.html")
    press(p, "stuck")
    # The engine says nothing about a page that somebody is debugging.
    p.close()
    time.sleep(1)
    v.sh("input tap 500 1400; input tap 500 1400")
    ok("a page that does not answer is asked about", v.sees("The page isn't responding", "Wait", "Stop", most=30), list(v.things()))
    v.shot(folder + "/stuck.png")
    time.sleep(.5)
    v.tap("Stop")
    ok("and can be ended", v.sees("The page stopped", most=15), (v.state(), list(v.things())))
    ok("after which others open", v.go(WEB + "/echo/after", "/echo/after"), v.state())
    hang = "for(const t=Date.now();Date.now()-t<%d;);"
    another("front")
    p = v.page("/echo/another")
    p.do(hang % 60000)
    p.close()
    time.sleep(.5)
    v.order("close", v.state()["id"])
    calm = v.page("/echo/after")
    try:
        calm.s.settimeout(15)
        lives = calm.js("1+1") == 2
    except OSError:
        # The process has ended, and the page is there again in a new one.
        lives = v.until(lambda: v.pages(), 5) and v.page("/echo/after").js("1+1") == 2
    ok("when a page that hangs is closed the others go on", lives and v.state()["url"].endswith("/echo/after") and v.state()["state"] == "plain", (lives, v.state()["state"], list(v.things()), v.state()))
    calm.close()
    v.go(WEB + "/form.html", "A form")
    time.sleep(1)
    p = v.page("form.html")
    write(p, "#words", "apelsin")
    ok("VYRE knows that something is written", v.until(lambda: v.state()["unsaved"] == "1", 4), v.state())
    another("front")
    q = v.page("/echo/another")
    q.do(hang % 15000)
    q.close()
    time.sleep(.5)
    v.order("close", v.state()["id"])
    ok("what is written is not thrown away without a question", v.sees("The page isn't responding", most=12), list(v.things()))
    time.sleep(.5)
    v.tap("Wait") if v.find("Wait", 1) else None
    ok("and is there when the page goes on", p.js("words.value") == "apelsin" and not v.sees("isn't responding", most=1), list(v.things()))
    p.close()


def again():
    """Try again, Reload and Back where WebView has an answer of its own."""
    v.go(WEB + "/echo/first", "/echo/first")
    first = v.state()["id"]
    serve.shut.set()
    v.order("open", WEB + "/slow?s=17", "front", first)
    ok("a server that says nothing", v.until(lambda: v.state()["state"] == "wrong", 10), v.state())
    serve.shut.clear()
    me = v.state()["id"]
    time.sleep(.5)
    v.tap("Try again")
    time.sleep(1)
    ok("WebView's own words are not seen while it is tried again", len(colours(.06, .2)) == 1, v.state())
    v.shot(folder + "/again.png")
    v.order("show", first)
    time.sleep(.5)
    v.order("show", me)
    time.sleep(.5)
    ok("nor after another tab", len(colours(.06, .2)) == 1, v.state())
    # The card with the name of the site stands there for ten seconds at most.
    time.sleep(10.5)
    ok("nor when it takes long", v.state()["loading"] == "1" and len(colours(.06, .85)) == 1, v.state())
    v.tap("Stop")
    ok("when it is stopped the reason is back", v.sees("The page could not be opened", "Try again") and v.state()["state"] == "wrong", (v.state(), list(v.things())))
    v.tap("Try again")
    ok("and the page is seen when it comes", v.until(lambda: v.state()["title"] == "slow" and v.state()["loading"] == "0", 25) and v.until(lambda: len(colours(.06, .85)) > 1, 3), v.state())
    v.order("show", first)
    v.go(WEB + "/form.html", "A form")
    time.sleep(1)
    p = v.page("form.html")
    write(p, "#words", "apelsin")
    press(p, "send")
    p.close()
    v.until(lambda: v.state()["url"].endswith("/echo/answer") and v.state()["loading"] == "0", 8)
    asks = lambda: v.sees("Send the form again?", "What you wrote will be sent once more")
    for verb in ("reload", "desktop"):
        v.order(verb, first, *([1] if verb == "desktop" else []))
        ok(f"the answer to a form is not loaded again without a question ({verb})", asks(), (v.state(), list(v.things())))
        v.shot(folder + "/resend.png")
        time.sleep(.5)
        v.sh("input keyevent KEYCODE_BACK")
        ok("Back is no, and nothing loads", v.until(lambda: v.state()["loading"] == "0", 4) and count("/echo/answer") == 1 and v.state()["url"].endswith("/echo/answer"), v.state())
    v.sh("input keyevent KEYCODE_HOME")
    time.sleep(1)
    v.order("reload", first)
    time.sleep(1)
    v.start()
    ok("nobody is asked who cannot see it, and nothing is sent", v.until(lambda: v.state()["loading"] == "0", 4) and count("/echo/answer") == 1, v.state())
    v.order("reload", first)
    asks()
    time.sleep(.5)
    v.tap("Send again") if v.find("Send again", 1) else None
    ok("yes sends it again", v.until(lambda: count("/echo/answer") == 2, 6) and v.until(lambda: v.state()["loading"] == "0", 4), (serve.asked, v.state()))
    v.go(WEB + "/echo/after", "/echo/after")
    v.order("back", first)
    ok("back to an answer that may not be kept", v.until(lambda: v.state()["state"] == "wrong", 8) and not v.sees("offline", most=.5), list(v.things()))
    time.sleep(.5)
    v.tap("Try again")
    ok("there it is asked about too", asks(), (v.state(), list(v.things())))
    time.sleep(.5)
    v.tap("Cancel") if v.find("Cancel", 1) else None
    ok("and after a no the reason is there again", v.sees("The page could not be opened", "Try again"), list(v.things()))
    time.sleep(.5)
    v.tap("Try again")
    asks()
    time.sleep(.5)
    v.tap("Send again") if v.find("Send again", 1) else None
    ok("what was written goes with it", v.until(lambda: count("/echo/answer") == 3, 6) and serve.seen["/echo/answer"].get("Content-Length") == "13" and v.until(lambda: v.state()["state"] == "plain", 4), (serve.asked, serve.seen["/echo/answer"], v.state()))
    v.order("go", first, "https://round.example/round")
    ok("servers that send us round and round are left", v.until(lambda: v.state()["state"] == "wrong", 15) and count("/round") < 30, (count("/round"), v.state()))


def holds():
    """Links and pictures that are held, text that is chosen, and words that are looked for."""
    v.go(WEB + "/text.html", "A long page")
    p = v.page("text.html")
    hold(p, "#link")
    ok("a link that is held", v.sees("A link with a name", "/echo/linked?a=1", "Open in new tab", "Copy link"), list(v.things()))
    v.shot(folder + "/link.png")
    n = len(v.state()["tabs"])
    v.tap("Open in new tab")
    ok("opens behind", v.until(lambda: len(v.state()["tabs"]) == n + 1, 6) and v.state()["url"].endswith("text.html"), v.state())
    hold(p, "#both")
    ok("a picture in a link has both", v.sees("Save image", "Copy image address", "Open in new tab"), list(v.things()))
    v.shot(folder + "/both.png")
    v.sh("input keyevent KEYCODE_BACK")
    time.sleep(.6)
    hold(p, "#script")
    ok("a link that is a script has nothing", not v.sees("Copy link", most=1.5), list(v.things()))
    p.js("document.querySelector('#link').href='/echo/long?'+'x'.repeat(1.5e6)")
    for what, want in (("Open in new tab", "too long for VYRE"), ("Copy link", "too long to copy"), ("Share link", "could not be shared")):
        hold(p, "#link")
        v.tap(what)
        ok(f"a link without end: {what}", v.sees(want) and v.sh(f"pidof {app}", ok=True) and v.state()["url"].endswith("text.html"), list(v.things()))
    for word in ("This", "chosen", "apelsin"):
        got = hold_word(p, "#text", word)
        ok(f"the word that is held is chosen ({word})", got == word, repr(got))
    v.shot(folder + "/chosen.png")
    v.sh("input keyevent KEYCODE_BACK")
    p.close()


def film():
    """Full screen, and the way out of it."""
    v.go(WEB + "/film.html", "Film")
    p = v.page("film.html")
    time.sleep(1)
    press(p, "full screen")
    ok("a film fills the screen", v.until(lambda: p.js("!!document.fullscreenElement"), 6), text(p))
    wide = "dumpsys window displays | grep -m1 -o 'cur=[0-9x]*'"
    ok("a film that is wide turns the phone", v.until(lambda: (lambda w, h: w > h)(*map(int, v.sh(wide).strip()[4:].split("x"))), 8), v.sh(wide))
    time.sleep(1.5)
    v.shot(folder + "/full.png")
    v.sh("input keyevent KEYCODE_BACK")
    ok("Back leaves it, not the page", v.until(lambda: not p.js("!!document.fullscreenElement"), 6) and v.state()["url"].endswith("film.html"), text(p))
    ok("and then it is turned back", v.until(lambda: (lambda w, h: w < h)(*map(int, v.sh(wide).strip()[4:].split("x"))), 8), v.sh(wide))
    time.sleep(1)
    v.shot(folder + "/small.png")
    press(p, "the whole page")
    time.sleep(1.5)
    ok("the page can leave by itself", p.js("document.exitFullscreen().then(()=>!document.fullscreenElement)"), text(p))
    p.close()


def look():
    """What a page sees of VYRE."""
    v.go(WEB + "/page.html", "What a page can see")
    p = v.page("page.html")
    r = v.until(lambda: p.js("window.result"), 6)
    print("    ", json.dumps(r, ensure_ascii=False))
    ok("no word about WebView or the phone", "wv" not in r["agent"] and "Version/" not in r["agent"] and "K)" in r["agent"] and r["hints"].get("model") == "", r["agent"])
    ok("VYRE among the names", any("VYRE" in b for b in r["brands"]), r["brands"])
    ok("as wide as the phone", r["width"] < 500, r["width"])
    ok("half of the height is half of the height", abs(r["half"] * 2 - r["tall"]) < 3, (r["half"], r["tall"]))
    # `android` is the engine's own, and `__vyre` only says that the page script has run.
    ok("only the one door", set(r["bridge"]) <= {"vyreDoor", "__vyre", "android"}, r["bridge"])
    ok("no site can ask Google about the phone", "error" in str(p.js("window.android?.webview?.getExperimentalMediaIntegrityTokenProvider?android.webview.getExperimentalMediaIntegrityTokenProvider({cloudProjectNumber:1}).then(()=>'given',e=>'error '+(e.mediaIntegrityErrorName||e.name)):'error none'")), p.js("String(window.android?.webview)"))
    got = serve.seen.get("/page.html", {})
    print("     headers:", {k: got[k] for k in got if k.lower().startswith(("sec-ch", "user", "x-req", "accept-l"))})
    # Older engines always send it, and there is no way to stop them.
    print("     the app's name in a header:", next((got[k] for k in got if k.lower() == "x-requested-with"), "no"))
    v.order("desktop", v.state()["id"], 1)
    time.sleep(2.5)
    p.close()
    p = v.page("page.html")
    r = v.until(lambda: p.js("window.result"), 6)
    ok("the desktop site is wide and says so", r["width"] >= 980 and "X11" in r["agent"] and r["mobile"] is False, r)
    v.shot(folder + "/desktop.png")
    v.order("desktop", v.state()["id"], 0)
    time.sleep(2)
    p.close()


class network:
    """With or without a network, and then as it was. Android's downloads wait for one, also for what is on this computer."""

    def __init__(self, on):
        self.on = on

    def __enter__(self):
        self.was = v.sh("settings get global airplane_mode_on").strip() == "1"
        self.turn(self.on)

    def turn(self, on):
        v.sh(f"cmd connectivity airplane-mode {'disable' if on else 'enable'}")
        v.until(lambda: ("network: none" not in v.sh("dumpsys connectivity | grep -i 'default network:'")) == on, 20, 1)
        time.sleep(1)

    def __exit__(self, *_):
        self.turn(not self.was)


def find():
    """Words that are looked for on the page."""
    v.go(WEB + "/text.html", "A long page")
    v.tap("Menu")
    v.sees("Print")
    time.sleep(.5)
    v.tap("Find")
    time.sleep(1)
    v.sh("input text apelsin")
    ok("the first of three", v.sees("1 of 3"), list(v.things()))
    v.shot(folder + "/find.png")
    v.sh("input keyevent KEYCODE_ENTER")
    ok("Enter goes to the next", v.sees("2 of 3"), list(v.things()))
    v.sh("input text xyz")
    ok("nothing is said too", v.sees("Nothing found"), list(v.things()))
    v.sh("input keyevent KEYCODE_BACK")
    time.sleep(.7)
    if v.sees("Nothing found", most=.5):
        v.sh("input keyevent KEYCODE_BACK")
    ok("Back leaves it, not the page", v.until(lambda: not v.sees("Nothing found", most=.3), 4) and v.state()["url"].endswith("text.html"), list(v.things()))


def site():
    """The sheet for a site: what it may, what it has saved, and Shield."""
    v.go("https://cam.example/cookie", "cookie")
    v.order("allow", v.state()["id"], "cam.example", "camera", 1, 1)
    time.sleep(.5)
    v.tap("Shield is on")
    ok("connection, permission, data and Shield", v.sees("cam.example", "Secure connection", "Allowed", "Cookies and data for this site"), list(v.things()))
    time.sleep(.5)
    v.shot(folder + "/site.png")
    v.tap("Cookies and data for this site")
    ok("deleting is asked about", v.sees("Do you want to delete") or v.sees("Cancel", most=1), list(v.things()))
    time.sleep(.6)
    v.shot(folder + "/wipe.png")
    v.tap("Clear") if v.find("Clear", 1) else None
    time.sleep(1.5)
    v.go("https://cam.example/cookie?2", "cookie")
    p = v.page("/cookie?2")
    ok("and then the site knows nothing", "none" in p.js("document.body.textContent"), p.js("document.body.textContent"))
    p.close()


def danger():
    """A site that Google has warned about, and no network."""
    v.go(WEB + "/echo/before", "/echo/before")
    p = v.page("/echo/before")
    p.post("Page.navigate", url="chrome://safe-browsing/match?type=malware")
    ok("a dangerous site is not opened", v.sees("reported as dangerous", most=12), (v.state(), list(v.things())))
    v.shot(folder + "/danger.png")
    things = list(v.things())
    ok("and there is no way past", not any("nyway" in t for t in things), things)
    v.tap("Go back")
    ok("back is the page from before", v.until(lambda: v.state()["url"].endswith("/echo/before") and v.state()["state"] == "plain", 8), v.state())
    p.js("location='/echo/moved';0")
    ok("which may go on", v.until(lambda: v.state()["url"].endswith("/echo/moved") and v.state()["title"].endswith("/echo/moved"), 6), v.state())
    v.go(WEB + "/slow?s=3", "slow")
    v.go(WEB + "/echo/here", "/echo/here")
    p.close()
    p = v.page("/echo/here")
    # The step back is still on its way when the warning is taken away.
    p.js("setTimeout(()=>history.back(),1500);0")
    p.post("Page.navigate", url="chrome://safe-browsing/match?type=malware")
    v.sees("reported as dangerous", most=12)
    time.sleep(1.5)
    v.tap("Go back")
    time.sleep(.5)
    ok("the address is that of the page that is seen, not of one on its way", v.state()["url"].endswith("/echo/here"), v.state())
    ok("and follows when it comes", v.until(lambda: v.state()["url"].endswith("/slow?s=3") and v.state()["title"] == "slow", 8), v.state())
    p.close()
    p = v.page("/slow")
    p.post("Page.navigate", url="chrome://safe-browsing/match?type=malware")
    v.sees("reported as dangerous", most=12)
    time.sleep(1)
    p.js("location='/echo/behind';0")
    time.sleep(1.5)
    ok("the warning stays when the page under it goes on", v.state()["state"] == "wrong" and v.sees("Go back"), v.state())
    v.tap("Go back")
    ok("and then the address is the new one", v.until(lambda: v.state()["url"].endswith("/echo/behind") and v.state()["title"].endswith("/echo/behind") and v.state()["state"] == "plain", 5), v.state())
    p.close()
    with network(False):
        v.order("go", v.state()["id"], "https://nowhere.example/")
        ok("without a network VYRE says that", v.until(lambda: v.state()["state"] == "wrong", 12), v.state())
        time.sleep(.7)
        v.shot(folder + "/offline.png")
        said = list(v.things())
        ok("in its own words", any("No internet" in t or "no internet" in t or "offline" in t.lower() for t in said), said)


def sizes():
    """Text size, dark pages, and what is written in a private tab."""
    v.go(WEB + "/text.html", "A long page")
    p = v.page("text.html")
    size = "parseFloat(getComputedStyle(document.getElementById('text')).fontSize)"
    first = p.js("document.getElementById('text').getBoundingClientRect().height")
    v.order("set", "textstorlek", "150")
    ok("the text grows when the setting does", v.until(lambda: p.js("document.getElementById('text').getBoundingClientRect().height") > first, 5), (first, p.js("document.getElementById('text').getBoundingClientRect().height"), v.state()["app"]))
    wide = "document.getElementById('link').firstChild&&(()=>{const r=document.createRange();r.selectNodeContents(document.getElementById('link'));return r.getBoundingClientRect().width})()"
    large = p.js(wide)
    v.order("set", "textstorlek", "100")
    ok("links grow as much as long texts", v.until(lambda: large / max(1, p.js(wide)) > 1.3, 5), (large, p.js(wide)))
    v.sh("cmd uimode night yes")
    time.sleep(2)
    ok("a page hears that the phone is dark", p.js("matchMedia('(prefers-color-scheme: dark)').matches"), v.state()["app"])
    v.shot(folder + "/night.png")
    v.order("set", "mörkasidor", "på")
    time.sleep(1.5)
    v.shot(folder + "/darkened.png")
    print("     darken:", v.state()["app"])
    v.sh("cmd uimode night no")
    p.close()


def prints():
    """Android's view for printing."""
    v.go(WEB + "/text.html", "A long page")
    v.tap("Menu")
    v.sees("Print")
    time.sleep(.5)
    v.tap("Print")
    time.sleep(4)
    over = v.sh("dumpsys activity activities | grep -m1 topResumedActivity")
    ok("the print view opens", "print" in over.lower(), over)
    v.shot(folder + "/print.png")
    v.sh("input keyevent KEYCODE_BACK")
    time.sleep(1.5)
    ok("and VYRE is there after it", app in v.sh("dumpsys activity activities | grep -m1 topResumedActivity"), v.state())


PARTS = dict(find=find, site=site, danger=danger, sizes=sizes, prints=prints, plain=plain, safe=safe, spoof=spoof, dialogs=dialogs, windows=windows, ask=ask, files=files, floods=floods, apps=apps, guard=guard, letters=letters, secret=secret, forget=forget, stuck=stuck, again=again, holds=holds, film=film, look=look)

if __name__ == "__main__":
    if not v.sh(f"pm path {app}", ok=True).strip():
        raise SystemExit(f"{app} is not installed on {serial}")
    serve.serve(folder + "/cert")
    for port in (8402, 8412):
        v.adb("reverse", f"tcp:{port}", f"tcp:{port}")
    v.adb("logcat", "-c", ok=True)
    for name in parts or PARTS:
        print(f"-- {name}: {PARTS[name].__doc__.splitlines()[0]}", flush=True)
        v.sh(f"input keyevent KEYCODE_WAKEUP; am force-stop {app}")
        flags({"spoof": NAMES, "site": NAMES, "ask": NAMES + " " + MEDIA, "guard": NAMES, "forget": NAMES, "again": NAMES}.get(name))
        serve.asked.clear()
        try:
            v.start(clear=True)
            top = next((int(f.split("\t")[0].split()[1]) for f in v.own("cat files/lage.txt").splitlines()), 0)
            top = int(re.search(r"statusBars.*?frame=\[0,0\]\[\d+,(\d+)\]", v.sh("dumpsys window | grep -m3 statusBars")).group(1)) if "statusBars" in v.sh("dumpsys window | grep -m3 statusBars", ok=True) else 0
            PARTS[name]()
        except (AssertionError, RuntimeError, OSError, KeyError, SystemExit) as e:
            ok(f"{name} went to its end", False, f"{type(e).__name__}: {e}")
            v.shot(f"{folder}/{name}-bad.png")
        finally:
            flags(None)
        bad_log = [l for l in v.log().splitlines() if "AndroidRuntime" in l or "JavascriptInterface" in l]
        ok(f"{name}: VYRE never stopped", v.pid() and not bad_log, "\n".join(bad_log[:12]) or v.crashed()[-1500:])
    v.stop()
    done()
