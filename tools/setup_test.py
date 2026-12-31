"""Installs, updates and removes VYRE on a Windows machine that is thrown away afterwards.

    python tools/ci.py windows --bootstrap
    python tools/package.py --developer
    python tools/setup_test.py

It writes in the real places: the registry, the Start menu, the desktop and the profile of the user. It therefore only
runs in GitHub Actions. Everything is done with the rights of an ordinary user, although the runner is an administrator.
Pictures are placed in build/setup-test. Every check is one line that starts with ok or FEL.
"""
import _winapi
import ctypes
from ctypes import wintypes
import http.server
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import winreg
import zlib

import package

LOCAL = Path(os.environ.get("LOCALAPPDATA", "."))
HOME, PLACE = LOCAL / "VYRE", LOCAL / "Programs/VYRE"
PROGRAM = PLACE / "VYRE.exe"
WORK, PICTURES = package.ROOT / "build/setup-work", package.ROOT / "build/setup-test"
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\VYRE"
CLIENT = r"Software\Clients\StartMenuInternet\VYRE"
APP_PATH = r"Software\Microsoft\Windows\CurrentVersion\App Paths\VYRE.exe"
KEYS = (UNINSTALL, CLIENT, APP_PATH, r"Software\Classes\VYREHTML", r"Software\Classes\VYREURL")
MAIN, PRIVATE, SETUP = "VYRE8.Main", "VYRE8.Privat", "VYRE8.Setup"
WENT_WELL, BAD_PACKAGE, STILL_OPEN, NOT_WRITTEN, GAVE_UP, TOO_OLD = 0, 1, 2, 3, 5, 6
TAB, ENTER, ESCAPE, SPACE, UP, DOWN = 9, 13, 27, 32, 38, 40
TRAPS = ("propsys.dll", "profapi.dll", "linkinfo.dll", "cfgmgr32.dll", "cscapi.dll", "edputil.dll", "wldp.dll", "ntmarta.dll",
         "dwmapi.dll", "version.dll", "uxtheme.dll", "textshaping.dll", "windows.storage.dll", "apphelp.dll", "urlmon.dll")

user, gdi, shell = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("shell32")
user.FindWindowExW.restype = wintypes.HWND
user.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user.DefWindowProcW.restype = ctypes.c_ssize_t
user.GetDC.restype = wintypes.HDC
user.CreateWindowExW.restype = wintypes.HWND
user.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, *[ctypes.c_int] * 4,
                                 wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
for name in ("GetWindowRect", "SetForegroundWindow", "IsWindowVisible", "GetWindowTextW", "PrintWindow", "DestroyWindow",
             "GetWindowThreadProcessId", "ReleaseDC", "IsWindow", "GetDpiForWindow"):
    getattr(user, name).argtypes = {"GetWindowRect": [wintypes.HWND, ctypes.POINTER(wintypes.RECT)],
                                    "GetWindowTextW": [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int],
                                    "PrintWindow": [wintypes.HWND, wintypes.HDC, wintypes.UINT],
                                    "GetWindowThreadProcessId": [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)],
                                    "ReleaseDC": [wintypes.HWND, wintypes.HDC]}.get(name, [wintypes.HWND])
gdi.CreateCompatibleDC.restype, gdi.CreateCompatibleDC.argtypes = wintypes.HDC, [wintypes.HDC]
gdi.CreateDIBSection.restype = wintypes.HBITMAP
gdi.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi.BitBlt.argtypes = [wintypes.HDC, *[ctypes.c_int] * 4, wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi.DeleteObject.argtypes, gdi.DeleteDC.argtypes = [wintypes.HGDIOBJ], [wintypes.HDC]
WINDOW_PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WindowClass(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", WINDOW_PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", wintypes.HINSTANCE),
                ("icon", wintypes.HICON), ("cursor", wintypes.HANDLE), ("brush", wintypes.HBRUSH), ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]


