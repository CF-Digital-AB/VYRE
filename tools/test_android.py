"""Try the checks of an APK, and the signing of it, on made-up files. Needs no Android SDK."""
import hashlib
import io
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import android
import android_check as check
import android_sign
import package

VERSION = package.version_of("android")
CODE = sum(int(n) * m for n, m in zip(VERSION.split("."), (1_000_000, 1_000, 1)))
APPLICATION = {"allowBackup": False, "extractNativeLibs": False}


def manifest(application=APPLICATION, permissions=check.PERMISSIONS, exported=(".Main",), sdk=(check.LOWEST, check.TARGET), name="se.cfdigital.vyre",
             version=(VERSION, CODE)):
    """A compiled AndroidManifest.xml with only what the check looks at."""
    tree = [("manifest", {"package": name, "versionName": version[0], "versionCode": version[1]}, [
        ("uses-sdk", {"minSdkVersion": sdk[0], "targetSdkVersion": sdk[1]}, []),
        *(("uses-permission", {"name": p}, []) for p in sorted(permissions)),
        ("application", application, [("activity", {"name": e, "exported": True}, []) for e in exported])])]
    words, body = [], b""

    def word(s):
        if s not in words:
            words.append(s)
        return words.index(s)

    def write(element):
        nonlocal body
        name, values, inside = element
        rows = b""
        for key, value in values.items():
            kind, number = (3, word(value)) if isinstance(value, str) else (0x12, 0xffffffff if value else 0) if isinstance(value, bool) else (0x10, value)
            rows += struct.pack("<IIIHBBI", 0xffffffff, word(key), number if kind == 3 else 0xffffffff, 8, 0, kind, number)
        part = struct.pack("<IIIIHHHHHH", 1, 0xffffffff, 0xffffffff, word(name), 20, 20, len(values), 0, 0, 0) + rows
        body += struct.pack("<HHI", 0x102, 16, 8 + len(part)) + part
        for child in inside:
            write(child)
        body += struct.pack("<HHIIIII", 0x103, 16, 24, 1, 0xffffffff, 0xffffffff, word(name))
    for element in tree:
        write(element)
    text = [bytes((len(w), len(w.encode()))) + w.encode() + b"\0" for w in words]
    places = [sum(map(len, text[:i])) for i in range(len(text))]
    pool = struct.pack(f"<IIIII{len(text)}I", len(text), 0, 256, 28 + 4 * len(text), 0, *places) + b"".join(text)
    pool += b"\0" * (-len(pool) % 4)
    pool = struct.pack("<HHI", 1, 28, 8 + len(pool)) + pool
    return struct.pack("<HHI", 3, 8, 8 + len(pool) + len(body)) + pool + body


def dex(classes=("Lse/cfdigital/vyre/Main;",), uses=(("Landroid/webkit/WebView;", "reload"),)):
    """A classes.dex with these classes, and calls of these methods without parameters."""
    words = sorted({"V", *classes, *(n for pair in uses for n in pair)})
    kinds = sorted({"V", *classes, *(c for c, _ in uses)})
    text = [bytes((len(w),)) + w.encode() + b"\0" for w in words]
    at = 112
    tables = {}
    for name, count, size in (("s", len(words), 4), ("t", len(kinds), 4), ("p", 1, 12), ("f", 0, 8), ("m", len(uses), 8), ("c", len(classes), 32)):
        tables[name], at = (count, at), at + count * size
    out = bytearray(at) + b"".join(text)
    for i in range(len(words)):
        struct.pack_into("<I", out, tables["s"][1] + 4 * i, at + sum(map(len, text[:i])))
    for i, k in enumerate(kinds):
        struct.pack_into("<I", out, tables["t"][1] + 4 * i, words.index(k))
    struct.pack_into("<III", out, tables["p"][1], words.index("V"), kinds.index("V"), 0)
    for i, (holder, name) in enumerate(uses):
        struct.pack_into("<HHI", out, tables["m"][1] + 8 * i, kinds.index(holder), 0, words.index(name))
    for i, c in enumerate(classes):
        struct.pack_into("<I", out, tables["c"][1] + 32 * i, kinds.index(c))
    out[:8] = b"dex\n039\0"
    struct.pack_into("<12I", out, 56, *(n for k in "stpfmc" for n in tables[k]))
    return bytes(out)


