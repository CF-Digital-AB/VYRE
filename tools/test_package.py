"""Exercise release boundaries with synthetic files and no CF Auth Pass access."""
import base64
import configparser
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import ci
import ci_report
import package

DOCUMENTS = {"LICENSE", "NOTICE.md", *("notices/" + n for n in package.BLOOD_NOTICES)}


def zip_folder(folder, name):
    """Does what ditto does on a Mac, as far as the checks can tell."""
    with zipfile.ZipFile(name, "w") as z:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            entry = zipfile.ZipInfo(path.relative_to(folder.parent).as_posix())
            entry.external_attr = (0o755 if path.name == "VYRE" else 0o644) << 16
            z.writestr(entry, path.read_bytes())


def windows_program(library=b"KERNEL32.dll"):
    """The least that counts as a Windows program: one part with a list of imports and a load configuration."""
    head = bytearray(0x200)
    head[:2], head[60:64], head[64:68] = b"MZ", struct.pack("<I", 64), b"PE\0\0"
    struct.pack_into("<HH", head, 68, 0x8664, 1)
    struct.pack_into("<H", head, 84, 240)
    struct.pack_into("<I", head, 88 + 112 + 8, 0x1000)
    struct.pack_into("<I", head, 88 + 112 + 80, 0x1040)
    struct.pack_into("<8sIIII", head, 88 + 240, b".rdata", 0x200, 0x1000, 0x200, 0x200)
    part = bytearray(0x200)
    struct.pack_into("<I", part, 12, 0x1100)
    struct.pack_into("<I", part, 0x40, 112)
    part[0x100:0x100 + len(library)] = library
    return bytes(head + part)


