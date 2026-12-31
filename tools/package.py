"""Package the host from a clean build or an extracted GitHub Actions artifact."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "tools/cf-auth-pass.lock"
PREFIX = "VYRE/tillagg/cf-auth-pass/"
BLOOD_NOTICES = ("Blood-LICENSE", "Blood-THIRD-PARTY-NOTICES.md", "Blood-UNICODE-LICENSE.txt")
# ZIP cannot store an earlier day than this, so the other archives use it too.
DAY = 315532800
APP_FILES = {"Contents/Info.plist": 0o644, "Contents/MacOS/VYRE": 0o755, "Contents/Resources/vyre.icns": 0o644,
             "Contents/_CodeSignature/CodeResources": 0o644}


def extension_files(folder):
    files = {}
    if not folder.is_dir() or ROOT in folder.resolve().parents or folder.resolve() == ROOT:
        raise ValueError("Select the external extension/dist/chrome folder")
    for path in folder.rglob("*"):
        rel = path.relative_to(folder).as_posix()
        if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Extension links are forbidden")
        if path.is_dir():
            if rel not in ("assets", "icons", "wasm", "_locales", "_locales/sv", "_locales/en"):
                raise ValueError(f"Unreviewed directory: {rel}")
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_/-]+\.(js|css|html|json|wasm|png)", rel):
            raise ValueError(f"Unexpected extension file: {rel}")
        if path.stat().st_size > 16 * 1024 * 1024 or len(files) >= 100:
            raise ValueError("Unexpected extension size")
        data = path.read_bytes()
        if any(marker in data for marker in (b"sourceMappingURL", b"sourcesContent", b"PRIVATE KEY-----")):
            raise ValueError("Source map or private material in extension")
        files[rel] = data
    manifest = json.loads(files["manifest.json"])
    if manifest["manifest_version"] != 3 or manifest["name"] != "CF-AUTH-PASS":
        raise ValueError("Expected the CF-AUTH-PASS Manifest V3 distribution")
    for name in (manifest["background"]["service_worker"], manifest["action"]["default_popup"], "content.js"):
        if name not in files:
            raise ValueError("Incomplete Chrome distribution")
    return files


def fingerprint(files):
    version = json.loads(files["manifest.json"])["version"]
    lines = "".join(hashlib.sha256(data).hexdigest() + "  " + name + "\n"
                    for name, data in sorted(files.items()))
    return version + " " + hashlib.sha256(lines.encode()).hexdigest()


def write_member(archive, name, data):
    # A rebuild with the same files should not depend on checkout or packaging times.
    entry = zipfile.ZipInfo(name)
    entry.create_system = 0
    entry.external_attr = 0x20
    archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)


def version_of(system):
    text = (ROOT / "app" / system / "package.blood").read_text(encoding="utf-8")
    return re.search(r'version:\s*"(\d+\.\d+\.\d+)"', text)[1]


def documents(guide, notices):
    """What goes with the program on every system: the terms, the notices and a short guide."""
    files = {Path(entry).name: (ROOT / entry).read_text(encoding="utf-8").encode() for entry in ("LICENSE", "NOTICE.md", guide)}
    for entry in notices:
        files["notices/" + entry] = (ROOT / "app/vendor" / entry).read_bytes()
    return files


def finish(name, note):
    digest = hashlib.sha256(name.read_bytes()).hexdigest()
    name.with_name(name.name + ".sha256").write_text(f"{digest}  {name.name}\n", encoding="ascii")
    print(f"{name.name}  {digest}  {note}")
    return name


def bundle(exe, extension, out):
    if not exe.is_file() or exe.read_bytes()[:2] != b"MZ":
        raise ValueError("Expected a built VYRE.exe")
    version = version_of("src")
    files = {}
    if extension is not None:
        files = extension_files(extension)
        if fingerprint(files) != PIN.read_text(encoding="ascii").strip():
            raise ValueError("CF Auth Pass differs from the reviewed build")
    edition = "" if files else "-developer"
    out.mkdir(parents=True, exist_ok=True)
    name = out / f"VYRE-{version}-windows-x64{edition}.zip"
    with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
        write_member(z, "VYRE/VYRE.exe", exe.read_bytes())
        for rel, data in documents("docs/QUICKSTART.md", (*BLOOD_NOTICES, "WebView2-LICENSE.txt", "WebView2-NOTICE.txt")).items():
            write_member(z, "VYRE/" + rel, data)
        for rel, data in sorted(files.items()):
            write_member(z, PREFIX + rel, data)
    with zipfile.ZipFile(name) as z:
        entries = {s[len(PREFIX):]: z.read(s) for s in z.namelist() if s.startswith(PREFIX)}
        if entries != files or z.testzip() is not None:
            raise ValueError("ZIP verification failed")
    return finish(name, f"extension files: {len(files)}")


def icon_picture(ico):
    """The largest PNG picture in an icon file."""
    data = ico.read_bytes()
    entries = [struct.unpack_from("<II", data, 6 + 16 * i + 8) for i in range(struct.unpack_from("<H", data, 4)[0])]
    size, start = max(entries)
    if data[start:start + 4] != b"\x89PNG":
        raise ValueError("Expected PNG pictures in the icon")
    return data[start:start + size]


def bundle_linux(program, out):
    data = program.read_bytes() if program.is_file() else b""
    machine = struct.unpack_from("<H", data, 18)[0] if data[:5] == b"\x7fELF\x02" else 0
    if machine not in (0x3e, 0xb7):
        raise ValueError("Expected a built Linux program for x64 or ARM64")
    files = {"vyre": data, **{name: (ROOT / "app/linux" / name).read_text(encoding="utf-8").encode() for name in ("vyre.desktop", "vyre.apparmor", "install.sh")},
             "vyre.png": icon_picture(ROOT / "app/assets/vyre.ico"), **documents("docs/QUICKSTART-LINUX.md", BLOOD_NOTICES)}
    out.mkdir(parents=True, exist_ok=True)
    name = out / f"VYRE-{version_of('linux')}-linux-{'x64' if machine == 0x3e else 'arm64'}.tar.gz"
    with name.open("wb") as file, gzip.GzipFile("", "wb", 9, file, DAY) as packed, \
            tarfile.open(fileobj=packed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for rel, content in sorted(files.items()):
            entry = tarfile.TarInfo("VYRE/" + rel)
            entry.size, entry.mtime, entry.mode = len(content), DAY, 0o755 if rel in ("vyre", "install.sh") else 0o644
            archive.addfile(entry, io.BytesIO(content))
    with tarfile.open(name) as archive:
        if {m.name: archive.extractfile(m).read() for m in archive} != {"VYRE/" + rel: content for rel, content in files.items()}:
            raise ValueError("Archive verification failed")
    return finish(name, f"files: {len(files)}")


def ditto(folder, name):
    # The times in a ZIP are local, and the zone must not show.
    subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--noqtn", "--noacl", "--keepParent", folder, name],
                   check=True, env={**os.environ, "TZ": "UTC"})


def app_files(app):
    files = {}
    for path in app.rglob("*"):
        rel = path.relative_to(app).as_posix()
        if path.is_symlink():
            raise ValueError("Links in the app are forbidden")
        if path.is_file():
            if rel not in APP_FILES:
                raise ValueError(f"Unexpected file in the app: {rel}")
            files[rel] = path.read_bytes()
    missing = APP_FILES.keys() - files.keys()
    if missing:
        raise ValueError("Missing in the app: " + ", ".join(sorted(missing)))
    if files["Contents/MacOS/VYRE"][:8] != b"\xcf\xfa\xed\xfe\x0c\0\0\x01":
        raise ValueError("Expected a built macOS program for Apple silicon")
    return files


def bundle_macos(app, out, pack=ditto):
    files = {"VYRE.app/" + rel: data for rel, data in app_files(app).items()}
    files.update(documents("docs/QUICKSTART-MACOS.md", BLOOD_NOTICES))
    out.mkdir(parents=True, exist_ok=True)
    name = out / f"VYRE-{version_of('macos')}-macos-arm64.zip"
    name.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="vyre-") as work:
        top = Path(work) / "VYRE"
        for rel, data in sorted(files.items()):
            path = top / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(APP_FILES.get(rel.removeprefix("VYRE.app/"), 0o644))
        for path in (*top.rglob("*"), top):
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (DAY, DAY))
        if shutil.which("codesign"):
            subprocess.run(["codesign", "--verify", "--strict", top / "VYRE.app"], check=True)
        pack(top, name)
    with zipfile.ZipFile(name) as z:
        packed = {i.filename: i for i in z.infolist() if not i.is_dir()}
        if {n: z.read(n) for n in packed} != {"VYRE/" + rel: data for rel, data in files.items()} or z.testzip() is not None:
            raise ValueError("ZIP verification failed")
        if not packed["VYRE/VYRE.app/Contents/MacOS/VYRE"].external_attr >> 16 & 0o111:
            raise ValueError("The program in the ZIP cannot be started")
    return finish(name, f"files: {len(files)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--developer", action="store_true", help="Produce an unbundled CI snapshot")
    mode.add_argument("--extension", type=Path, help="Reviewed extension/dist/chrome folder outside this repo")
    mode.add_argument("--linux", type=Path, metavar="PROGRAM", help="Pack a built Linux program")
    mode.add_argument("--macos", type=Path, metavar="APP", help="Pack a built VYRE.app on a Mac")
    mode.add_argument("--fingerprint", type=Path, help="Inspect a new distribution without approving it")
    parser.add_argument("--exe", type=Path, default=ROOT / "build/windows-x64/VYRE.exe")
    parser.add_argument("--out", type=Path, default=ROOT / "build/packages")
    args = parser.parse_args()
    if args.fingerprint:
        print(fingerprint(extension_files(args.fingerprint)))
    elif args.linux:
        bundle_linux(args.linux, args.out)
    elif args.macos:
        bundle_macos(args.macos, args.out)
    else:
        bundle(args.exe, args.extension, args.out)
