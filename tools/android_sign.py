"""Sign the APK that CI built and tested, on the owner's computer. tools/prepare-release.ps1 calls this.

    python tools/android_sign.py <unsigned.apk> --key <vyre-android.p12>

apksigner asks for the password, so it is never on a command line, in a file or in this program. An APK is only given
back when it holds exactly what CI made and is signed with the certificate in tools/android-cert.sha256. Everybody who
has VYRE can only update to an APK with that certificate, so another key is never a small mistake.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

import android
import android_check
import package

PIN = package.ROOT / "tools/android-cert.sha256"


def apksigner(plain, key, done, *password):
    tool = android.tool("aapt2").parent / "lib/apksigner.jar"
    lowest = ("--min-sdk-version", str(android_check.LOWEST))
    subprocess.run([str(a) for a in (
        android.java("java"), "-jar", tool, "sign", "--ks", key, "--ks-type", "PKCS12", "--ks-key-alias", "vyre", *password,
        "--v1-signing-enabled", "false", "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", "--v4-signing-enabled", "false",
        "--alignment-preserved", "true", *lowest, "--in", plain, "--out", done)], check=True)
    subprocess.run([str(a) for a in (android.java("java"), "-jar", tool, "verify", *lowest, done)], check=True)


def release(plain, key, out):
    """Gives back the path of the signed APK, with its checksum beside it."""
    version = package.version_of("android")
    wanted = PIN.read_text(encoding="ascii").strip() if PIN.is_file() else ""
    if not re.fullmatch("[0-9a-f]{64}", wanted):
        raise ValueError("tools/android-cert.sha256 has no certificate yet. docs/RELEASE.md tells how the key is made, once")
    if package.ROOT in key.resolve().parents:
        raise ValueError("Keep the key outside the repository")
    if not key.is_file():
        raise ValueError(f"There is no key at {key}")
    before = plain.read_bytes()
    android_check.check(before, version)
    if android_check.signatures(before)[0]:
        raise ValueError("The APK is already signed. Give the one whose name ends with -unsigned")
    with tempfile.TemporaryDirectory(prefix="vyre-") as work:
        done = Path(work) / "signed.apk"
        apksigner(plain, key, done)
        after = done.read_bytes()
    android_check.check(after, version)
    if android_check.without_signature(after) != before:
        raise ValueError("The signed APK is not the APK that was tested")
    if android_check.certificates(after) != [wanted]:
        raise ValueError(f"This key has another certificate than VYRE's: {android_check.certificates(after)}")
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"VYRE-{version}-android-arm64.apk"
    path.write_bytes(after)
    return package.finish(path, f"signed by {wanted}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--key", type=Path, required=True, metavar="FILE", help="the PKCS12 file with the key, outside the repository")
    parser.add_argument("--out", type=Path, default=package.ROOT / "build/packages")
    args = parser.parse_args()
    android.settings()
    try:
        release(args.apk, args.key, args.out)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Not signed: {error}")