class Packaging(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.exe = self.root / "VYRE.exe"
        self.exe.write_bytes(b"MZ test stub")
        self.dist = self.root / "chrome"
        self.dist.mkdir()
        (self.dist / "manifest.json").write_text(json.dumps({
            "name": "CF-AUTH-PASS", "version": "0.0.1", "manifest_version": 3,
            "background": {"service_worker": "worker.js"}, "action": {"default_popup": "popup.html"}
        }))
        for filename in ("worker.js", "content.js", "popup.html"):
            (self.dist / filename).write_text("fixture")

    def test_public_tree(self):
        names = subprocess.check_output(["git", "ls-files", "-z"], cwd=package.ROOT).decode().split("\0")
        for name in names:
            p = Path(name.lower())
            self.assertFalse({"tillagg", "cf-auth-pass", "dist", "node_modules", "extension"} & set(p.parts), name)
            self.assertNotIn(p.suffix, (".wasm", ".map", ".ts", ".tsx", ".js", ".zip", ".exe", ".pfx",
                                        ".apk", ".aar", ".jar", ".so", ".p12", ".jks", ".keystore"), name)

    def test_developer_ignores_adjacent_extension(self):
        (self.root / "tillagg").mkdir()
        (self.root / "tillagg" / "secret.txt").write_text("private")
        with zipfile.ZipFile(package.bundle(self.exe, None, self.root)) as z:
            self.assertFalse(any("tillagg/" in n for n in z.namelist()))
            self.assertIn("VYRE/LICENSE", z.namelist())

    def test_same_bytes_after_executable_timestamp_changes(self):
        first = package.bundle(self.exe, None, self.root).read_bytes()
        os.utime(self.exe, (1700000000, 1700000000))
        second = package.bundle(self.exe, None, self.root).read_bytes()
        self.assertEqual(first, second)

    def test_the_program_knows_the_reviewed_extension(self):
        # VYRE adds this build of the extension without a question, and no other.
        source = (package.ROOT / "app/src/plugin.blood").read_text("utf-8")
        self.assertIn(f'const BUNDLED: str = "{package.PIN.read_text().strip()}"', source)

    def test_only_exact_reviewed_bytes(self):
        pin = self.root / "pin"
        pin.write_text(package.fingerprint(package.extension_files(self.dist)))
        with patch.object(package, "PIN", pin):
            with zipfile.ZipFile(package.bundle(self.exe, self.dist, self.root)) as z:
                self.assertEqual(z.read(package.PREFIX + "content.js"), b"fixture")
            (self.dist / "worker.js").write_text("changed")
            with self.assertRaises(ValueError):
                package.bundle(self.exe, self.dist, self.root)

    def test_the_licences_of_the_extension_may_come_along(self):
        for name in package.EXTENSION_TEXTS:
            (self.dist / name).write_text("licence")
        self.assertLessEqual(set(package.EXTENSION_TEXTS), set(package.extension_files(self.dist)))
        (self.dist / "assets").mkdir(exist_ok=True)
        (self.dist / "assets/LICENSE").write_text("licence")
        with self.assertRaises(ValueError):
            package.extension_files(self.dist)

    def test_no_source_or_maps(self):
        for name in ("source.ts", "popup.js.map", ".env", "secret.pem"):
            path = self.dist / name
            path.write_text("test")
            with self.assertRaises(ValueError):
                package.extension_files(self.dist)
            path.unlink()
        (self.dist / "worker.js").write_text("//# sourceMappingURL=data:application/json;base64,e30=")
        with self.assertRaises(ValueError):
            package.extension_files(self.dist)

    def test_missing_extension_fails_closed(self):
        with self.assertRaises(ValueError):
            package.bundle(self.exe, self.root / "missing", self.root)
        self.assertFalse(list(self.root.glob("*.zip")))

    # --------------------------------------------------------- The setup program
    def read_setup(self, data):
        """Reads a setup program the way app/src/bundle.blood does."""
        at = package.program_end(data)
        self.assertEqual(data[at:at + 16], b"VYRE-PAKET-1\r\n\0\0")
        size, digest = struct.unpack_from("<Q32s", data, at + 16)
        at += 56
        index = data[at:at + size]
        self.assertEqual(hashlib.sha256(index).digest(), digest)
        at += size
        first, *lines = index.decode("ascii").splitlines()
        files = {}
        for line in lines:
            digest, size, rel = line.split(" ")
            files[rel] = data[at:at + int(size)]
            self.assertEqual(hashlib.sha256(files[rel]).hexdigest(), digest)
            at += int(size)
        self.assertEqual(at, len(data))
        return first, files

    def test_setup_has_the_files_of_the_zip(self):
        self.exe.write_bytes(windows_program())
        pin = self.root / "pin"
        pin.write_text(package.fingerprint(package.extension_files(self.dist)))
        with patch.object(package, "PIN", pin):
            for extension, edition in ((None, "-developer"), (self.dist, "")):
                path = package.bundle_setup(self.exe, extension, self.root)
                self.assertEqual(path.name, f"VYRE-{package.release_of('src')}-windows-x64{edition}-setup.exe")
                self.assertEqual(path.with_name(path.name + ".sha256").read_text().split(),
                                 [hashlib.sha256(path.read_bytes()).hexdigest(), path.name])
                first, files = self.read_setup(path.read_bytes())
                self.assertEqual(first, "VYRE " + package.version_of("src"))
                self.assertEqual(next(iter(files)), "VYRE.exe")
                with zipfile.ZipFile(package.bundle(self.exe, extension, self.root)) as z:
                    self.assertEqual(files, {n.removeprefix("VYRE/"): z.read(n) for n in z.namelist()})
                self.assertEqual(any("tillagg" in n for n in files), extension is not None)
                self.assertEqual(path.read_bytes(), package.bundle_setup(self.exe, extension, self.root).read_bytes())
            (self.dist / "worker.js").write_text("changed")
            with self.assertRaises(ValueError):
                package.bundle_setup(self.exe, self.dist, self.root)

    def test_setup_refuses_other_programs_and_names(self):
        for data in (b"MZ test stub", b"\x7fELF".ljust(100, b"\0"), windows_program() + b"more"):
            self.exe.write_bytes(data)
            with self.assertRaises(ValueError):
                package.bundle_setup(self.exe, None, self.root)
        self.assertFalse(list(self.root.glob("*-setup.exe")))
        for name in ("../a", "/a", "a\\b", "C:/a", ".hidden", "a/.b", "a b", "a.", "a/", "a//b", "a/../b", "\u00e5.txt"):
            with self.assertRaises(ValueError):
                package.setup_bytes(windows_program(), {"VYRE.exe": b"", name: b""}, "0.0.1")

    def test_program_loads_only_from_windows(self):
        self.exe.write_bytes(windows_program())
        ci.finish_windows(self.exe)
        changed = self.exe.read_bytes()
        self.assertEqual(struct.unpack_from("<H", changed, 0x240 + 78)[0], 0x800)
        self.assertEqual(sum(a != b for a, b in zip(changed, windows_program())), 1)
        for library in (b"VCRUNTIME140.dll", b"msvcp140.dll"):
            self.exe.write_bytes(windows_program(library))
            with self.assertRaises(SystemExit):
                ci.finish_windows(self.exe)

    # --------------------------------------------------------- Linux and macOS
    def linux_program(self, machine=0x3e):
        path = self.root / "vyre"
        path.write_bytes(b"\x7fELF\x02\x01\x01".ljust(16, b"\0") + b"\x03\0" + machine.to_bytes(2, "little") + b"test stub")
        return path

    def mac_app(self):
        app = self.root / "VYRE.app"
        for rel in package.APP_FILES:
            path = app / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"\xcf\xfa\xed\xfe\x0c\0\0\x01 test stub" if path.name == "VYRE" else b"fixture")
        return app

    def test_linux_archive(self):
        for machine, name in ((0x3e, "linux-x64"), (0xb7, "linux-arm64")):
            program = self.linux_program(machine)
            path = package.bundle_linux(program, self.root)
            self.assertTrue(path.name.endswith(name + ".tar.gz"))
            self.assertEqual(path.with_name(path.name + ".sha256").read_text().split()[1], path.name)
            with tarfile.open(path) as archive:
                files = {m.name.removeprefix("VYRE/"): m for m in archive}
                self.assertEqual(set(files), DOCUMENTS | {"vyre", "install.sh", "vyre.apparmor", "vyre.desktop", "vyre.png", "QUICKSTART-LINUX.md"})
                self.assertEqual({n for n, m in files.items() if m.mode & 0o111}, {"vyre", "install.sh"})
                self.assertEqual({(m.uid, m.gid, m.uname, m.gname) for m in files.values()}, {(0, 0, "", "")})
            first = path.read_bytes()
            os.utime(program, (1700000000, 1700000000))
            self.assertEqual(first, package.bundle_linux(program, self.root).read_bytes())

    def test_linux_refuses_other_programs(self):
        for program in (self.exe, self.linux_program(0x28), self.root / "missing"):
            with self.assertRaises(ValueError):
                package.bundle_linux(program, self.root)
        self.assertFalse(list(self.root.glob("*.tar.gz")))

    def test_mac_archive(self):
        # The stubs have no signature.
        with patch.object(package.shutil, "which", return_value=None):
            path = package.bundle_macos(self.mac_app(), self.root, zip_folder)
        with zipfile.ZipFile(path) as z:
            self.assertEqual({n.removeprefix("VYRE/") for n in z.namelist()},
                             DOCUMENTS | {"QUICKSTART-MACOS.md"} | {"VYRE.app/" + rel for rel in package.APP_FILES})

    def test_mac_refuses_unknown_or_missing_files(self):
        app = self.mac_app()
        extra = app / "Contents/Resources/content.js"
        extra.write_text("private")
        with self.assertRaises(ValueError):
            package.bundle_macos(app, self.root, zip_folder)
        extra.unlink()
        (app / "Contents/MacOS/VYRE").write_bytes(b"\xcf\xfa\xed\xfe\x07\0\0\x01 another processor")
        with self.assertRaises(ValueError):
            package.bundle_macos(app, self.root, zip_folder)
        (app / "Contents/Info.plist").unlink()
        with self.assertRaises(ValueError):
            package.bundle_macos(app, self.root, zip_folder)
        self.assertFalse(list(self.root.glob("*.zip")))

    @unittest.skipUnless(shutil.which("ditto"), "ditto is a part of macOS")
    def test_ditto_gives_the_same_bytes(self):
        app = self.mac_app()
        with patch.object(package.shutil, "which", return_value=None):
            first = package.bundle_macos(app, self.root).read_bytes()
            os.utime(app / "Contents/MacOS/VYRE", (1700000000, 1700000000))
            self.assertEqual(first, package.bundle_macos(app, self.root).read_bytes())

    def test_same_version_everywhere(self):
        versions = {package.version_of(system) for system in ("src", "linux", "macos", "android")}
        with (package.ROOT / "app/macos/Info.plist").open("rb") as file:
            info = plistlib.load(file)
        shown = re.search(r'const VERSION: str = "([^"]+)"', (package.ROOT / "app/src/settings.blood").read_text(encoding="utf-8"))[1]
        self.assertEqual(versions, {info["CFBundleShortVersionString"]})
        self.assertEqual(versions, {info["CFBundleVersion"]})
        self.assertEqual(versions, {shown})
        manifest = (package.ROOT / "app/assets/vyre.manifest").read_text(encoding="utf-8")
        self.assertEqual(versions, {re.search(r'name="VYRE" version="(\d+\.\d+\.\d+)\.0"', manifest)[1]})
        self.assertEqual(info["CFBundleExecutable"], "VYRE")
        self.assertEqual(info["CFBundleIconFile"].removesuffix(".icns"), "vyre")

    def test_candidates_have_names_of_their_own(self):
        self.exe.write_bytes(windows_program())
        version = package.version_of("src")
        source = package.ROOT / "app/src/settings.blood"
        text = source.read_text(encoding="utf-8")
        for name, middle in (("rc.1", "-rc.1"), ("rc.12", "-rc.12"), ("", "")):
            with patch.object(package, "ROOT", self.root):
                for system in ("src", "linux", "macos"):
                    (self.root / "app" / system).mkdir(parents=True, exist_ok=True)
                    (self.root / "app" / system / "package.blood").write_text(f'version: "{version}"', encoding="utf-8")
                (self.root / "app/src/settings.blood").write_text(re.sub('CANDIDATE: str = "[^"]*"', f'CANDIDATE: str = "{name}"', text), encoding="utf-8")
                self.assertEqual({package.release_of(system) for system in ("src", "linux", "macos")}, {version + middle})
                with patch.object(package, "documents", return_value={}):
                    self.assertEqual(package.bundle(self.exe, None, self.root).name, f"VYRE-{version}{middle}-windows-x64-developer.zip")
                    path = package.bundle_setup(self.exe, None, self.root)
            self.assertEqual(path.name, f"VYRE-{version}{middle}-windows-x64-developer-setup.exe")
            # The setup program reads three numbers and nothing else.
            self.assertEqual(self.read_setup(path.read_bytes())[0], "VYRE " + version)

    def test_macos_rights(self):
        """The app may only use what a page can ask for, and every such thing has a reason that macOS shows."""
        folder = package.ROOT / "app/macos"
        rights = plistlib.loads((folder / "entitlements.plist").read_bytes())
        info = plistlib.loads((folder / "Info.plist").read_bytes())
        reasons = {"com.apple.security.device.camera": "NSCameraUsageDescription",
                   "com.apple.security.device.audio-input": "NSMicrophoneUsageDescription",
                   "com.apple.security.personal-information.location": "NSLocationWhenInUseUsageDescription"}
        self.assertEqual(rights, dict.fromkeys(reasons, True))
        self.assertLessEqual(set(reasons.values()), info.keys())
        self.assertIs(info["LSFileQuarantineEnabled"], True)
        # macOS reads this file in a simpler way than other lists, and a comment in it can be too much.
        self.assertNotIn(b"<!--", (folder / "entitlements.plist").read_bytes())

    def test_macos_signature(self):
        rights = (package.ROOT / "app/macos/entitlements.plist").read_bytes()
        hard, plain = "CodeDirectory v=20500 flags=0x10002(adhoc,runtime) hashes=9", "CodeDirectory v=20400 flags=0x2(adhoc) hashes=9"
        for flags, given, good in ((hard, rights, True), (plain, rights, False), (hard, b"", False), (hard, plistlib.dumps({}), False)):
            calls = []

            def run(command, **_):
                calls.append([str(part) for part in command])
                return subprocess.CompletedProcess(command, 0, given, flags)
            with self.subTest(flags=flags, given=given), patch.object(ci.subprocess, "run", run):
                with contextlib.nullcontext() if good else self.assertRaises(SystemExit):
                    ci.sign_macos(self.root / "VYRE.app")
            self.assertEqual(calls[0][:4], ["codesign", "--force", "--options", "runtime"])
            self.assertIn("--entitlements", calls[0])

    def test_desktop_file(self):
        text = (package.ROOT / "app/linux/vyre.desktop").read_text(encoding="utf-8")
        entry = configparser.RawConfigParser(strict=True)
        entry.optionxform = str
        entry.read_string(text)
        main = entry["Desktop Entry"]
        self.assertEqual((main["Exec"], main["Icon"], main["Type"]), ("vyre %U", "vyre", "Application"))
        for action in main["Actions"].strip(";").split(";"):
            self.assertIn("Name", entry["Desktop Action " + action])

    # --------------------------------------------------------- Reports from the build
    def report(self, text, code, pictures=None):
        """What ci_report.py tells GitHub about a command that says `text`."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            notes = ci_report.Annotations()
            ci_report.explain(notes, text.split("\n"), code)
            if pictures:
                ci_report.send_pictures(notes, pictures)
        found = re.findall(r"^::(\w+) title=([^:]*)::(.*)$", out.getvalue(), re.M)
        self.assertTrue(all(len(m) <= 4096 for _, _, m in found))
        self.assertTrue(all(sum(k == kind for k, _, _ in found) <= 10 for kind in ("error", "warning", "notice")))
        return [(kind, title, m.replace("%0A", "\n").replace("%0D", "\r").replace("%25", "%")) for kind, title, m in found]

    def test_report_of_a_failure(self):
        found = self.report("ok   one\nFEL  two  100%\n     * awake\nok   three\n=== crash: signal SIGSEGV\n#0 main\n=== end\n1 ok", 1)
        self.assertEqual(found[0], ("error", "Crash", "=== crash: signal SIGSEGV\n#0 main"))
        self.assertEqual(found[1], ("error", "Failed checks (1)", "FEL  two  100%\n     * awake"))
        self.assertIn("exit code 1", found[2][1])
        self.assertEqual(found[-1][:2], ("notice", "Passed checks (2)"))

    def test_report_of_a_compiler(self):
        text = "\n".join(["Compiling"] * 90 + ["[load] rejected unbound_name: foo (main.blood) at main.blood:5:8", " --> main.blood:5:8", "  let x=foo", ""] + ["x" * 700] * 70)
        found = self.report(text, 2)
        self.assertTrue(found[0][2].startswith("[load] rejected"))
        self.assertIn("let x=foo", found[0][2])
        self.assertEqual(self.report("all is well", 0), [])

    def test_report_with_pictures(self):
        folder = self.root / "pictures"
        folder.mkdir()
        rows = [bytes((x * y // 7) % 256 for x in range(500) for _ in range(3)) for y in range(400)]
        for name in ("01-start", "02-FEL-menu"):
            (folder / (name + ".png")).write_bytes(ci_report.write_png(500, 400, rows, 16))
        sent = self.report("ok   one", 0, folder)
        found = [m for m in sent if m[1].startswith("picture")]
        self.assertTrue(found[0][1].startswith("picture 02-FEL-menu 1/"))
        data = base64.b64decode("".join(m for _, title, m in found if "02-FEL-menu" in title))
        wide, high, _ = ci_report.read_png(data)
        self.assertEqual((wide, high), (500, 400))
        self.assertEqual(self.report("", 0, folder), [])

    def test_report_keeps_the_exit_code(self):
        for code in (0, 3):
            done = subprocess.run([sys.executable, package.ROOT / "tools/ci_report.py", "--", sys.executable, "-c", f"print('hej'); raise SystemExit({code})"],
                                  capture_output=True, text=True, env={**os.environ, "GITHUB_ACTIONS": ""})
            self.assertEqual((done.returncode, done.stdout.strip()), (code, "hej"))


class Workflow(unittest.TestCase):
    def test_only_the_statement_job_may_write(self):
        text = (package.ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        for use in re.findall(r"uses: (\S+)", text):
            self.assertRegex(use, r"^[\w-]+/[\w-]+@[0-9a-f]{40}$")
        rest, attest = text.split("\n  attest:\n")
        self.assertNotRegex(rest, r"(?m)^\s+[\w-]+: write$|write-all")
        self.assertEqual(sorted(re.findall(r"([\w-]+): write", attest)), ["attestations", "id-token"])
        self.assertNotIn("checkout", attest)
        self.assertIn("github.event_name == 'push' && github.ref == 'refs/heads/main'", attest)


if __name__ == "__main__":
    unittest.main()
