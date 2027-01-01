# Preparing a release

Build the browser in public CI and add the reviewed Chrome distribution on a trusted maintainer machine. This keeps private repositories, signing material and extension files off pull request runners. The jobs that build and test have read-only repository permissions. Keep the private project outside this checkout.

## Inputs

- A clean checkout of the exact main commit that passed the Windows, Linux, macOS and Android jobs.
- A successful developer artifact from that run, or a fresh local Windows build of the same commit.
- The reviewed **extension/dist/chrome** directory. Use the compiled Chrome MV3 files only. Do not point the command at the parent dist folder, the source tree, a Firefox build or a user profile.

## Name the candidate

Every candidate has a name of its own, so that a report can say which one it is about. Write it as `CANDIDATE` in `app/src/settings.blood`, such as `rc.3`, before the build, and raise it as soon as a candidate has been published. Leave it empty for the finished version. It is written nowhere else. Settings, the setup program and the list of installed apps then say `VYRE 0.10.0 rc.3`, and `tools/package.py` puts it in the file names, as in `VYRE-0.10.0-rc.3-windows-x64.zip`. The version itself stays three numbers.

## Prepare a candidate

To use the exact Windows executable tested by GitHub Actions, run this from the checkout with GitHub CLI installed and authenticated. The command checks the run against your local HEAD, collects the Linux and macOS packages from the same run and never publishes files.

```powershell
.\tools\prepare-release.ps1 -RunId 123456789 -Extension 'D:\private\extension\dist\chrome'
```

