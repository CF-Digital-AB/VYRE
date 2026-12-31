# Contributing to VYRE

Start with one user-visible problem. Include your OS, processor architecture, WebView2 version, VYRE commit, a short reproduction and the expected result. UI text is written in Swedish in the source and translated in `app/src/words.blood`. Corrections from native speakers of Chinese and Indonesian are very welcome. English or Swedish issue reports are fine.

## Test a change

The shared modules handle addresses, tab lifecycle, folders, extension metadata, Shield, settings, history, translations and session data. They have no window dependencies. On Linux and macOS, install Clang and Python 3.11+ and use `python3`. On Windows, use `python`.

```sh
python3 tools/ci.py core --bootstrap
python3 tools/test_package.py
```

For host changes, follow the [Windows build steps](README.md#build-on-windows). Use a new test profile. The scripts clear their own test folders, so never pass a personal profile or a directory you want to keep.

```powershell
$work = Join-Path $env:TEMP ("vyre-tests-" + [guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
python app/tests/tabs_check.py .\build\windows-x64\VYRE.exe $work
```

## Submit a pull request

1. Keep each change focused. Include a test that would have caught the original problem.
2. Describe the behavior you checked and any missing platform coverage. For memory changes include [the workload and resident page count](docs/BENCHMARKS.md).
3. Review the staged diff for private URLs, tokens, profile data, local paths and extension files. Use invented data in screenshots. Never include a real vault.
4. Keep the public build independent of CF Auth Pass. Changes to extension handling must preserve user opt-outs and vault data when clearing site data.

Contributions to covered VYRE files are offered under [MPL 2.0](LICENSE). Retain applicable notices. Do not submit code or assets you have no right to contribute. See [NOTICE.md](NOTICE.md) for branding and separately licensed components.
