"""What must be true of an APK of VYRE. Plain Python, so that every system can check one.

    python tools/android_check.py 0.10.0 VYRE-0.10.0-android-arm64.apk ...
"""
import hashlib
import io
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree
import zipfile

V2, V3, V31, PADDING = 0x7109871a, 0xf05368c0, 0x1b93ad61, 0x42726577
MAGIC = b"APK Sig Block 42"
PERMISSIONS = {"android.permission." + name for name in (
    "INTERNET", "ACCESS_NETWORK_STATE", "CAMERA", "RECORD_AUDIO", "MODIFY_AUDIO_SETTINGS", "ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION")}
PAGE, LOWEST, TARGET = 16384, 29, 36
# Twice what VYRE needs. A file that is larger has something in it that nobody meant to ship.
LARGEST = 2 * 1024 * 1024
FILES = re.compile(r"AndroidManifest\.xml|classes\.dex|resources\.arsc|lib/arm64-v8a/libvyre\.so|assets/licences\.txt|res/[a-z0-9_/+-]+\.xml")
# VYRE's own classes and the one library. R8 puts what it makes itself beside the class it was made from.
CLASSES = re.compile(r"Lse/cfdigital/vyre/|Landroidx/webkit/|Landroidx/core/content/pm/PackageInfoCompat;|Lorg/chromium/support_lib_boundary/")
# Empty stand-ins that R8 makes, so that a class of ours can be read where Android is older than what it is made from.
# Android's own class comes first where there is one.
STAND_INS = {"Landroid/view/WindowInsetsAnimation$Callback;", "Landroid/window/OnBackInvokedCallback;", "Landroid/window/OnBackAnimationCallback;"}
LIBRARIES = {"libc.so", "libdl.so", "libm.so"}
# One opens every page to a computer with a cable, the other gives every page a way into the app.
NEVER = ("setWebContentsDebuggingEnabled", "addJavascriptInterface")
PRIVATE = re.compile(rb"[A-Za-z]:[\\/]Users[\\/]|/home/[a-z]|/Users/[a-z]|[\\/]AppData[\\/]|BEGIN [A-Z ]*PRIVATE KEY|sourceMappingURL")


def directory(data):
    """Where the list of files starts, and where the end record is."""
    end = data.rfind(b"PK\5\6")
    if end < 0 or end + 22 + struct.unpack_from("<H", data, end + 20)[0] != len(data):
        raise ValueError("Expected an APK")
    return struct.unpack_from("<I", data, end + 16)[0], end


def signatures(data):
    """The signature blocks by number. Nothing for an APK that is not signed with v2 or later."""
    start, _ = directory(data)
    if data[start - 16:start] != MAGIC:
        return {}, start
    size = struct.unpack_from("<Q", data, start - 24)[0]
    at, found = start - size, {}
    if struct.unpack_from("<Q", data, at - 8)[0] != size:
        raise ValueError("The signing block is damaged")
    while at < start - 24:
        length, number = struct.unpack_from("<QI", data, at)
        found[number] = data[at + 12:at + 8 + length]
        at += 8 + length
    return found, start - size - 8