Replace the example run ID and directory with your own. Add `-AndroidKey` when VYRE has a [key for Android](#android). For a local rehearsal instead, build the host and pass its default output to the same packager.

```powershell
python tools/ci.py windows --bootstrap
python tools/package.py --extension 'D:\private\extension\dist\chrome'
```

The release ZIP, the setup program and their checksums appear under `build/packages`. The developer packages are marked `-developer` and must never be substituted for official ones. On a new profile the extension installs from `tillagg/cf-auth-pass`. WebView2 password saving is suppressed while the extension is enabled. Previously saved engine credentials may still fill. Disabling or removing the extension is a user choice.

## Check where the files were built

After a push to main, the `attest` job in `build.yml` has GitHub sign a statement for the Linux and macOS packages, the unsigned APK, the developer packages and VYRE.exe itself. The statement names the commit and the workflow. The job starts when every other job has passed. It is the only one with the right to ask for a statement, so it must never check out the repository or start a program from a package.

Before you publish, check VYRE.exe from the finished ZIP and the three Linux and macOS packages against the release commit. This also finds a VYRE.exe that was changed on the machine where the packages were put together.

```powershell
$head = git rev-parse HEAD
gh attestation verify <file> --repo CF-Digital-AB/VYRE --source-ref refs/heads/main --source-digest $head
```

The finished Windows ZIP and setup program have no such statement, because the extension is added on the maintainer's machine. An immutable release covers them, see [Publish](#publish).

Dependabot suggests newer versions of the actions once a month. They are pinned to full commit ids. Read what has changed and look up the id behind the version tag before you accept one.

## The setup program

`VYRE-<version>-<candidate>-windows-x64-setup.exe` is VYRE.exe with the same files as the ZIP after it. No other installer is involved. `tools/package.py` makes both from the same reviewed files, so with `--extension` the setup program carries `tillagg/cf-auth-pass` as well. `app/src/bundle.blood` describes the format. Before it writes anything, the setup program checks the size and SHA-256 of every file and refuses a path that leads out of its folder. The digests find a damaged download. They do not prove who made the file, and neither does the published checksum. Only a signature can do that.

The program is unsigned, so Windows SmartScreen may warn. The last click for the default browser belongs to the user, because Windows does not let a program make that choice.

Administrators and tests can use these options.

| Command | What it does |
| --- | --- |
| `setup.exe --tyst` | Installs or updates for the current user without a window. |
| `setup.exe --tyst --skrivbord` | Also makes a shortcut on the desktop. |
| `setup.exe --tyst --aldre` | Installs even when a newer version is there already. |
| `setup.exe --packa-upp <new folder>` | Only unpacks the files. |
| `VYRE.exe --avinstallera` | Asks and uninstalls. |
| `VYRE.exe --avinstallera --tyst` | Uninstalls without a window and keeps the profile. Add `--ta-bort-profil` to delete the profile. |

The exit code is 0 when everything went well, 1 for a damaged package, 2 when VYRE did not close within 25 seconds, 3 when a file could not be changed, 4 when Windows did not accept a registry value or shortcut, 5 when the user gave up and 6 when a newer version is installed and `--aldre` was not given. Nothing is changed or closed then. With a window, the setup program says that it is older and lets the user decide. VYRE is never ended by force.

A setup program that was started as an administrator installs VYRE but does not offer to start it, because the browser would get the same rights.

`tools/setup_test.py` installs, updates and removes VYRE for real. It only runs in GitHub Actions because it changes the registry, the Start menu and the profile.

## Review a new extension

Check distribution rights and third-party notices. Review the manifest, permissions, service worker, generated JavaScript and WASM. Anyone who receives the package can inspect those files. Exclude source maps, environment files, private endpoints, development inputs and credentials. Do not put an archive in Git.

```powershell
python tools/package.py --fingerprint 'D:\private\extension\dist\chrome'
```

After review, update `tools/cf-auth-pass.lock` and `BUNDLED` in `app/src/plugin.blood` with the printed version and digest. VYRE adds that build without a question. Any other extension in the folder beside VYRE.exe waits for a yes from the user. The digest covers file names and contents. Packaging fails on drift. A matching digest does not replace review.

Then write the licenses of the open source code in the extension anew:

```powershell
python tools/extension_notices.py 'D:\private' app/vendor/CF-Auth-Pass-NOTICES.txt
```

## Update the Public Suffix List

VYRE uses the list to tell which sites belong to different people, such as those below `github.io`. Shield is paused for one such site at a time. Download `public_suffix_list.dat` from https://publicsuffix.org/list/public_suffix_list.dat and write the source file anew before a release:

```powershell
python tools/suffixes.py 'D:\lists\public_suffix_list.dat'
```

## Note the web engine that was tested

VYRE warns when WebView2 is more than four versions older than the one it was released with. Settings shows the version under About. Write its first number in `ENGINE_TESTED` in `app/src/web.blood` before a release.

## Look at the versions of WebKit

VYRE warns when the web engine of the system is old, and tells sites which Safari it corresponds to. Before a release:

- Set `WEB_LEAST` in `app/linux/web.blood` to the oldest WebKitGTK that a supported distribution has at that time.
- Add new versions of Safari to `SAFARIS` in `app/unix/age.blood`. The table that it names has their WebKit numbers.

## Test the extracted ZIP

Use a fresh scratch directory and synthetic credentials. These tests run a local page, simulate HTTPS responses and check vault retention. The second test deletes its own synthetic vault.

```powershell
$work = Join-Path $env:TEMP ("vyre-release-" + [guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
Expand-Archive .\build\packages\VYRE-0.10.0-rc.3-windows-x64.zip $work
$exe = Join-Path $work 'VYRE\VYRE.exe'
python app/tests/extension_check.py $exe $work ruta
python app/tests/extension_check.py $exe $work data
```

## Linux and macOS

These packages contain no extension, so the files that CI has built and tested are the release files. `prepare-release.ps1` takes `VYRE-linux-x64`, `VYRE-linux-arm64` and `VYRE-macos-arm64` from the run of the exact release commit and checks them. Each holds an archive and its SHA-256 file. The version is written in `package.blood` for each system, twice in `app/macos/Info.plist`, in `app/src/settings.blood` and in `app/assets/vyre.manifest`. `tools/test_package.py` fails if they differ.

The macOS app has an ad hoc signature and is not notarized by Apple, so the first start has to be allowed in System Settings. The Linux program is unsigned.

Look at these on a real Mac before publishing:

- `xattr -l <file>` shows `com.apple.quarantine` both for an ordinary download and for a PDF saved from the PDF view. It is this mark that makes macOS check a file from the internet when it is opened.
- `codesign -dv VYRE.app` lists `runtime` among the flags. Apple's hardened runtime keeps other programs from loading their code into VYRE. The camera, the microphone and the location must still work on a page that asks for them.

## Android

CI builds the APK once and uploads it without a signature as `VYRE-android-arm64`. Nobody can install that file. You sign it on your own computer, so the key never reaches GitHub. What you sign is byte for byte what CI tested: the script takes the signature away again and compares.

The artifact `only-for-tests-android` has two APKs that the emulators in CI use. `-test` is the same program with a signature whose key was thrown away at once. `-steered` has the same code under another name and takes orders from a computer. **Never publish them.** Whoever installs `-test` cannot update to a real VYRE without losing everything in it.

### Make the key, once

Android installs an update only if it is signed with the same certificate as the version before it. So this key belongs to VYRE for as long as VYRE exists.

- **If you lose the key or its password, nobody can update VYRE any more.** Everybody has to uninstall it, which deletes their tabs and history, and install an app that counts as a new one.
- **If somebody else gets both, they can make a VYRE that installs over ours** without a warning.

Do this yourself, on a computer you trust. Do not let an assistant, a script or CI make the key, see it or type its password. You need Java 21. Choose a folder outside the checkout.

```powershell
$env:JAVA_HOME = 'C:\path\to\jdk-21'
$keys = 'D:\private\vyre-android'
New-Item -ItemType Directory $keys | Out-Null
& "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -alias vyre -keyalg RSA -keysize 4096 -sigalg SHA256withRSA -validity 18250 -storetype PKCS12 -keystore "$keys\vyre-android.p12" -dname "CN=VYRE, O=CF Digital AB"
```

keytool asks for a new password twice. Let your password manager make one with at least 20 characters. The name in the certificate is public, so there is no personal name in it. The key is valid for 50 years.

Then write the SHA-256 of the certificate in the repository. It is public, and the release script refuses every other certificate.

```powershell
& "$env:JAVA_HOME\bin\keytool.exe" -exportcert -alias vyre -keystore "$keys\vyre-android.p12" -file "$keys\vyre-android.cer"
(Get-FileHash "$keys\vyre-android.cer" -Algorithm SHA256).Hash.ToLower() | Set-Content -Encoding ascii tools\android-cert.sha256
git add tools/android-cert.sha256
git commit -m "Add the certificate of VYRE for Android"
```

### Keep the key

1. Copy `vyre-android.p12` to two USB sticks and keep them in different buildings, for instance at the office and in a safe-deposit box.
2. Save the password in a password manager that at least two people in the company can open. Keep it apart from the file: no note beside the stick, and not both in the same cloud account.
3. Try each copy now, and once a year. This asks for the password and shows the certificate. Its SHA-256 has to be the one in `tools/android-cert.sha256`, with colons between the pairs.

```powershell
& "$env:JAVA_HOME\bin\keytool.exe" -list -v -alias vyre -keystore 'E:\vyre-android.p12'
```

If you think that somebody has seen the key, stop releasing and ask for help before you do anything else. `apksigner rotate` can move VYRE to a new key, but only while you still have the old one.

### Sign a release

The computer needs Java 21 and build-tools 36.0.0 from the Android SDK. Write where they are in `build/local.properties`, which Git ignores:

```
JAVA_HOME=C:\path\to\jdk-21
ANDROID_HOME=C:\path\to\android-sdk
```

Then give the key to the same script as for the other packages.

```powershell
.\tools\prepare-release.ps1 -RunId 123456789 -Extension 'D:\private\extension\dist\chrome' -AndroidKey 'D:\private\vyre-android\vyre-android.p12'
```

apksigner asks for the password. The script stops if

- there is no certificate in `tools/android-cert.sha256`, or there is one and you gave no key
- the key has another certificate, or lies inside the checkout
- the APK breaks a rule in `tools/android_check.py`: what it may ask for, which files and classes it may have, no debugging, no private path, the size and the versions of Android
- the signed APK is not exactly the APK from CI with a signature

The result is `VYRE-<version>-android-arm64.apk` and its checksum in `build/packages`. Until there is a key, the script prepares the other systems and says that there is no APK.

Write the SHA-256 of the certificate in the release notes, so that people can check who signed the file. Install it on a real phone over the version before it and see that the tabs are still there.

### Register with Google

Google is making it a rule on ordinary phones that the developer of an app has proved who they are. It began in Brazil, Indonesia, Singapore and Thailand on 30 September 2026 and is being extended to all countries and to APKs from any place during 2027. Without it people have to go a longer way to install VYRE. Only the company can register, in the Android Developer Console, with the package name `se.cfdigital.vyre` and the certificate above. Do it as soon as the key exists.

### What CI does not show

CI runs the APK on emulators with Android 14 and 16, and with pages of 16 kB. They are x64 machines that translate the code. Nothing in CI runs Android 10 to 13, a real ARM processor or a phone maker's own Android. Try those by hand before a release that changes much.

Anybody can build the same commit and compare. `python tools/android_check.py <version> <apk> <apk>` prints what the APKs are without their signatures. The same commit, NDK, build-tools, Java and Blood give the same file, in any folder. The file from CI is the one that counts.

## Protect the repository

An owner does this once in the settings on GitHub.

1. **Immutable releases.** In the repository, open **Settings** and select **Enable release immutability** under **Releases**. This covers only releases that are published afterwards. GitHub then locks the files and the tag of each release and signs a list of the files.
2. **The main branch.** Open **Settings**, **Rulesets**, **New ruleset** and **New branch ruleset**. Set the enforcement status to **Active**, add the default branch as the target, and select **Restrict deletions** and **Block force pushes**.
3. **Version tags.** Make a **New tag ruleset** in the same place. Set it to **Active**, add the pattern `v*` as the target, and select **Restrict updates**, **Restrict deletions** and **Block force pushes**. New tags can still be made.
4. **Sign-in.** In the settings of the organization, open **Authentication security** and require two-factor authentication for everyone.

## Publish

Before publishing, verify that the version, candidate, source tag, notices, extension pin and checksums match. Publish only the bundled Windows ZIP and setup program, the Linux and macOS archives, the signed Android APK and their checksums alongside the corresponding VYRE source tag. Never upload the private project, a standalone extension archive, the test directory or a profile.

Make a **draft** release, upload every file to it and look through it before you publish. The files and the tag of an immutable release cannot be changed, so a missing or wrong file needs a new release with a new tag. Then check that it is locked, and check one of the files that you uploaded:

```powershell
gh release verify <tag> --repo CF-Digital-AB/VYRE
gh release verify-asset <tag> <file> --repo CF-Digital-AB/VYRE
```
