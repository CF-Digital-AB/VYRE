"""Runs window suites one after another and repeats their lines as GitHub annotations.

The runners are elevated, and WebView2 then ignores the debugging port that the suites need. Each suite therefore gets
the rights of an ordinary user.
"""
import ctypes, ctypes.wintypes as w, os, subprocess, sys, tempfile
a, k, u = (ctypes.WinDLL(x, use_last_error=True) for x in ('advapi32', 'kernel32', 'user32'))


class Startup(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('a', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR), ('n', w.DWORD * 8), ('show', w.WORD), ('more', w.WORD), ('p', ctypes.c_void_p), ('io', w.HANDLE * 3)]


class Made(ctypes.Structure):
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]


class Label(ctypes.Structure):
    _fields_ = [('sid', ctypes.c_void_p), ('flags', w.DWORD)]


def need(x):
    if not x: raise ctypes.WinError(ctypes.get_last_error())


def ordinary(command, seconds):
    """Runs a command as if the user had not chosen to be administrator. Gives back the exit code."""
    k.GetCurrentProcess.restype = w.HANDLE
    mine, low, sid = w.HANDLE(), w.HANDLE(), ctypes.c_void_p()
    need(a.OpenProcessToken(w.HANDLE(k.GetCurrentProcess()), 0xf01ff, ctypes.byref(mine)))
    need(a.CreateRestrictedToken(mine, 4, 0, None, 0, None, 0, None, ctypes.byref(low)))
    need(a.ConvertStringSidToSidW('S-1-16-8192', ctypes.byref(sid)))
    label = Label(sid, 0x20)
    need(a.SetTokenInformation(low, 25, ctypes.byref(label), ctypes.sizeof(label)))
    # What an administrator makes belongs to the administrators. Without this the new program cannot open its own objects.
    need(a.SetTokenInformation(low, 6, ctypes.byref(ctypes.c_void_p()), ctypes.sizeof(ctypes.c_void_p)))
    start, made = Startup(), Made(); start.cb = ctypes.sizeof(start)
    need(a.CreateProcessAsUserW(low, None, ctypes.create_unicode_buffer(command), None, None, False, 0x08000000, None, None, ctypes.byref(start), ctypes.byref(made)))
    if k.WaitForSingleObject(made.process, int(seconds * 1000)): subprocess.run(['taskkill', '/T', '/F', '/PID', str(made.pid)], capture_output=True)
    code = w.DWORD(); k.GetExitCodeProcess(made.process, ctypes.byref(code)); return code.value


def open_desktop():
    """Lets an ordinary user draw on the desktop of this session. Gives back the names of the two objects."""
    u.GetProcessWindowStation.restype = u.GetThreadDesktop.restype = w.HANDLE
    rights, names = ctypes.create_string_buffer(64), []
    need(a.InitializeSecurityDescriptor(rights, 1)); need(a.SetSecurityDescriptorDacl(rights, True, None, False))
    for h in (u.GetProcessWindowStation(), u.GetThreadDesktop(k.GetCurrentThreadId())):
        name = ctypes.create_unicode_buffer(128); u.GetUserObjectInformationW(w.HANDLE(h), 2, name, 256, None); names.append(name.value)
        need(u.SetUserObjectSecurity(w.HANDLE(h), ctypes.byref(w.DWORD(4)), rights))
    return names


def tell(kind, title, text):
    print(f"::{kind} title={title}::" + text[-3900:].replace('%', '%25').replace('\r', '').replace('\n', '%0A'), flush=True)


exe, bad = os.path.abspath(sys.argv[1]), 0
open_desktop()
# The suites send their own mouse messages. The real pointer must not lie over the window, as Windows then adds its own.
u.SetCursorPos(u.GetSystemMetrics(0) - 1, u.GetSystemMetrics(1) - 1)
for suite in sys.argv[2:]:
    name, *part = suite.split(':'); base = tempfile.mkdtemp(prefix='vyre-'); [os.makedirs(os.path.join(base, d)) for d in ('shots', 'tillagg')]
    # The folder belongs to the administrators, and the suite is not one of them.
    subprocess.run(['icacls', base, '/grant', '*S-1-1-0:(OI)(CI)F', '/T'], capture_output=True, check=True)
    log = os.path.join(base, 'log.txt')
    code = ordinary(f'cmd /s /c ""{sys.executable}" -X utf8 app/tests/{name}_check.py "{exe}" "{base}" {" ".join(part)} > "{log}" 2>&1"', 280)
    text = open(log, encoding='utf-8', errors='replace').read() if os.path.exists(log) else 'no output'
    print(f'=== {suite}: {code}\n{text}', flush=True); bad += code != 0
    lines = text.splitlines()
    tell('error' if code else 'notice', f"{suite.replace(':', ' ')} code {code}", '\n'.join([x for x in lines if not x.startswith('ok')][-40:]) + f"\n{sum(x.startswith('ok') for x in lines)} lines ok")
sys.exit(bad > 0)
