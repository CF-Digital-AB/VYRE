"""Build VYRE for Android without Gradle.

    python tools/android.py                 the APK that is released, not signed, and two for the tests: a signed
                                            copy, and one with the same code that tools/android_test.py can steer
    python tools/android.py --name <word>   a quick build of your own: se.cfdigital.vyre.<word>, signed
                                            with a throwaway key, installed beside the real one

Folders and programs are taken from build/local.properties, with one NAME=value a line, or else from the environment:
JAVA_HOME, ANDROID_HOME, ANDROID_NDK_HOME, BLOOD (the compiler), BLOOD_CACHE_DIR, VYRE_OUT (the APK goes to <word>/apk in it, which is emptied first),
VYRE_TMP (for work, on a disk that Blood can link on) and VYRE_AAR (a folder with the AAR, so that nothing is fetched).
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

import android_check
import ci
import package

APP = ci.APP / "android"
WIN = os.name == "nt"
BUILD_TOOLS, PLATFORM, LOWEST, TARGET = "36.0.0", "android-36", android_check.LOWEST, android_check.TARGET
DAY = (1980, 1, 1, 0, 0, 0)
AAR = "webkit-1.18.0.aar"
AAR_URL = f"https://dl.google.com/dl/android/maven2/androidx/webkit/webkit/1.18.0/{AAR}"
AAR_HASH = "f15a0bd7d51f4bb8dffdd3a2cf5829f9a7de9ad4ba2682fa85d619032050581f"
UNIX = ("raw", "disk")
# Android's own places show these before VYRE runs. The texts are those of words.blood.
STRINGS = {"new_tab": "Ny flik", "new_private": "Ny privat flik", "search_in": "Sök i VYRE"}
FOLDERS = {"values": 1, "values-sv": 0, "values-b+zh+Hans": 2, "values-in": 3}
# An APK has no folder beside it, so the terms are a file in it. Settings shows it.
LICENCES = """VYRE is free software under the Mozilla Public License 2.0. The source code is at
https://github.com/CF-Digital-AB/VYRE

VYRE for Android also has parts of these projects in it:

Blood, the language that VYRE is written in: the MIT License and the notices below
androidx.webkit by the Android Open Source Project: the Apache License 2.0
Public Suffix List: the Mozilla Public License 2.0

All the terms follow in full."""


def settings():
    """What build/local.properties says goes before the environment."""
    path = ci.ROOT / "build/local.properties"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        key, sep, value = line.partition("=")
        if sep and not key.startswith("#"):
            os.environ[key.strip()] = value.strip()


def run(*command, **more):
    code = subprocess.run([str(c) for c in command], **more).returncode
    if code:
        raise SystemExit(f"{Path(command[0]).name} {command[1]} ended with {code}")


def tool(name):
    return Path(os.environ["ANDROID_HOME"]) / "build-tools" / BUILD_TOOLS / (name + (".exe" if WIN else ""))


def platform(name):
    return Path(os.environ["ANDROID_HOME"]) / "platforms" / PLATFORM / name


def java(name):
    return Path(os.environ.get("JAVA_HOME_21_X64") or os.environ["JAVA_HOME"]) / "bin" / name


def words():
    text = (ci.APP / "src/words.blood").read_text(encoding="utf-8")
    lines = re.search(r'const WORDS: str = r#"(.*?)"#', text, re.S)[1].splitlines()
    return {line.split("|")[0]: line.split("|") for line in lines}


# --------------------------------------------------------------- Blood
def stage(path):
    """One flat project: the shared modules, the files of Linux that only need libc, and Android's own."""
    path.mkdir(parents=True)
    ci.stage_core(path)
    for src in [*(ci.APP / "unix" / (name + ".blood") for name in UNIX), *sorted(APP.glob("*.blood"))]:
        if src.name != "package.blood" and (path / src.name).exists():
            raise SystemExit(f"Two source files are called {src.name}")
        shutil.copyfile(src, path / src.name)


