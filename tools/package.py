"""Package the host from a clean build or an extracted GitHub Actions artifact."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "tools/cf-auth-pass.lock"
PREFIX = "VYRE/tillagg/cf-auth-pass/"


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


def bundle(exe, extension, out):
    if not exe.is_file() or exe.read_bytes()[:2] != b"MZ":
        raise ValueError("Expected a built VYRE.exe")
    version = re.search(r'version:\s*"(\d+\.\d+\.\d+)"', (ROOT / "app/src/package.blood").read_text(encoding="utf-8"))[1]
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
        for entry in ("LICENSE", "NOTICE.md", "docs/QUICKSTART.md"):
            write_member(z, "VYRE/" + Path(entry).name, (ROOT / entry).read_text(encoding="utf-8").encode())
        for entry in ("Blood-LICENSE", "Blood-THIRD-PARTY-NOTICES.md", "Blood-UNICODE-LICENSE.txt",
                      "WebView2-LICENSE.txt", "WebView2-NOTICE.txt"):
            write_member(z, "VYRE/notices/" + entry, (ROOT / "app/vendor" / entry).read_bytes())
        for rel, data in sorted(files.items()):
            write_member(z, PREFIX + rel, data)
    with zipfile.ZipFile(name) as z:
        entries = {s[len(PREFIX):]: z.read(s) for s in z.namelist() if s.startswith(PREFIX)}
        if entries != files or z.testzip() is not None:
            raise ValueError("ZIP verification failed")
    digest = hashlib.sha256(name.read_bytes()).hexdigest()
    name.with_suffix(".zip.sha256").write_text(f"{digest}  {name.name}\n", encoding="ascii")
    print(f"{name.name}  {digest}  extension files: {len(files)}")
    return name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--developer", action="store_true", help="Produce an unbundled CI snapshot")
    mode.add_argument("--extension", type=Path, help="Reviewed extension/dist/chrome folder outside this repo")
    mode.add_argument("--fingerprint", type=Path, help="Inspect a new distribution without approving it")
    parser.add_argument("--exe", type=Path, default=ROOT / "build/windows-x64/VYRE.exe")
    parser.add_argument("--out", type=Path, default=ROOT / "build/packages")
    args = parser.parse_args()
    if args.fingerprint:
        print(fingerprint(extension_files(args.fingerprint)))
    else:
        bundle(args.exe, args.extension, args.out)
