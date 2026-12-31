"""Exercise release boundaries with synthetic files and no CF Auth Pass access."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import package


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
            self.assertNotIn(p.suffix, (".wasm", ".map", ".ts", ".tsx", ".js", ".zip", ".exe", ".pfx"), name)

    def test_developer_ignores_adjacent_extension(self):
        (self.root / "tillagg").mkdir()
        (self.root / "tillagg" / "secret.txt").write_text("private")
        with zipfile.ZipFile(package.bundle(self.exe, None, self.root)) as z:
            self.assertFalse(any("tillagg/" in n for n in z.namelist()))
            self.assertIn("VYRE/LICENSE", z.namelist())

    def test_same_bytes_after_executable_timestamp_changes(self):
        import os
        first = package.bundle(self.exe, None, self.root).read_bytes()
        os.utime(self.exe, (1700000000, 1700000000))
        second = package.bundle(self.exe, None, self.root).read_bytes()
        self.assertEqual(first, second)

    def test_only_exact_reviewed_bytes(self):
        pin = self.root / "pin"
        pin.write_text(package.fingerprint(package.extension_files(self.dist)))
        with patch.object(package, "PIN", pin):
            with zipfile.ZipFile(package.bundle(self.exe, self.dist, self.root)) as z:
                self.assertEqual(z.read(package.PREFIX + "content.js"), b"fixture")
            (self.dist / "worker.js").write_text("changed")
            with self.assertRaises(ValueError):
                package.bundle(self.exe, self.dist, self.root)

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


if __name__ == "__main__":
    unittest.main()