def library(compiler, path, out, quick):
    """libvyre.so without its symbols, and beside it the one with them."""
    how = ("--opt", "0", "--lto", "off") if quick else ("--opt", "z", "--lto", "full")
    full = path / "libvyre.so"
    run(compiler, "build", "vyre", "--cdylib", "--target", "android-arm64", "--release", "--symbols", *how, "-o", full, cwd=path)
    strip = next((Path(os.environ["ANDROID_NDK_HOME"]) / "toolchains/llvm/prebuilt").glob("*/bin/llvm-strip*"))
    so, names = out / "libvyre.so", out / "libvyre.so.debug"
    run(strip, "--strip-unneeded", "-o", so, full)
    # The linker's number for a build also depends on the folder it was made in. This one only depends on what is in the library.
    mark = struct.pack("<III4s", 4, 20, 3, b"GNU\0")
    data, whole = so.read_bytes(), full.read_bytes()
    if data.count(mark) != 1 or whole.count(mark) != 1:
        raise SystemExit("Expected one build number in the library")
    at = data.index(mark) + len(mark)
    old, new = data[at:at + 20], hashlib.sha1(data[:at] + data[at + 20:]).digest()
    so.write_bytes(data[:at] + new + data[at + 20:])
    names.write_bytes(whole.replace(mark + old, mark + new))
    return so


# --------------------------------------------------------------- Resources
def resources(out, name):
    res = out / "res"
    shutil.copytree(APP / "res", res)
    table = words()
    for folder, column in FOLDERS.items():
        (res / folder).mkdir(exist_ok=True)
        rows = [f'<string name="{key}">{table[text][column]}</string>' for key, text in STRINGS.items()]
        if folder == "values":
            rows.append(f'<string name="app_name" translatable="false">VYRE{" " + name if name else ""}</string>')
        (res / folder / "strings.xml").write_text("<resources>\n" + "\n".join(rows) + "\n</resources>\n", encoding="utf-8")
    for line in (APP / "icons.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        icon, kind, path = line.split(" ", 2)
        paint = 'android:fillColor="#000"' if kind == "F" else ('android:strokeColor="#000" android:strokeWidth="1.8" '
                                                               'android:strokeLineCap="round" android:strokeLineJoin="round"')
        (res / f"drawable/i_{icon}.xml").write_text(
            '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" '
            f'android:viewportWidth="24" android:viewportHeight="24"><path {paint} android:pathData="{path}"/></vector>\n', encoding="utf-8")
    if name:
        cuts = res / "xml/shortcuts.xml"
        cuts.write_text(cuts.read_text(encoding="utf-8").replace('targetPackage="se.cfdigital.vyre"', f'targetPackage="se.cfdigital.vyre.{name}"'), encoding="utf-8")
    return res


def check_java(sources):
    """Texts live in words.blood and nowhere else. Every one in the first argument of say() has to be there."""
    known, bad = words(), []
    for path in sources:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"\bsay\(", text):
            at, depth = m.end(), 0
            while depth or text[at] not in ",)":
                depth += (text[at] == "(") - (text[at] == ")")
                at = text.index('"', at + 1) + 1 if text[at] == '"' else at + 1
            for key in re.findall(r'"([^"]*)"', text[m.end():at]):
                if key not in known:
                    bad.append(f'{path.name}:{text.count(chr(10), 0, m.start()) + 1}: "{key}" is not in words.blood')
    if bad:
        raise SystemExit("\n".join(bad))


def licences():
    files = ("NOTICE.md", "LICENSE", *("app/vendor/" + n for n in (*package.BLOOD_NOTICES, "AndroidX-Webkit-LICENSE.txt")))
    parts = [(Path(f).name, (ci.ROOT / f).read_text(encoding="utf-8").strip()) for f in files]
    return "\n\n\n".join((LICENCES, *(f"-------- {name} --------\n\n{text}" for name, text in parts))).encode() + b"\n"