def library(machine=0xb7, even=check.PAGE, needs=("libc.so",), more=b""):
    """The least that counts as a library: one part that is loaded, with the names of the libraries that it needs."""
    names = b"\0" + b"".join(n.encode() + b"\0" for n in needs)
    lines, at = [], 1
    for n in needs:
        lines.append((1, at))
        at += len(n) + 1
    lines += [(5, 0x1000 + 64 + 2 * 56 + 16 * (len(needs) + 2)), (0, 0)]
    table = b"".join(struct.pack("<qQ", *line) for line in lines)
    size = 64 + 2 * 56 + len(table) + len(names)
    head = b"\x7fELF\x02\x01\x01".ljust(16, b"\0") + struct.pack("<HHIQQQIHHHHHH", 3, machine, 1, 0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    parts = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x1000, 0x1000, size, size, even) + struct.pack("<IIQQQQQQ", 2, 4, 176, 0x10b0, 0x10b0, len(table), len(table), 8)
    return head + parts + table + names + more


def files(**changed):
    good = {"AndroidManifest.xml": manifest(), "assets/licences.txt": b"terms", "classes.dex": dex(), "lib/arm64-v8a/libvyre.so": library(),
            "res/xml/a.xml": b"x", "resources.arsc": b"\2\0\x0c\0"}
    return {**good, **{k.replace("__", "/"): v for k, v in changed.items()}}


