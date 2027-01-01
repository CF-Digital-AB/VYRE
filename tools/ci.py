"""Build the browser for this system, or compile and test VYRE's portable Blood modules."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
BLOOD = "0.0.25"
TARGETS = {
    ("Windows", "amd64"): ("windows-x86_64.zip", "5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914"),
    ("Linux", "x86_64"): ("linux-x86_64.tar.gz", "0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84"),
    ("Linux", "aarch64"): ("linux-arm64.tar.gz", "68a0dd09f4386ee8a39c4120857e015fc94afa1830ca98341bb7a0fb294b2249"),
    ("Darwin", "arm64"): ("macos-arm64.tar.gz", "d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566"),
}
SDK = "1.0.4402.50"
NUGET = f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{SDK}/microsoft.web.webview2.{SDK}.nupkg"
SDK_HASH = "ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b"
CORE = ("address", "folders", "past", "plugin", "policy", "settings", "shield", "store", "suffixes", "words")
WINDOWS_ONLY = ("native", "bridge", "web", "ink", "window", "disk", "extras", "package", "bundle", "bundle_tests", "default", "setup")
PLACES = {("Linux", "x86_64"): "linux-x64", ("Linux", "aarch64"): "linux-arm64", ("Darwin", "arm64"): "macos-arm64"}


def fetch(url, expected, path):
    with urllib.request.urlopen(url, timeout=90) as response, path.open("xb") as out:
        shutil.copyfileobj(response, out)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise SystemExit(f"SHA-256 mismatch for {url}")
    return path


def toolchain(temp):
    target, digest = TARGETS[platform.system(), platform.machine().lower()]
    name = f"blood-{BLOOD}-{target}"
    url = f"https://github.com/anomalyco/blood/releases/download/v{BLOOD}/{name}"
    archive = fetch(url, digest, temp / name)
    dest = temp / "compiler"
    dest.mkdir()
    subprocess.run(["tar", "-xf", archive, "-C", dest], check=True)
    return dest / "bin/blood.exe" if os.name == "nt" else dest / "blood"


def stage_core(path):
    for name in CORE:
        for suffix in (".blood", "_tests.blood"):
            shutil.copyfile(APP / "src" / (name + suffix), path / (name + suffix))
    (path / "package.blood").write_text('Package { name: "vyre", version: "0.10.0" }\n', encoding="utf-8")


def stage_windows(path):
    if platform.system() != "Windows" or platform.machine().lower() != "amd64":
        raise SystemExit("The Win32 host requires Windows x64. Use the core target here.")
    for src in (APP / "src").glob("*.blood"):
        shutil.copyfile(src, path / src.name)
    vendor = path / "vendor"
    vendor.mkdir()
    with zipfile.ZipFile(fetch(NUGET, SDK_HASH, path / "sdk.zip")) as sdk:
        (vendor / "WebView2LoaderStatic.lib").write_bytes(sdk.read("build/native/x64/WebView2LoaderStatic.lib"))
    kits = Path(os.environ["ProgramFiles(x86)"]) / "Windows Kits/10/bin"
    rc = max(kits.glob("10.*/x64/rc.exe"), key=lambda p: tuple(map(int, p.parents[1].name.split("."))))
    os.environ["PATH"] = str(Path(os.environ["ProgramFiles"]) / "LLVM/bin") + os.pathsep + os.environ["PATH"]
    subprocess.run([rc, "/nologo", "/fo", vendor / "VyreResources.lib", "vyre.rc"], cwd=APP / "assets", check=True)
    return rc.with_name("mt.exe")


def finish_windows(program):
    """Lets the program load only the libraries of Windows itself, and checks that it needs no others.

    A setup program is often started in a folder with downloads, where anybody may have placed a file with the name
    of a library. Blood has no way to give the linker /DEPENDENTLOADFLAG:0x800, so its number is written here.
    """
    data = bytearray(program.read_bytes())
    pe = struct.unpack_from("<I", data, 60)[0]
    count, size = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    parts = [struct.unpack_from("<IIII", data, pe + 24 + size + 40 * i + 8) for i in range(count)]

    def place(address):
        return next(address - start + raw for _, start, length, raw in parts if start <= address < start + length)

    def directory(number):
        return place(struct.unpack_from("<I", data, pe + 24 + 112 + 8 * number)[0])
    at, needed = directory(1), []
    while name := struct.unpack_from("<I", data, at + 12)[0]:
        needed.append(data[place(name):].split(b"\0", 1)[0].decode("ascii").lower())
        at += 20
    if wrong := [n for n in needed if n.startswith(("vcruntime", "msvcp"))]:
        raise SystemExit("Windows does not come with " + ", ".join(wrong))
    config = directory(10)
    if struct.unpack_from("<I", data, config)[0] < 80:
        raise SystemExit("The program has no place for its load flags")
    struct.pack_into("<H", data, config + 78, 0x800)
    program.write_bytes(data)


def stage_unix(path, system):
    wanted = {"linux": "Linux", "macos": "Darwin"}[system]
    if (platform.system(), platform.machine().lower()) not in PLACES or platform.system() != wanted:
        raise SystemExit({"linux": "The Linux browser requires Linux on x64 or ARM64.",
                          "macos": "The macOS browser requires a Mac with Apple silicon."}[system]
                         + " Use the core target here.")
    if system == "linux" and shutil.which("pkg-config") and subprocess.run(["pkg-config", "--exists", "webkit2gtk-4.1"]).returncode:
        raise SystemExit("WebKitGTK is missing. Install libwebkit2gtk-4.1-dev, or webkit2gtk4.1-devel on Fedora.")
    for src in (APP / "src").glob("*.blood"):
        if src.stem not in WINDOWS_ONLY:
            shutil.copyfile(src, path / src.name)
    for folder in ("unix", system):
        for src in (APP / folder).glob("*.blood"):
            # Everything is one namespace, so a second file with the same name would hide the first.
            if (path / src.name).exists():
                raise SystemExit(f"Two source files are called {src.name}")
            shutil.copyfile(src, path / src.name)


def fresh(path):
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()
    return path


def finish_linux(built, output):
    # The names of the functions are kept in a file of their own. gdb finds it when it lies next to the program.
    names, program = fresh(output / "vyre.debug"), fresh(output / "vyre")
    subprocess.run(["objcopy", "--only-keep-debug", built, names], check=True)
    subprocess.run(["objcopy", "--strip-all", built, program], check=True)
    subprocess.run(["objcopy", f"--add-gnu-debuglink={names.name}", program.name], cwd=output, check=True)
    program.chmod(0o755)
    return program


def icon_pictures(ico):
    """The PNG pictures in an icon file, by width."""
    data = ico.read_bytes()
    out = {}
    for i in range(struct.unpack_from("<H", data, 4)[0]):
        size, start = struct.unpack_from("<II", data, 6 + 16 * i + 8)
        picture = data[start:start + size]
        if not picture.startswith(b"\x89PNG"):
            raise SystemExit("vyre.ico has to be saved with PNG pictures")
        out[struct.unpack_from(">I", picture, 16)[0]] = picture
    return out


def make_icns(temp, out):
    folder = temp / "vyre.iconset"
    folder.mkdir()
    pictures = icon_pictures(APP / "assets/vyre.ico")
    for size in (16, 32, 128, 256, 512):
        for scale, mark in ((1, ""), (2, "@2x")):
            to, wide = folder / f"icon_{size}x{size}{mark}.png", size * scale
            to.write_bytes(pictures[min(wide, 256)])
            if wide > 256:
                subprocess.run(["sips", "-z", str(wide), str(wide), to, "--out", to], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["iconutil", "-c", "icns", folder, "-o", out], check=True)


def finish_macos(built, output, temp):
    app = fresh(output / "VYRE.app")
    program = app / "Contents/MacOS/VYRE"
    program.parent.mkdir(parents=True)
    (app / "Contents/Resources").mkdir()
    shutil.copyfile(APP / "macos/Info.plist", app / "Contents/Info.plist")
    make_icns(temp, app / "Contents/Resources/vyre.icns")
    shutil.copyfile(built, program)
    program.chmod(0o755)
    names = built.with_name(built.name + ".dSYM")
    if names.is_dir():
        shutil.copytree(names, fresh(output / "VYRE.dSYM"))
        subprocess.run(["strip", "-S", "-x", program], check=True)
    sign_macos(app)
    return app


def sign_macos(app):
    """An own signature, since Apple silicon runs nothing that is unsigned.

    The hardened runtime keeps other programs from putting their code into VYRE and using the camera, the microphone or
    the place that the user has given it. VYRE itself only gets what the entitlements list.
    """
    rights = APP / "macos/entitlements.plist"
    subprocess.run(["codesign", "--force", "--options", "runtime", "--entitlements", rights, "-s", "-", app], check=True)
    subprocess.run(["codesign", "--verify", "--strict", app], check=True)
    told = subprocess.run(["codesign", "-d", "-v", app], check=True, stderr=subprocess.PIPE, text=True).stderr
    given = subprocess.run(["codesign", "-d", "--entitlements", "-", "--xml", app], check=True, stdout=subprocess.PIPE).stdout
    if not re.search(r"flags=\w+\([\w,-]*\bruntime\b", told):
        raise SystemExit("The app did not get the hardened runtime:\n" + told)
    if not given or plistlib.loads(given) != plistlib.loads(rights.read_bytes()):
        raise SystemExit("The app did not get the entitlements in " + rights.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("core", "windows", "linux", "macos", "android"))
    parser.add_argument("--bootstrap", action="store_true", help="Download and verify a temporary Blood toolchain")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="vyre-") as work:
        temp = Path(work)
        compiler = toolchain(temp) if args.bootstrap else "blood"
        info = subprocess.check_output([compiler, "--version"], text=True).strip()
        print(info, flush=True)
        if not info.startswith(f"blood {BLOOD} "):
            raise SystemExit(f"Expected Blood {BLOOD}")
        if args.target == "android":
            import android
            android.settings()
            print(android.build(compiler))
            return
        path = temp / "project"
        path.mkdir()
        if args.target == "core":
            stage_core(path)
        elif args.target == "windows":
            mt = stage_windows(path)
        else:
            stage_unix(path, args.target)
        subprocess.run([compiler, "check", "--all-errors"], cwd=path, check=True)
        subprocess.run([compiler, "test"], cwd=path, check=True)
        if args.target == "windows":
            subprocess.run([compiler, "build", "--release", "--opt", "z", "--lto", "full", "-o", "VYRE.exe"],
                           cwd=path, check=True)
            subprocess.run([mt, "-nologo", "-manifest", APP / "assets/vyre.manifest", "-outputresource:VYRE.exe;1"],
                           cwd=path, check=True)
            finish_windows(path / "VYRE.exe")
            output = ROOT / "build" / "windows-x64"
            output.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path / "VYRE.exe", output / "VYRE.exe")
            print(output / "VYRE.exe")
        elif args.target != "core":
            built = path / ("VYRE" if args.target == "macos" else "vyre")
            subprocess.run([compiler, "build", "--release", "--opt", "z", "--lto", "full", "--symbols", "-o", built.name],
                           cwd=path, check=True)
            output = ROOT / "build" / PLACES[platform.system(), platform.machine().lower()]
            output.mkdir(parents=True, exist_ok=True)
            print(finish_macos(built, output, temp) if args.target == "macos" else finish_linux(built, output))


if __name__ == "__main__":
    main()