class Execute(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("mask", wintypes.ULONG), ("hwnd", wintypes.HWND), ("verb", wintypes.LPCWSTR), ("file", wintypes.LPCWSTR),
                ("args", wintypes.LPCWSTR), ("folder", wintypes.LPCWSTR), ("show", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("list", ctypes.c_void_p),
                ("kind", wintypes.LPCWSTR), ("key", wintypes.HKEY), ("hot", wintypes.DWORD), ("icon", wintypes.HANDLE), ("process", wintypes.HANDLE)]


count = {"ok": 0, "FEL": 0}


def check(name, good, detail=""):
    word = "ok " if good else "FEL"
    count[word.strip()] += 1
    print(f"{word}  {name}", flush=True)
    if not good and detail != "":
        for line in str(detail).splitlines()[:12]:
            print("     " + line[:500], flush=True)
    return good


def until(test, wait=15.0):
    end = time.monotonic() + wait
    while True:
        got = test()
        if got or time.monotonic() > end:
            return got
        time.sleep(0.1)


# ------------------------------------------------------------- Windows and pictures
def windows(kind):
    out, last = [], None
    while last := user.FindWindowExW(None, last, kind, None):
        out.append(last)
    return out


def window(kind, wait=15.0):
    return until(lambda: next(iter(windows(kind)), None), wait)


def title(hwnd):
    text = ctypes.create_unicode_buffer(300)
    user.GetWindowTextW(hwnd, text, 300)
    return text.value


def press(hwnd, *keys):
    for key in keys:
        user.PostMessageW(hwnd, 0x100, key, 1)
        user.PostMessageW(hwnd, 0x101, key, 0xC0000001 - (1 << 32))
        time.sleep(0.25)


def double_click(hwnd, x, y):
    """Two quick clicks at a place in the setup window, given as in app/src/setup.blood."""
    scale = user.GetDpiForWindow(hwnd) / 96
    place = int(y * scale) << 16 | int(x * scale)
    for message, held in ((0x201, 1), (0x202, 0)) * 2:
        user.PostMessageW(hwnd, message, held, place)


def picture(name, hwnd=None):
    """The window as it draws itself, or the whole screen."""
    if hwnd:
        r = wintypes.RECT()
        user.GetWindowRect(hwnd, r)
        x, y, wide, high = r.left, r.top, r.right - r.left, r.bottom - r.top
    else:
        x, y, wide, high = 0, 0, user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    screen = user.GetDC(None)
    dc, bits = gdi.CreateCompatibleDC(screen), ctypes.c_void_p()
    head = (ctypes.c_int32 * 10)(40, wide, -high, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
    bitmap = gdi.CreateDIBSection(dc, head, 0, bits, None, 0)
    old = gdi.SelectObject(dc, bitmap)
    if hwnd:
        user.PrintWindow(hwnd, dc, 2)
    else:
        gdi.BitBlt(dc, 0, 0, wide, high, screen, x, y, 0x40CC0020)
    data = ctypes.string_at(bits, wide * high * 4)
    gdi.SelectObject(dc, old)
    gdi.DeleteObject(bitmap)
    gdi.DeleteDC(dc)
    user.ReleaseDC(None, screen)
    rows = bytearray()
    for row in range(high):
        line = data[row * wide * 4:(row + 1) * wide * 4]
        out = bytearray(wide * 3)
        out[0::3], out[1::3], out[2::3] = line[2::4], line[1::4], line[0::4]
        rows += b"\0" + out

    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    PICTURES.mkdir(parents=True, exist_ok=True)
    (PICTURES / (name + ".png")).write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", wide.to_bytes(4, "big") + high.to_bytes(4, "big") + bytes((8, 2, 0, 0, 0)))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def to_front(hwnd):
    # A key press that nobody uses lets this process choose the front window.
    user.keybd_event(0x87, 0, 0, 0)
    user.keybd_event(0x87, 0, 2, 0)
    user.SetForegroundWindow(hwnd)


# ------------------------------------------------------------- The registry, shortcuts and processes
def value(key, name=""):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def has_key(key):
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, key).Close()
        return True
    except OSError:
        return False


def dark(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
        winreg.SetValueEx(k, "AppsUseLightTheme", 0, winreg.REG_DWORD, 0 if on else 1)


def script(text):
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + text],
                          capture_output=True, timeout=60)
    return done.stdout.decode("utf-8", "replace").strip()


def links():
    """Every shortcut to VYRE in the Start menu and on the desktop, with what it starts."""
    text = script("$s=New-Object -ComObject WScript.Shell; @([Environment]::GetFolderPath('Programs'),[Environment]::GetFolderPath('DesktopDirectory')) | "
                  "ForEach-Object { $p=Join-Path $_ 'VYRE.lnk'; if (Test-Path $p) { $s.CreateShortcut($p).TargetPath } else { '-' } }")
    return text.splitlines()


def processes():
    text = script("Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'VYRE*' } | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }")
    return text.splitlines()


def run(command, wait=90):
    """The exit code. A list of arguments, or a command line exactly as it is in the registry."""
    try:
        return subprocess.run(command, timeout=wait, cwd=WORK).returncode
    except subprocess.TimeoutExpired:
        return "it never ended"


def open_as(kind, what, args=None):
    """Opens an address or a file as the kind that is given, or starts a program by its name."""
    e = Execute()
    e.size, e.mask, e.file, e.args, e.show, e.kind = ctypes.sizeof(e), 0x401 if kind else 0x400, str(what), args, 1, kind
    return shell.ShellExecuteExW(ctypes.byref(e)) != 0


def follow(address):
    """Starts what the registry says that an address is opened with, as Windows does for the default browser."""
    subprocess.Popen(value(r"Software\Classes\VYREURL\shell\open\command").replace("%1", address), cwd=WORK)


def asks(kind, wait=60):
    """The question, when it is on the screen."""
    return until(lambda: next((w for w in windows(kind + ".Panel") if user.IsWindowVisible(w)), None), wait)


def files_in(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()} if folder.is_dir() else {}