def check_newer(dex):
    """Android 10 stops at a call that came later, and no test in CI runs there. So each one that is used stands in
    app/android/newer.txt, and whoever adds a line has seen that the call is behind a question about the version."""
    found = android_check.newer(android_check.Dex(dex), platform("data/api-versions.xml"))
    listed = {line for line in (APP / "newer.txt").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")}
    if found - listed:
        raise SystemExit(f"Newer than Android {LOWEST}. Read the code around each, then add it to app/android/newer.txt:\n" + "\n".join(sorted(found - listed)))
    if listed - found:
        raise SystemExit("No longer used, so take it away from app/android/newer.txt:\n" + "\n".join(sorted(listed - found)))


# --------------------------------------------------------------- The package
def from_aar(out):
    kept = Path(os.environ.get("VYRE_AAR") or out) / AAR
    if not kept.exists():
        ci.fetch(AAR_URL, AAR_HASH, kept)
    data = kept.read_bytes()
    if hashlib.sha256(data).hexdigest() != AAR_HASH:
        raise SystemExit(f"SHA-256 mismatch for {AAR}")
    (out / "webkit").mkdir()
    with zipfile.ZipFile(kept) as z:
        for part in ("classes.jar", "proguard.txt"):
            (out / "webkit" / part).write_bytes(z.read(part))
    return out / "webkit"


def write_zip(path, files):
    """The same bytes every time. Nothing is compressed: Android maps most of it straight from the file, the rest is
    small, and what a compressor gives differs between computers."""
    with zipfile.ZipFile(path, "w") as z:
        for name, data in sorted(files.items(), key=lambda f: (f[0] != "AndroidManifest.xml", f[0])):
            entry = zipfile.ZipInfo(name, DAY)
            entry.create_system, entry.external_attr = 0, 0
            z.writestr(entry, data)


def link(out, version, name):
    """The manifest and the resources, for one application id. Gives back the files of the APK so far."""
    folder = out / ("link-" + (name or "release"))
    folder.mkdir()
    big, small, fix = map(int, version.split("."))
    run(tool("aapt2"), "compile", "--dir", resources(folder, name), "-o", folder / "res.zip")
    run(tool("aapt2"), "link", "-I", platform("android.jar"), "--manifest", APP / "AndroidManifest.xml", "-o", folder / "base.apk", "--java", folder / "gen",
        "--proguard", folder / "aapt.pro", "--min-sdk-version", LOWEST, "--target-sdk-version", TARGET,
        "--version-code", big * 1_000_000 + small * 1_000 + fix, "--version-name", version,
        *(("--rename-manifest-package", f"se.cfdigital.vyre.{name}", "--debug-mode") if name else ()), folder / "res.zip")
    with zipfile.ZipFile(folder / "base.apk") as z:
        return folder, {n: z.read(n) for n in z.namelist()}


def dex(out, linked, quick):
    """All of the Java as one classes.dex."""
    jar, webkit = platform("android.jar"), from_aar(out)
    own = sorted((APP / "java").rglob("*.java"))
    check_java(own)
    (out / "classes").mkdir()
    run(java("javac"), "-encoding", "UTF-8", "--release", "17", "-g:source,lines", "-proc:none", "-Xlint:all,-classfile,-options,-serial,-this-escape",
        "-classpath", os.pathsep.join(map(str, (jar, webkit / "classes.jar"))), "-d", out / "classes",
        *own, *sorted((APP / "java-core").rglob("*.java")), *(linked / "gen").rglob("*.java"))
    with zipfile.ZipFile(out / "app.jar", "w") as z:
        for path in sorted((out / "classes").rglob("*.class")):
            z.writestr(zipfile.ZipInfo(path.relative_to(out / "classes").as_posix(), DAY), path.read_bytes())
    (out / "dex").mkdir()
    d8 = (java("java"), "-Xmx1g", "-cp", tool("aapt2").parent / "lib/d8.jar")
    ends = ("--min-api", LOWEST, "--lib", jar, "--output", out / "dex")
    if quick:
        run(*d8, "com.android.tools.r8.D8", "--debug", *ends, out / "app.jar", webkit / "classes.jar")
    else:
        run(*d8, "com.android.tools.r8.R8", "--release", *ends, "--pg-map-output", out / "mapping.txt", "--pg-conf", APP / "keep.pro",
            "--pg-conf", linked / "aapt.pro", "--pg-conf", webkit / "proguard.txt", out / "app.jar", webkit / "classes.jar")
    made = [p.name for p in (out / "dex").glob("*.dex")]
    if made != ["classes.dex"]:
        raise SystemExit(f"Unexpected dex files: {made}")
    return (out / "dex/classes.dex").read_bytes()


def test_java(out):
    """The Java that knows nothing of Android has tests that run here. Each is a class with a main that throws."""
    tests = sorted((APP / "java-test").rglob("*Test.java"))
    (out / "tests").mkdir()
    places = os.pathsep.join(map(str, (out / "classes", out / "tests", platform("android.jar"))))
    run(java("javac"), "-encoding", "UTF-8", "--release", "17", "-proc:none", "-classpath", places, "-d", out / "tests", *tests)
    for path in tests:
        run(java("java"), "-ea", "-Dfile.encoding=UTF-8", "-cp", places, path.relative_to(APP / "java-test").with_suffix("").as_posix().replace("/", "."))


def pack(out, files, code, apk):
    write_zip(out / "loose.apk", {**files, **code, "assets/licences.txt": licences()})
    run(tool("zipalign"), "-P", "16", "-f", "4", out / "loose.apk", apk)
    return apk


def sign(apk, key, out=None):
    """With a key that is made here and only good for tests. The real one is only used by tools/android_sign.py."""
    if not key.exists():
        key.parent.mkdir(parents=True, exist_ok=True)
        run(java("keytool"), "-genkeypair", "-keystore", key, "-storetype", "PKCS12", "-alias", "test", "-keyalg", "EC", "-groupname", "secp256r1",
            "-validity", "10000", "-storepass", "throwaway", "-dname", "CN=VYRE test", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run(java("java"), "-jar", tool("aapt2").parent / "lib/apksigner.jar", "sign", "--ks", key, "--ks-pass", "pass:throwaway", "--ks-key-alias", "test",
        "--v1-signing-enabled", "false", "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
        "--alignment-preserved", "true", "--min-sdk-version", LOWEST, "--in", apk, "--out", out or apk)


def build(compiler, name="", test=True):
    version = re.search(r'version:\s*"([^"]+)"', (APP / "package.blood").read_text(encoding="utf-8"))[1]
    home = ci.ROOT / "build/android"
    # Always the same place for the same name: Blood keeps what it has worked out for each folder.
    work = ci.fresh(Path(os.environ.get("VYRE_TMP") or home) / (name or "release") / "work")
    work.mkdir(parents=True)
    path = work / "blood"
    stage(path)
    run(compiler, "check", "--all-errors", cwd=path)
    if test:
        run(compiler, "test", cwd=path)
    so = library(compiler, path, work, bool(name))
    linked, files = link(work, version, name)
    code = {"classes.dex": dex(work, linked, bool(name)), "lib/arm64-v8a/libvyre.so": so.read_bytes()}
    if test:
        test_java(work)
    out = Path(os.environ.get("VYRE_OUT") or home) / (name or "release") / "apk"
    if name:
        made = [pack(work, files, code, work / f"vyre-{name}.apk")]
        sign(made[0], out.parents[1] / "test.p12")
    else:
        made = [work / f"VYRE-{version}-android-arm64-{kind}.apk" for kind in ("unsigned", "test", "steered")]
        android_check.check(pack(work, files, code, made[0]).read_bytes(), version)
        # Nobody can install an APK without a signature, so the tests get a copy. Its key is thrown away with this folder.
        sign(made[0], work / "test.p12", made[1])
        if android_check.without_signature(made[1].read_bytes()) != made[0].read_bytes():
            raise SystemExit("The copy for tests is not the APK that will be released")
        # The released APK cannot be steered. This one can, and its code is the same to the last byte.
        beside, files = link(work, version, "test")
        if any((beside / "gen" / p.relative_to(linked / "gen")).read_bytes() != p.read_bytes() for p in (linked / "gen").rglob("*.java")):
            raise SystemExit("The numbers of the resources differ between the two")
        sign(pack(work, files, code, made[2]), work / "test.p12")
    ci.fresh(out).mkdir(parents=True)
    for file in (*made, work / "libvyre.so.debug", work / "mapping.txt"):
        if file.exists():
            shutil.copyfile(file, out / file.name)
    shutil.rmtree(work)
    # Last, so that there is an APK to try while the list is being written.
    if not name:
        check_newer(code["classes.dex"])
    return out / made[0].name


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="", help="lower case letters: a build of your own")
    parser.add_argument("--test", action="store_true", help="run the Blood tests of a named build too")
    args = parser.parse_args()
    if args.name and not re.fullmatch("[a-z][a-z0-9]{0,19}", args.name):
        parser.error("--name takes lower case letters and digits")
    settings()
    began = time.monotonic()
    apk = build(os.environ.get("BLOOD", "blood"), args.name, args.test or not args.name)
    print(f"{apk}  {apk.stat().st_size} bytes  {time.monotonic() - began:.0f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    main()