def apk(content, day=(1980, 1, 1, 0, 0, 0), aligned=True):
    """What aapt2, Python and zipalign make together."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in content.items():
            entry = zipfile.ZipInfo(name, day)
            even = check.PAGE if name.endswith(".so") else 4
            if aligned:
                entry.extra = b"\0" * (-(out.tell() + 30 + len(name)) % even)
            z.writestr(entry, data)
    return out.getvalue()


def pieces(*parts):
    return b"".join(struct.pack("<I", len(p)) + p for p in parts)


def signed(data, certificate=b"a certificate", numbers=(check.V2, check.V3)):
    """The APK with a signing block that has the right shape. Nothing in it is a real signature."""
    start, end = check.directory(data)
    signer = pieces(pieces(b"", pieces(certificate)), b"", b"")
    blocks = b"".join(struct.pack("<QI", 4 + len(signer) + 8, n) + pieces(pieces(signer)) for n in numbers)
    fill = b"\0" * (-start % 4096)
    size = len(blocks) + 24
    block = struct.pack("<Q", size) + blocks + struct.pack("<Q", size) + check.MAGIC
    tail = bytearray(data[start:])
    struct.pack_into("<I", tail, end - start + 16, start + len(fill) + len(block))
    return data[:start] + fill + block + bytes(tail)


class Checks(unittest.TestCase):
    def refuses(self, why, data, version=VERSION):
        with self.assertRaisesRegex(ValueError, why):
            check.check(data, version)

    def test_a_good_one_passes(self):
        self.assertEqual(check.check(apk(files()), VERSION), files())
        self.assertEqual(check.check(signed(apk(files())), VERSION), files())

    def test_what_the_manifest_must_say(self):
        self.refuses("Another version", apk(files()), "9.9.9")
        for why, changed in {
            "can be debugged": dict(application={**APPLICATION, "debuggable": True}),
            "Backup is on": dict(application={"extractNativeLibs": False}),
            "would be unpacked": dict(application={"allowBackup": False, "extractNativeLibs": True}),
            "Other permissions": dict(permissions=check.PERMISSIONS | {"android.permission.READ_CONTACTS"}),
            "Other apps can reach": dict(exported=(".Main", ".Second")),
            "Other Android versions": dict(sdk=(28, check.TARGET)),
            "Another package name": dict(name="se.cfdigital.vyre.test"),
        }.items():
            self.refuses(why, apk(files(**{"AndroidManifest.xml": manifest(**changed)})))
        self.refuses("can be debugged", apk(files(**{"AndroidManifest.xml": manifest(application={**APPLICATION, "testOnly": True})})))
        self.refuses("Other permissions", apk(files(**{"AndroidManifest.xml": manifest(permissions=sorted(check.PERMISSIONS)[1:])})))

    def test_only_known_files(self):
        for name in ("lib__x86_64__libvyre.so", "lib__arm64-v8a__other.so", "mapping.txt", "META-INF__MANIFEST.MF", "META-INF__com__android__build__gradle__app-metadata.properties",
                     "kotlin__kotlin.kotlin_builtins", "classes2.dex", "assets__notes.txt", "res__raw__key.pem"):
            self.refuses("Unexpected files", apk(files(**{name: b"x"})))
        less = files()
        del less["assets/licences.txt"]
        self.refuses("Missing files", apk(less))
        self.refuses("and 2097152 is the most", apk(files(res__xml__b=b"")) + b"\0" * check.LARGEST)

    def test_only_known_code(self):
        def code(**what):
            return apk(files(**{"classes.dex": dex(**what)}))
        self.refuses("Classes from somewhere else", code(classes=("Lkotlin/Unit;", "Lse/cfdigital/vyre/Main;")))
        self.refuses("setWebContentsDebuggingEnabled", code(uses=(("Landroid/webkit/WebView;", "setWebContentsDebuggingEnabled"),)))
        self.refuses("addJavascriptInterface", code(uses=(("Lse/cfdigital/vyre/Web;", "addJavascriptInterface"),)))
        check.check(code(classes=("Landroid/window/OnBackInvokedCallback;", "Lse/cfdigital/vyre/Main;")), VERSION)
        self.refuses("Classes from somewhere else", code(classes=("Landroid/window/Other;", "Lse/cfdigital/vyre/Main;")))
        check.check(code(uses=(("Lorg/chromium/support_lib_boundary/Config;", "addJavascriptInterface"),)), VERSION)

    def test_the_library(self):
        def so(**what):
            return apk(files(**{"lib/arm64-v8a/libvyre.so": library(**what)}))
        self.refuses("for ARM64", so(machine=0x3e))
        self.refuses("not made for 16 KB pages", so(even=4096))
        self.refuses(r"needs \['libssl.so'\]", so(needs=("libc.so", "libssl.so")))
        self.refuses("still has .symtab", so(more=b".symtab\0"))
        self.refuses("not on a 16 KB page", apk(files(), aligned=False))
        self.assertEqual(check.needed(library(needs=("libc.so", "libdl.so"))), {"libc.so", "libdl.so"})

    def test_nothing_private(self):
        for text in (b"C:\\Users\\somebody\\x", b"/home/runner/work/", "D:\\Users\\a".encode("utf-16-le"), b"-----BEGIN EC PRIVATE KEY-----"):
            self.refuses("A private path", apk(files(**{"lib/arm64-v8a/libvyre.so": library(more=text)})))
        self.refuses("A time in the APK", apk(files(), day=(2026, 12, 31, 12, 0, 0)))

    def test_signatures(self):
        plain = apk(files())
        self.assertEqual(check.certificates(plain), [])
        done = signed(plain, b"somebody")
        self.assertEqual(check.certificates(done), [hashlib.sha256(b"somebody").hexdigest()])
        self.assertEqual(check.without_signature(done), plain)
        self.assertEqual(check.without_signature(plain), plain)
        self.refuses("the signatures v2 and v3", signed(plain, numbers=(check.V2,)))
        self.refuses("the signatures v2 and v3", signed(plain, numbers=(check.V2, check.V3, 0x71777777)))
        hidden = bytearray(done)
        hidden[check.directory(plain)[0]] = 1
        if check.directory(plain)[0] % 4096:
            with self.assertRaisesRegex(ValueError, "Something lies between"):
                check.without_signature(bytes(hidden))

    def test_newer_calls_are_found(self):
        with tempfile.TemporaryDirectory() as temp:
            versions = Path(temp) / "api-versions.xml"
            versions.write_text('<api><class name="a/B" since="1"><extends name="a/A"/><method name="old()V"/><method name="fresh()V" since="33"/></class>'
                                '<class name="a/A" since="1"><method name="above()V" since="31"/></class></api>', encoding="utf-8")
            code = check.Dex(dex(uses=(("La/B;", "old"), ("La/B;", "fresh"), ("La/B;", "above"), ("La/C;", "x"), ("Lse/cfdigital/vyre/Main;", "own"))))
            self.assertEqual(check.newer(code, versions), {"33 a/B.fresh", "31 a/B.above", "? a/C.x"})


class Source(unittest.TestCase):
    def test_the_manifest_asks_for_what_the_check_allows(self):
        text = (package.ROOT / "app/android/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'<uses-permission android:name="([^"]+)"', text)), check.PERMISSIONS)
        self.assertNotIn("debuggable", text)

    def test_names_in_android_are_translated(self):
        table = android.words()
        for text in android.STRINGS.values():
            self.assertEqual(len(table[text]), 4, text)
            self.assertFalse(re.search(r"""['"<&\\@?]""", "".join(table[text])), text)

    def test_terms_are_in_the_apk(self):
        text = android.licences().decode()
        for words in ("Mozilla Public License Version 2.0", "Apache License", "MIT License", "UNICODE LICENSE V3", "https://github.com/CF-Digital-AB/VYRE"):
            self.assertIn(words.lower(), text.lower())
        self.assertFalse(check.PRIVATE.search(text.encode()))

    def test_newer_calls_are_listed_in_order(self):
        lines = [s for s in (package.ROOT / "app/android/newer.txt").read_text(encoding="utf-8").splitlines() if not s.startswith("#")]
        self.assertEqual(lines, sorted(set(lines)))


class Packing(unittest.TestCase):
    def test_only_an_unsigned_one_is_packed(self):
        with tempfile.TemporaryDirectory() as temp:
            made, out = Path(temp) / "made.apk", Path(temp) / "out"
            made.write_bytes(apk(files()))
            path = package.bundle_android(made, out)
            self.assertEqual(path.name, f"VYRE-{VERSION}-android-arm64-unsigned.apk")
            self.assertEqual(path.read_bytes(), made.read_bytes())
            self.assertEqual(sorted(p.name for p in out.iterdir()), [path.name, path.name + ".sha256"])
            made.write_bytes(signed(apk(files()), b"VYRE test"))
            with self.assertRaisesRegex(ValueError, "nobody has signed"):
                package.bundle_android(made, out)
            made.write_bytes(apk(files(**{"AndroidManifest.xml": manifest(name="se.cfdigital.vyre.test")})))
            with self.assertRaisesRegex(ValueError, "Another package name"):
                package.bundle_android(made, out)


class Signing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plain, self.key, self.pin, self.out = (self.root / n for n in ("plain.apk", "key.p12", "pin", "out"))
        self.plain.write_bytes(apk(files()))
        self.key.write_bytes(b"a key")
        self.pin.write_text(hashlib.sha256(b"VYRE").hexdigest() + "\n")

    def sign(self, maker):
        """Signs with `maker` in place of apksigner."""
        with patch.object(android_sign, "PIN", self.pin), patch.object(android_sign, "apksigner", maker):
            return android_sign.release(self.plain, self.key, self.out)

    def refused(self, why, maker=None):
        with self.assertRaisesRegex(ValueError, why):
            self.sign(maker or self.by(b"VYRE"))
        self.assertFalse(self.out.exists() and any(self.out.iterdir()))

    @staticmethod
    def by(certificate, change=lambda data: data):
        def run(plain, _key, done):
            done.write_bytes(signed(change(plain.read_bytes()), certificate))
        return run

    def test_the_right_key(self):
        path = self.sign(self.by(b"VYRE"))
        self.assertEqual(path.name, f"VYRE-{package.version_of('android')}-android-arm64.apk")
        self.assertEqual(check.without_signature(path.read_bytes()), self.plain.read_bytes())
        self.assertEqual(path.with_name(path.name + ".sha256").read_text().split(), [hashlib.sha256(path.read_bytes()).hexdigest(), path.name])

    def test_another_key_is_refused(self):
        self.refused("another certificate", self.by(b"VYRE test"))

    def test_nothing_is_signed_without_a_certificate_to_compare_with(self):
        self.pin.unlink()
        self.refused("android-cert.sha256")
        self.pin.write_text("not yet\n")
        self.refused("android-cert.sha256")

    def test_changed_contents_are_refused(self):
        other = apk(files(**{"res/xml/a.xml": b"y"}))
        self.refused("not the APK", self.by(b"VYRE", lambda _: other))

    def test_a_signed_one_is_not_signed_again(self):
        self.plain.write_bytes(signed(apk(files()), b"VYRE test"))
        self.refused("already signed")

    def test_a_bad_one_is_not_signed(self):
        self.plain.write_bytes(apk(files(**{"AndroidManifest.xml": manifest(application={**APPLICATION, "debuggable": True})})))
        self.refused("can be debugged")

    def test_the_key_stays_outside_the_repository(self):
        self.key = package.ROOT / "tools/vyre-android.p12"
        self.refused("outside")


if __name__ == "__main__":
    unittest.main()