def close_all():
    for kind in (MAIN, PRIVATE, SETUP):
        for hwnd in windows(kind):
            user.PostMessageW(hwnd, 0x10, 0, 0)
    return until(lambda: not windows(MAIN) and not windows(PRIVATE) and not processes(), 25)


def close_settings():
    subprocess.run(["taskkill", "/f", "/im", "SystemSettings.exe"], capture_output=True)


class Site(http.server.ThreadingHTTPServer):
    """A web site on this computer that remembers what a browser asked for, and what anything else did."""
    def __init__(self):
        self.seen, self.others = [], []
        site = self

        class Answer(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                (site.seen if "Chrome/" in self.headers.get("User-Agent", "") else site.others).append(self.path)
                body = f"<!doctype html><meta charset=utf-8><title>Sidan {self.path}</title><h1>{self.path}</h1>".encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        super().__init__(("127.0.0.1", 0), Answer)
        self.at = f"http://127.0.0.1:{self.server_port}"
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def got(self, path, wait=40.0):
        return until(lambda: any(p == path or p.startswith(path) for p in self.seen), wait)


# ------------------------------------------------------------- The checks
def nothing_installed(what, folder=True):
    left = [k for k in KEYS if has_key(k)]
    if value(r"Software\RegisteredApplications", "VYRE") is not None:
        left.append("RegisteredApplications")
    left += [s for s in (".htm", ".html") if value(rf"Software\Classes\{s}\OpenWithProgids", "VYREHTML") is not None]
    if folder and PLACE.exists():
        left += ["folder: " + ", ".join(sorted(files_in(PLACE)))]
    if PLACE.with_name("VYRE.ny").exists():
        left.append("VYRE.ny")
    if links() != ["-", "-"]:
        left.append(f"shortcuts: {links()}")
    return check(what, not left, "\n".join(left))


def refused(setup):
    data = setup.read_bytes()
    (WORK / "a.exe").write_bytes(data[:-3] + bytes((data[-3] ^ 1,)) + data[-2:])
    (WORK / "b.exe").write_bytes(data[:-2000])
    check("a damaged setup program is refused", run([WORK / "a.exe", "--tyst"]) == BAD_PACKAGE)
    check("a setup program that is cut off is refused", run([WORK / "b.exe", "--tyst"]) == BAD_PACKAGE)
    nothing_installed("a refused package changes nothing")
    trap = WORK / "trap"
    trap.mkdir()
    shutil.copyfile(setup, trap / "setup.exe")
    for name in ("dwmapi.dll", "gdiplus.dll", "version.dll", "VCRUNTIME140.dll"):
        (trap / name).write_bytes(b"not a library")
    check("libraries next to the setup program are not used", run([trap / "setup.exe", "--packa-upp", trap / "ut"]) == WENT_WELL and (trap / "ut/VYRE.exe").is_file())


def looks(setup):
    """The first window in every language, and in the dark."""
    HOME.mkdir(exist_ok=True)
    for number, (language, night, expected) in enumerate((("sv-SE", False, "Installera VYRE"), ("en-US", True, "Install VYRE"),
                                                          ("zh-CN", False, "安装 VYRE"), ("id-ID", True, "Pasang VYRE"))):
        (HOME / "installningar.txt").write_text(f"version=2\nspråk={language}\n", encoding="utf-8")
        dark(night)
        process = subprocess.Popen([setup])
        hwnd = window(SETUP)
        time.sleep(0.7)
        if check(f"the setup window opens in {language}", hwnd and title(hwnd) == expected, title(hwnd) if hwnd else "no window"):
            if number == 1:
                press(hwnd, TAB, TAB, TAB)
            picture(f"1{number}-install-{language}", hwnd)
            press(hwnd, ESCAPE)
        check("Escape gives up", until(lambda: process.poll() is not None) and process.returncode == GAVE_UP, process.returncode)
    dark(False)
    (HOME / "installningar.txt").write_text("version=2\nspråk=sv-SE\n", encoding="utf-8")
    nothing_installed("giving up changes nothing")


def full(version):
    """The version as VYRE writes it, with the candidate that it is."""
    return f"{version} {package.candidate()}".strip()


def installed(setup, expected, version):
    exe = str(PROGRAM)
    have = files_in(PLACE)
    names = have.pop("filer.txt", b"").decode().split()
    have.pop("min fil.txt", None)
    check("the files are those of the ZIP", have == expected, f"missing {expected.keys() - have.keys()}, more {have.keys() - expected.keys()}")
    check("the list has every file", sorted(names) == sorted(expected), names)
    check("nothing is left from the unpacking", not PLACE.with_name("VYRE.ny").exists())
    want = {(UNINSTALL, "DisplayName"): "VYRE", (UNINSTALL, "DisplayVersion"): full(version), (UNINSTALL, "Publisher"): "CF Digital AB",
            (UNINSTALL, "InstallLocation"): str(PLACE), (UNINSTALL, "DisplayIcon"): exe + ",0", (UNINSTALL, "UninstallString"): f'"{exe}" --avinstallera',
            (UNINSTALL, "QuietUninstallString"): f'"{exe}" --avinstallera --tyst', (UNINSTALL, "NoModify"): 1, (UNINSTALL, "NoRepair"): 1,
            (UNINSTALL, "EstimatedSize"): sum(map(len, expected.values())) // 1024,
            (r"Software\RegisteredApplications", "VYRE"): CLIENT + r"\Capabilities",
            (CLIENT, ""): "VYRE", (CLIENT + r"\shell\open\command", ""): f'"{exe}"', (CLIENT + r"\DefaultIcon", ""): exe + ",0",
            (CLIENT + r"\Capabilities", "ApplicationName"): "VYRE", (CLIENT + r"\Capabilities\StartMenu", "StartMenuInternet"): "VYRE",
            (r"Software\Classes\VYREURL", "URL Protocol"): "",
            (APP_PATH, ""): exe, (APP_PATH, "UseUrl"): 1, (APP_PATH, "SupportedProtocols"): "http:https"}
    for s in ("http", "https"):
        want[CLIENT + r"\Capabilities\UrlAssociations", s] = "VYREURL"
    for s in (".htm", ".html"):
        want[CLIENT + r"\Capabilities\FileAssociations", s] = "VYREHTML"
        want[rf"Software\Classes\{s}\OpenWithProgids", "VYREHTML"] = ""
    for s in ("VYREURL", "VYREHTML"):
        want[rf"Software\Classes\{s}\shell\open\command", ""] = f'"{exe}" --adress "%1"'
        want[rf"Software\Classes\{s}\DefaultIcon", ""] = exe + ",0"
    wrong = {k: value(*k) for k, v in want.items() if value(*k) != v}
    check(f"all {len(want)} registry values are right", not wrong and value(CLIENT + r"\Capabilities", "ApplicationDescription"), wrong)


def opens(site):
    follow(site.at + "/first?q=1&b=2")
    follow(site.at + "/My files/twin?a=1 2")
    check("two addresses at once open in one VYRE", until(lambda: site.got("/My%20files/twin?a=1%202"), 40) and window(MAIN) and until(lambda: len(windows(MAIN)) == 1 and len(processes()) == 1, 20), (site.seen, site.others, processes()))
    follow(site.at + "/first?q=1&b=2")
    check("the registered command opens an address", site.got("/first?q=1&b=2"), (site.seen, site.others))
    hwnd = window(MAIN)
    check("the address itself is open, not a copy", until(lambda: "Sidan /first" in title(hwnd), 10) and not site.others, (title(hwnd), site.others))
    folder = WORK / "min mapp å ä ö"
    folder.mkdir()
    page = folder / "sida 1 #2 100% åäö.html"
    page.write_text(f"<!doctype html><meta charset=utf-8><title>Filen åäö</title><img src='{site.at}/from-file'>", encoding="utf-8")
    check("Windows opens a page with spaces and åäö in its path", open_as("VYREHTML", page) and site.got("/from-file"), site.seen)
    check("the page is in the window that was already open", until(lambda: "Filen åäö" in title(hwnd), 10) and windows(MAIN) == [hwnd], (title(hwnd), windows(MAIN)))
    subprocess.Popen([PROGRAM, page.name], cwd=folder)
    before = len(site.seen)
    check("a file in the folder where the command is given is found", until(lambda: len(site.seen) > before), site.seen)
    follow(site.at + '/evil" --avinstallera --tyst --ta-bort-profil "')
    time.sleep(5)
    check("an address cannot give VYRE an order", PROGRAM.is_file() and has_key(UNINSTALL) and windows(MAIN) == [hwnd])
    open_as("VYREURL", site.at + "/shell")
    check("Windows hands over an address without fetching it", until(lambda: "Sidan /shell" in title(hwnd), 30) and not site.others, (title(hwnd), site.others))
    check("VYRE starts by its name alone", open_as(None, "VYRE.exe", site.at + "/by-name") and site.got("/by-name") and until(lambda: "Sidan /by-name" in title(hwnd), 10) and windows(MAIN) == [hwnd], (site.seen, title(hwnd)))
    check("one VYRE is running", until(lambda: len(processes()) == 1, 10), processes())
    return hwnd


def question(hwnd):
    """The question in the browser, with the real registry."""
    to_front(hwnd)
    panel = asks(MAIN)
    check("VYRE asks about the default browser", panel, "front window: " + title(user.GetForegroundWindow()))
    time.sleep(0.3)
    picture("20-question")
    press(hwnd, DOWN)
    picture("21-question-chosen", panel)
    press(hwnd, ENTER)
    check("the answer is remembered", until((HOME / "standardfraga.txt").is_file, 5))
    settings = until(lambda: b"SystemSettings.exe" in subprocess.run(["tasklist"], capture_output=True).stdout, 20)
    check("the settings of Windows open", settings)
    time.sleep(6)
    picture("22-windows-settings")
    close_settings()
    chosen = value(r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice", "ProgId")
    check("VYRE has not chosen itself", chosen != "VYREURL", chosen)


def own_profile(site):
    """With a profile of its own VYRE takes the answer from a file and leaves Windows alone."""
    before = json.dumps([[k, n, value(k, n)] for k in (CLIENT, r"Software\Classes\VYREURL\shell\open\command") for n in ("", "x")])
    folder = WORK / "profil"
    folder.mkdir()
    (folder / "prov-standard.txt").write_text("nej")
    (folder / "installningar.txt").write_text("version=2\nspråk=en-US\ntema=mörkt\n", encoding="utf-8")
    program = WORK / "vyre-zip"
    program.mkdir()
    shutil.copyfile(PROGRAM, program / "VYRE.exe")
    start = [program / "VYRE.exe", "--profil", folder]

    def own_window():
        for hwnd in all_windows():
            if hwnd[1].startswith((MAIN + ".", PRIVATE + ".")) and hwnd[1].count(".") == 2 and hwnd[1].rsplit(".", 1)[1].isdigit():
                return hwnd
        return None
    subprocess.Popen(start)
    hwnd, kind = until(own_window) or (None, "")
    to_front(hwnd)
    check("the question comes with a profile of its own", asks(kind))
    # What happens when another window or a page takes the keyboard at once.
    user.PostMessageW(hwnd, 6, 0, 0)
    check("a question that nobody saw is closed and not counted", until(lambda: not asks(kind, 0), 5) and not until((folder / "standardfraga.txt").is_file, 5))
    to_front(hwnd)
    check("it comes back later", asks(kind))
    time.sleep(0.3)
    picture("30-question-dark")
    press(hwnd, UP, ENTER)
    check("No closes the question", until(lambda: not asks(kind, 0), 5) and until((folder / "standardfraga.txt").is_file, 5) and not (folder / "prov-svar.txt").exists())
    user.PostMessageW(hwnd, 0x8004, 27, 0)
    time.sleep(1)
    for _ in range(9):
        user.PostMessageW(hwnd, 0x20A, (0x10000 - 120) << 16, 400 << 16 | 500)
        time.sleep(0.2)
    time.sleep(0.5)
    picture("31-settings-row", hwnd)
    (folder / "prov-standard.txt").write_text("ja")
    time.sleep(3)
    picture("32-settings-default", hwnd)
    (folder / "prov-standard.txt").write_text("nej")
    user.PostMessageW(hwnd, 0x10, 0, 0)
    until(lambda: not user.IsWindow(hwnd))
    time.sleep(6)
    stamp = (folder / "standardfraga.txt").stat().st_mtime_ns
    subprocess.Popen(start)
    hwnd, kind = until(own_window) or (None, "")
    to_front(hwnd)
    time.sleep(22)
    check("it is asked only once", not asks(kind, 0) and (folder / "standardfraga.txt").stat().st_mtime_ns == stamp)
    user.PostMessageW(hwnd, 0x10, 0, 0)
    until(lambda: not user.IsWindow(hwnd))
    time.sleep(6)
    (folder / "standardfraga.txt").unlink()
    subprocess.Popen([*start, "--privat"])
    hwnd, kind = until(own_window) or (None, "")
    to_front(hwnd)
    time.sleep(22)
    check("a private window never asks", hwnd and "Privat" in kind and not asks(kind, 0) and not (folder / "standardfraga.txt").exists(), kind)
    user.PostMessageW(hwnd, 0x10, 0, 0)
    until(lambda: not user.IsWindow(hwnd) and len(processes()) == 1, 20)
    after = json.dumps([[k, n, value(k, n)] for k in (CLIENT, r"Software\Classes\VYREURL\shell\open\command") for n in ("", "x")])
    check("a profile of its own leaves the registry alone", before == after, after)


def all_windows():
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        text = ctypes.create_unicode_buffer(200)
        user.GetClassNameW(wintypes.HWND(hwnd), text, 200)
        out.append((hwnd, text.value))
        return True
    user.EnumWindows(each, 0)
    return out


def update(site, exe, files, folder_file):
    """A newer setup program while VYRE is running with two tabs."""
    newer = dict(files)
    del newer["notices/WebView2-NOTICE.txt"]
    newer["notices/new/Added.txt"] = b"new"
    newer["LICENSE"] += b"\nchanged"
    setup = WORK / "newer-setup.exe"
    setup.write_bytes(package.setup_bytes(exe, newer, "0.10.1"))
    folder_file.write_text("min")
    hwnd = window(MAIN)
    check("VYRE is open before the update", hwnd)
    follow(site.at + "/last")
    check("a second address opens in the same window", until(lambda: "Sidan /last" in title(hwnd), 30) and windows(MAIN) == [hwnd], title(hwnd))
    time.sleep(2)
    check("a silent update over a running VYRE", run([setup, "--tyst"]) == WENT_WELL)
    check("VYRE has closed", not windows(MAIN) and not processes(), processes())
    tabs = (HOME / "flikar.txt").read_text(encoding="utf-8")
    check("the tabs were saved", site.at + "/first?q=1&b=2" in tabs and site.at + "/last" in tabs, tabs[:900])
    installed(setup, newer, "0.10.1")
    check("a file of the user's own is left alone", folder_file.read_text() == "min")
    check("both shortcuts remain", [s.lower() for s in links()] == [str(PROGRAM).lower()] * 2, links())
    site.seen.clear()
    os.startfile(Path(script("[Environment]::GetFolderPath('Programs')")) / "VYRE.lnk")
    hwnd = window(MAIN)
    check("the shortcut starts the new version with the old tabs", hwnd and site.got("/last"), (site.seen, title(hwnd) if hwnd else ""))
    return newer


def update_in_window(exe, files):
    setup = WORK / "newest-setup.exe"
    setup.write_bytes(package.setup_bytes(exe, files, "0.10.2"))
    process = subprocess.Popen([setup])
    hwnd = window(SETUP)
    time.sleep(0.7)
    check("the window says that it is an update", title(hwnd) == "Uppdatera VYRE", title(hwnd))
    picture("40-update", hwnd)
    double_click(hwnd, 440, 321)
    check("the update is done after a double-click", until(lambda: value(UNINSTALL, "DisplayVersion") == full("0.10.2"), 40))
    time.sleep(1.5)
    picture("41-updated", hwnd)
    check("VYRE was closed for it", not windows(MAIN))
    press(hwnd, ENTER)
    check("the last button starts VYRE", window(MAIN) and until(lambda: process.poll() is not None) and process.returncode == WENT_WELL, process.returncode)


def back_to_older(site, exe, files):
    """An older setup program must not pass for an update."""
    setup = WORK / "older-setup.exe"
    setup.write_bytes(package.setup_bytes(exe, {**files, "LICENSE": files["LICENSE"] + b"\nolder"}, "0.10.1"))
    before, opened = files_in(PLACE), windows(MAIN)
    check("a silent installation of an older version is refused", run([setup, "--tyst"]) == TOO_OLD)
    check("nothing has changed", files_in(PLACE) == before and value(UNINSTALL, "DisplayVersion") == full("0.10.2") and windows(MAIN) == opened)
    process = subprocess.Popen([setup])
    hwnd = window(SETUP)
    time.sleep(0.7)
    check("the window says that it is older", title(hwnd) == "Installera äldre version", title(hwnd))
    picture("42-older", hwnd)
    press(hwnd, ESCAPE)
    check("giving up changes nothing", until(lambda: process.poll() is not None) and process.returncode == GAVE_UP and files_in(PLACE) == before, process.returncode)
    check("an older version is installed when it is asked for", run([setup, "--tyst", "--aldre"]) == WENT_WELL and value(UNINSTALL, "DisplayVersion") == full("0.10.1"))
    setup.write_bytes(package.setup_bytes(exe, files, "0.10.2"))
    check("and the newer one again after it", run([setup, "--tyst"]) == WENT_WELL and value(UNINSTALL, "DisplayVersion") == full("0.10.2"))
    subprocess.Popen([PROGRAM, site.at + "/steered"], env={**os.environ, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": "--remote-debugging-port=9479"})
    check("VYRE opens again", window(MAIN) and site.got("/steered"), site.seen)
    with socket.socket() as door:
        door.settimeout(3)
        check("the environment cannot open a debugging port in the user's own profile", door.connect_ex(("127.0.0.1", 9479)) != 0)


def stuck(setup):
    """A window that never closes. Nothing may be changed then, and nothing is ended by force."""
    asked = []

    @WINDOW_PROC
    def proc(hwnd, message, a, b):
        if message == 0x10:
            asked.append(hwnd)
            return 0
        return user.DefWindowProcW(hwnd, message, a, b)
    kind = WindowClass(proc=proc, name=MAIN)
    ready, end = threading.Event(), threading.Event()

    def own():
        user.RegisterClassW(ctypes.byref(kind))
        hwnd = user.CreateWindowExW(0, MAIN, "stuck", 0x10CF0000, 0, 0, 200, 200, None, None, None, None)
        ready.set()
        message = wintypes.MSG()
        while not end.is_set():
            while user.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                user.DispatchMessageW(ctypes.byref(message))
            time.sleep(0.02)
        user.DestroyWindow(hwnd)
    thread = threading.Thread(target=own)
    thread.start()
    ready.wait(5)
    before = files_in(PLACE)
    check("an update gives up when VYRE does not close", run([setup, "--tyst"]) == STILL_OPEN)
    check("it was asked once and nothing was changed", len(asked) == 1 and files_in(PLACE) == before, len(asked))
    end.set()
    thread.join()


def remove(folder_file):
    process = subprocess.Popen(value(UNINSTALL, "UninstallString"))
    hwnd = window(SETUP)
    time.sleep(0.7)
    check("the uninstaller asks first", title(hwnd) == "Avinstallera VYRE", title(hwnd))
    picture("50-uninstall", hwnd)
    press(hwnd, ESCAPE)
    check("Escape keeps VYRE", until(lambda: process.poll() is not None) and process.returncode == GAVE_UP and PROGRAM.is_file() and has_key(UNINSTALL))
    check("VYRE is open before it is removed", window(MAIN))
    with (PLACE / "LICENSE").open("rb"):
        check("a file that is in use stops the removal", run(value(UNINSTALL, "QuietUninstallString")) == NOT_WRITTEN)
    check("it can be tried again", has_key(UNINSTALL) and PROGRAM.is_file() and (PLACE / "filer.txt").is_file())
    check("the silent uninstaller", run(value(UNINSTALL, "QuietUninstallString")) == WENT_WELL)
    nothing_installed("nothing is left in the registry or as a shortcut", folder=False)
    check("only the user's own file is left in the folder", set(files_in(PLACE)) == {folder_file.name}, sorted(files_in(PLACE)))
    check("the profile is kept", (HOME / "flikar.txt").is_file() and (HOME / "installningar.txt").is_file())
    own_copy_is_gone()
    shutil.rmtree(PLACE, ignore_errors=True)


def own_copy_is_gone():
    places = (Path(os.environ["TEMP"]), PLACE.parent)
    left = until(lambda: not [p for f in places for p in f.glob("VYRE-bort-*")], 30)
    check("the uninstaller deletes itself", left, [str(p) for f in places for p in f.glob("VYRE-bort-*")])


def by_hand(setup, files):
    """The first installation through the window with its own choices, and an uninstallation that removes everything."""
    trap = WORK / "downloads"
    trap.mkdir()
    # Working copies of what Windows loads on its own. None of them may be taken from here.
    system = Path(os.environ["SystemRoot"], "System32")
    for name in TRAPS:
        if (system / name).is_file():
            shutil.copyfile(system / name, trap / name)
    shutil.copyfile(setup, trap / "setup.exe")
    process = subprocess.Popen([trap / "setup.exe"])
    hwnd = window(SETUP)
    time.sleep(0.7)
    press(hwnd, ENTER)
    check("the window installs VYRE", until(lambda: has_key(UNINSTALL), 40))
    until(lambda: b"SystemSettings.exe" in subprocess.run(["tasklist"], capture_output=True).stdout, 20)
    time.sleep(6)
    picture("60-installed-and-settings")
    close_settings()
    time.sleep(1)
    picture("61-installed", hwnd)
    loaded = script(f"(Get-Process -Id {process.pid}).Modules.FileName").lower().splitlines()
    foreign = [p for p in loaded if p.startswith(str(trap).lower()) and not p.endswith("setup.exe")]
    check("no library next to the setup program was loaded", len(loaded) > 20 and not foreign, foreign or len(loaded))
    installed(setup, files, package.version_of("src"))
    check("a new user gets both shortcuts", [s.lower() for s in links()] == [str(PROGRAM).lower()] * 2, links())
    press(hwnd, ESCAPE)
    check("the window closes", until(lambda: process.poll() is not None) and process.returncode == WENT_WELL, process.returncode)
    outside = WORK / "another place"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    _winapi.CreateJunction(str(outside), str(HOME / "link"))
    process = subprocess.Popen(value(UNINSTALL, "UninstallString"))
    hwnd = window(SETUP)
    time.sleep(0.7)
    press(hwnd, TAB, TAB, TAB, SPACE)
    picture("62-uninstall-everything", hwnd)
    press(hwnd, ENTER)
    check("the uninstaller is done", until(lambda: title(hwnd) and not has_key(UNINSTALL) and not HOME.exists(), 40), HOME.exists())
    time.sleep(1)
    picture("63-uninstalled", hwnd)
    press(hwnd, ESCAPE)
    check("the uninstaller ends", until(lambda: process.poll() is not None) and process.returncode == WENT_WELL, process.returncode)
    nothing_installed("nothing at all is left")
    check("the profile is removed when it is asked for", not HOME.exists())
    check("what a link in the profile leads to is kept", (outside / "keep.txt").is_file())
    own_copy_is_gone()


class Startup(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("a", wintypes.LPWSTR), ("desktop", wintypes.LPWSTR), ("title", wintypes.LPWSTR), ("n", wintypes.DWORD * 8),
                ("show", wintypes.WORD), ("more", wintypes.WORD), ("p", ctypes.c_void_p), ("io", wintypes.HANDLE * 3)]


class Label(ctypes.Structure):
    _fields_ = [("sid", ctypes.c_void_p), ("flags", wintypes.DWORD)]


def as_ordinary_user():
    """Runs this test once more, as if the user had not chosen to be an administrator. Gives back the exit code."""
    a, k = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)

    def need(done):
        if not done:
            raise ctypes.WinError(ctypes.get_last_error())
    k.GetCurrentProcess.restype = wintypes.HANDLE
    mine, low, sid = wintypes.HANDLE(), wintypes.HANDLE(), ctypes.c_void_p()
    need(a.OpenProcessToken(wintypes.HANDLE(k.GetCurrentProcess()), 0xF01FF, ctypes.byref(mine)))
    need(a.CreateRestrictedToken(mine, 4, 0, None, 0, None, 0, None, ctypes.byref(low)))
    need(a.ConvertStringSidToSidW("S-1-16-8192", ctypes.byref(sid)))
    label = Label(sid, 0x20)
    need(a.SetTokenInformation(low, 25, ctypes.byref(label), ctypes.sizeof(label)))
    # What an administrator makes belongs to the administrators. The new program could not open its own objects then.
    need(a.SetTokenInformation(low, 6, ctypes.byref(ctypes.c_void_p()), ctypes.sizeof(ctypes.c_void_p)))
    everyone = ctypes.create_string_buffer(64)
    need(a.InitializeSecurityDescriptor(everyone, 1))
    need(a.SetSecurityDescriptorDacl(everyone, True, None, False))
    user.GetProcessWindowStation.restype = user.GetThreadDesktop.restype = wintypes.HANDLE
    for place in (user.GetProcessWindowStation(), user.GetThreadDesktop(k.GetCurrentThreadId())):
        need(user.SetUserObjectSecurity(wintypes.HANDLE(place), ctypes.byref(wintypes.DWORD(4)), everyone))
    build = package.ROOT / "build"
    subprocess.run(["icacls", build, "/grant", "*S-1-1-0:(OI)(CI)F", "/T", "/Q"], capture_output=True, check=True)
    # Lets the test choose the front window.
    user.SystemParametersInfoW(0x2001, 0, None, 0)
    log = build / "setup-test.txt"
    log.unlink(missing_ok=True)
    start, made = Startup(), (wintypes.HANDLE * 3)()
    start.size = ctypes.sizeof(start)
    command = f'cmd /s /c ""{sys.executable}" -B -X utf8 "{Path(__file__).resolve()}" ordinary > "{log}" 2>&1"'
    need(a.CreateProcessAsUserW(low, None, ctypes.create_unicode_buffer(command), None, None, False, 0x08000000, None, None, ctypes.byref(start), made))
    ended = k.WaitForSingleObject(wintypes.HANDLE(made[0]), 1200 * 1000) == 0
    print(log.read_text(encoding="utf-8", errors="replace"), flush=True)
    code = wintypes.DWORD()
    k.GetExitCodeProcess(wintypes.HANDLE(made[0]), ctypes.byref(code))
    if not ended:
        print("FEL  the test did not end in 20 minutes")
    return code.value if ended else 1


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("This test changes the real registry, Start menu and profile. It only runs in GitHub Actions.")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:] != ["ordinary"]:
        raise SystemExit(as_ordinary_user())
    check("the test is not an administrator", not shell.IsUserAnAdmin())
    user.SetProcessDPIAware()
    setup, = (package.ROOT / "build/packages").glob("*-developer-setup.exe")
    exe = (package.ROOT / "build/windows-x64/VYRE.exe").read_bytes()
    files, _ = package.windows_files(package.ROOT / "build/windows-x64/VYRE.exe", None)
    for folder in (WORK, PICTURES):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    if HOME.exists() or not nothing_installed("the machine is clean"):
        raise SystemExit("VYRE has been used on this machine already")
    site = Site()
    folder_file = PLACE / "min fil.txt"

    def first():
        check("a silent installation", run([setup, "--tyst", "--skrivbord"]) == WENT_WELL)
        installed(setup, files, package.version_of("src"))
        check("the shortcuts start VYRE", [s.lower() for s in links()] == [str(PROGRAM).lower()] * 2, links())
        check("a silent installation leaves the question to VYRE", not (HOME / "standardfraga.txt").exists())
    steps = [lambda: refused(setup), lambda: looks(setup), first, lambda: question(opens(site)), lambda: own_profile(site),
             lambda: update(site, exe, files, folder_file), lambda: update_in_window(exe, files), lambda: back_to_older(site, exe, files),
             lambda: remove(folder_file)]
    for step in steps:
        try:
            step()
        except Exception:
            check("a step of the test stopped", False, traceback.format_exc())
            picture(f"99-FEL-{count['FEL']}")
    close_all()
    try:
        check("everything has closed", not processes(), processes())
        run([setup, "--tyst"])
        stuck(setup)
        run([PROGRAM, "--avinstallera", "--tyst", "--ta-bort-profil"])
        shutil.rmtree(PLACE, ignore_errors=True)
        nothing_installed("ready for the last part")
        HOME.mkdir(exist_ok=True)
        (HOME / "installningar.txt").write_text("version=2\nspråk=sv-SE\n", encoding="utf-8")
        by_hand(setup, files)
    except Exception:
        check("a step of the test stopped", False, traceback.format_exc())
        picture(f"99-FEL-{count['FEL']}")
    print(f"{count['ok']} right, {count['FEL']} wrong")
    sys.stdout.flush()
    os._exit(1 if count["FEL"] else 0)


if __name__ == "__main__":
    main()