def without_signature(data):
    """The APK as it was before it was signed. The tested, the released and the unsigned APK give the same bytes here."""
    start, end = directory(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        last = max(z.infolist(), key=lambda i: i.header_offset)
    # apksigner fills up with zeros to an even 4096 before its block.
    cut = last.header_offset + 30 + sum(struct.unpack_from("<HH", data, last.header_offset + 26)) + last.compress_size
    if any(data[cut:signatures(data)[1]]):
        raise ValueError("Something lies between the files and the signature")
    tail = bytearray(data[start:])
    struct.pack_into("<I", tail, end - start + 16, cut)
    return data[:cut] + bytes(tail)


def certificates(data):
    """The SHA-256 of the certificate of every signer, from the v3 block or else the v2 block."""
    found, _ = signatures(data)
    block = found.get(V3) or found.get(V2)
    if not block:
        return []
    def pieces(b):
        at = 0
        while at < len(b):
            n = struct.unpack_from("<I", b, at)[0]
            yield b[at + 4:at + 4 + n]
            at += 4 + n
    out = []
    for signer in pieces(next(pieces(block))):
        signed = next(pieces(signer))
        n = struct.unpack_from("<I", signed)[0]
        m = struct.unpack_from("<I", signed, 4 + n)[0]
        out.append(hashlib.sha256(next(pieces(signed[8 + n:8 + n + m]))).hexdigest())
    return out


def manifest(data):
    """The elements of a compiled AndroidManifest.xml as (path, attributes)."""
    at, words, where, out = 8, [], [], []
    while at < len(data):
        kind, head, size = struct.unpack_from("<HHI", data, at)
        if kind == 1:
            count, _, flags, first = struct.unpack_from("<IIII", data, at + 8)
            for i in range(count):
                p = at + first + struct.unpack_from("<I", data, at + 28 + 4 * i)[0]
                if flags & 256:
                    p += 2 if data[p] & 128 else 1
                    n = data[p]
                    if n & 128:
                        n, p = (n & 127) << 8 | data[p + 1], p + 1
                    words.append(data[p + 1:p + 1 + n].decode("utf-8"))
                else:
                    n = struct.unpack_from("<H", data, p)[0]
                    words.append(data[p + 2:p + 2 + 2 * n].decode("utf-16-le"))
        elif kind == 0x102:
            name, begin, step, count = struct.unpack_from("<IHHH", data, at + 20)
            values = {}
            for i in range(count):
                _, key, raw, _, _, sort, value = struct.unpack_from("<IIIHBBI", data, at + 16 + begin + step * i)
                values[words[key]] = words[raw] if raw != 0xffffffff else words[value] if sort == 3 else bool(value) if sort == 0x12 else value
            where.append(words[name])
            out.append(("/".join(where), values))
        elif kind == 0x103:
            where.pop()
        at += size
    return out


# ------------------------------------------------------------- The code
class Dex:
    """What classes.dex holds (`own`) and what it uses, as pairs of a class and a member."""

    def __init__(self, data):
        self.data = data
        if data[:4] != b"dex\n":
            raise ValueError("Expected a dex file")
        head = struct.unpack_from("<20I", data, 32)
        strings, types, protos, fields, methods, classes = (head[i:i + 2] for i in (6, 8, 10, 12, 14, 16))
        words = [self.word(self.number(strings[1] + 4 * i)) for i in range(strings[0])]
        kinds = [words[self.number(types[1] + 4 * i)] for i in range(types[0])]

        def signature(i):
            _, back, at = struct.unpack_from("<III", data, protos[1] + 12 * i)
            count = self.number(at) if at else 0
            return "(" + "".join(kinds[k] for k in struct.unpack_from(f"<{count}H", data, at + 4 if at else 0)) + ")" + kinds[back]
        self.own = {kinds[self.number(classes[1] + 32 * i)] for i in range(classes[0])}
        self.uses = set()
        for i in range(fields[0]):
            holder, _, name = struct.unpack_from("<HHI", data, fields[1] + 8 * i)
            self.uses.add((kinds[holder], words[name]))
        for i in range(methods[0]):
            holder, proto, name = struct.unpack_from("<HHI", data, methods[1] + 8 * i)
            self.uses.add((kinds[holder], words[name] + signature(proto)))

    def number(self, at):
        return struct.unpack_from("<I", self.data, at)[0]

    def word(self, at):
        while self.data[at] & 128:  # its length, which is not needed
            at += 1
        return self.data[at + 1:self.data.index(b"\0", at + 1)].decode("utf-8", "replace")


def newer(dex, versions):
    """What the code uses of Android that is newer than the lowest version, as "30 android/view/Window.setIt".

    `versions` is api-versions.xml of the SDK. This stands in for the warning NewApi of Gradle's Lint, and like that
    one it does not see whether the call is behind a question about the version."""
    known = {}
    for c in xml.etree.ElementTree.parse(versions).getroot().iter("class"):
        known[c.get("name")] = (int((c.get("since") or "1").split(".")[0]), {m.get("name"): m.get("since") for m in c if m.tag in ("method", "field")},
                                [m.get("name") for m in c if m.tag in ("extends", "implements")])

    def since(holder, member):
        if holder not in known:
            return None
        first, members, above = known[holder]
        if member in members:
            return max(first, int((members[member] or str(first)).split(".")[0]))
        found = [v for a in above if (v := since(a, member)) is not None]
        return max(first, min(found)) if found else None
    out = set()
    for holder, member in dex.uses:
        if holder in dex.own or not holder.startswith("L"):
            continue
        version = since(holder[1:-1], member)
        if version is None or version > LOWEST:
            out.add(f"{version or '?'} {holder[1:-1]}.{member.split('(')[0]}")
    return out


def needed(so):
    """The libraries that a library loads."""
    place, step, count = struct.unpack_from("<Q", so, 32)[0], *struct.unpack_from("<HH", so, 54)
    parts = [struct.unpack_from("<IIQQQQQQ", so, p) for p in range(place, place + step * count, step)]
    at, size = next(((p[2], p[5]) for p in parts if p[0] == 2), (0, 0))
    lines = [struct.unpack_from("<qQ", so, p) for p in range(at, at + size, 16)]
    if not lines:
        return set()
    text = next(v for k, v in lines if k == 5)
    text = next(text - p[3] + p[2] for p in parts if p[0] == 1 and p[3] <= text < p[3] + p[5])
    return {so[text + v:so.index(b"\0", text + v)].decode() for k, v in lines if k == 1}


def check(data, version):
    """Raises ValueError for an APK that must not be published. Gives back its files."""
    def need(good, what):
        if not good:
            raise ValueError(what)
    need(len(data) <= LARGEST, f"The APK is {len(data)} bytes, and {LARGEST} is the most")
    found, _ = signatures(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(z.testzip() is None, "The APK is damaged")
        entries = z.infolist()
        files = {i.filename: z.read(i) for i in entries}
    need(len(files) == len(entries), "The same name twice in the APK")
    need(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in entries), "A time in the APK")
    need(not (odd := [n for n in files if not FILES.fullmatch(n)]), f"Unexpected files: {odd}")
    need({"AndroidManifest.xml", "classes.dex", "resources.arsc", "lib/arm64-v8a/libvyre.so", "assets/licences.txt"} <= files.keys(), "Missing files")
    for i in entries:
        start = i.header_offset + 30 + sum(struct.unpack_from("<HH", data, i.header_offset + 26))
        if i.filename.endswith(".so"):
            need(i.compress_type == 0 and start % PAGE == 0, f"{i.filename} is not on a 16 KB page")
        elif i.filename == "resources.arsc":
            need(i.compress_type == 0 and start % 4 == 0, "resources.arsc has to be stored on an even place")
    so = files["lib/arm64-v8a/libvyre.so"]
    need(so[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<HH", so, 16) == (3, 0xb7), "Expected a library for ARM64")
    place, step, count = struct.unpack_from("<Q", so, 32)[0], *struct.unpack_from("<HH", so, 54)
    parts = [(struct.unpack_from("<I", so, p)[0], *struct.unpack_from("<Q", so, p + 16), *struct.unpack_from("<QQ", so, p + 40)) for p in range(place, place + step * count, step)]
    loads = [(at, at + size, even) for kind, at, size, even in parts if kind == 1]
    need(loads and all(even % PAGE == 0 for _, _, even in loads), "The library is not made for 16 KB pages")
    for kind, at, size, _ in parts:
        # What becomes read-only after the start must not share a 16 KB page with something that is written later.
        if kind == 0x6474e552:
            need((at + size) % PAGE == 0 or any(a <= at and b == at + size for a, b, _ in loads), "RELRO does not fit 16 KB pages")
    for section in (b".debug_info", b".symtab"):
        need(section + b"\0" not in so, f"The library still has {section.decode()}")
    need(not (odd := needed(so) - LIBRARIES), f"The library needs {sorted(odd)}")
    code = Dex(files["classes.dex"])
    need(not (odd := sorted(c for c in code.own - STAND_INS if not CLASSES.match(c))), f"Classes from somewhere else: {odd[:5]}")
    # The library has an own list of what a WebView can do, with names that nothing calls.
    odd = sorted(m for c, m in code.uses if m.split("(")[0] in NEVER and not c.startswith("Lorg/chromium/support_lib_boundary/"))
    need(not odd, f"The code must not use {odd}")
    tree = manifest(files["AndroidManifest.xml"])
    top, app = tree[0][1], next(v for p, v in tree if p == "manifest/application")
    sdk = next(v for p, v in tree if p == "manifest/uses-sdk")
    # A candidate has the same number as what it is a candidate for, and its own name.
    big, small, fix = map(int, version.split("-")[0].split("."))
    need(top["package"] == "se.cfdigital.vyre", "Another package name")
    need((top["versionName"], top["versionCode"]) == (version, big * 1_000_000 + small * 1_000 + fix), "Another version")
    need(not app.get("debuggable") and not app.get("testOnly"), "The APK can be debugged")
    need(app.get("allowBackup") is False, "Backup is on")
    need(app.get("extractNativeLibs") is False, "The library would be unpacked")
    need((sdk["minSdkVersion"], sdk["targetSdkVersion"]) == (LOWEST, TARGET), "Other Android versions")
    asked = {v["name"] for p, v in tree if p.startswith("manifest/uses-permission")}
    need(asked == PERMISSIONS, f"Other permissions: {sorted(asked ^ PERMISSIONS)}")
    shown = {v["name"] for p, v in tree if re.fullmatch("manifest/application/(activity|service|receiver|provider|activity-alias)", p) and v.get("exported")}
    need(shown == {".Main"}, f"Other apps can reach {sorted(shown)}")
    for name, content in files.items():
        need(not (m := PRIVATE.search(content) or PRIVATE.search(content.replace(b"\0", b""))), f"A private path in {name}: {m and m[0]}")
    need(not found or V2 in found and V3 in found and found.keys() <= {V2, V3, V31, PADDING}, "Expected the signatures v2 and v3 and nothing beside them")
    return files


def main(version, names):
    bad = 0
    for name in names:
        data = Path(name).read_bytes()
        try:
            verdict = f"ok, {len(check(data, version))} files, {len(data)} bytes"
        except ValueError as error:
            verdict, bad = f"REFUSED: {error}", 1
        print(f"{Path(name).name}: {verdict}\n   signed by {', '.join(certificates(data)) or 'nobody'}\n"
              f"   without signature {hashlib.sha256(without_signature(data)).hexdigest()}")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
