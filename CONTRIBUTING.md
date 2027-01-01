# Contributing to VYRE

Start with one user-visible problem. Include your OS, processor architecture, the version of WebView2 or WebKitGTK, VYRE commit, a short reproduction and the expected result. UI text is written in Swedish in the source and translated in `app/src/words.blood`. Texts that only macOS needs are translated in `app/macos/window.blood` and `app/macos/web.blood`. Corrections from native speakers of Chinese and Indonesian are very welcome. English or Swedish issue reports are fine. Report a security hole [in private](SECURITY.md#report-a-security-hole) and not as an issue.

## Test a change

The shared modules handle addresses, tab lifecycle, folders, extension metadata, Shield, settings, history, translations and session data. They have no window dependencies. On Linux and macOS, install Clang and Python 3.11+ and use `python3`. On Windows, use `python`.

```sh
python3 tools/ci.py core --bootstrap
python3 tools/test_package.py
```

For host changes, follow the [build steps for your system](README.md#build). Use a new test profile. The scripts clear their own test folders, so never pass a personal profile or a directory you want to keep. `--profil` is only for tests: VYRE then skips questions and takes orders from other programs.

```powershell
$work = Join-Path $env:TEMP ("vyre-tests-" + [guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
python app/tests/tabs_check.py .\build\windows-x64\VYRE.exe $work
```

On Linux and macOS one script uses the browser in a real window with mouse and keyboard. On Linux it brings a screen of its own, so it does not disturb your desktop. On a Mac, leave the mouse and keyboard alone while it runs. The script itself lists what must be installed.

```sh
python3 tools/window_test.py linux build/linux-x64/vyre
python3 tools/window_test.py macos build/macos-arm64/VYRE.app
```

`app/src` is shared. A change there must also pass on the systems you cannot run yourself, and CI checks that. What a host has to provide is the set of functions that `app/src` calls and that `app/linux`, `app/macos` and the Windows files each define.

## Submit a pull request

1. Keep each change focused. Include a test that would have caught the original problem.
2. Describe the behavior you checked and any missing platform coverage. For memory changes include [the workload and resident page count](docs/BENCHMARKS.md).
3. Review the staged diff for private URLs, tokens, profile data, local paths and extension files. Use invented data in screenshots. Never include a real vault.
4. Keep the public build independent of CF Auth Pass. Changes to extension handling must preserve user opt-outs and vault data when clearing site data.

Contributions to covered VYRE files are offered under [MPL 2.0](LICENSE). Retain applicable notices. Do not submit code or assets you have no right to contribute. See [NOTICE.md](NOTICE.md) for branding and separately licensed components.
