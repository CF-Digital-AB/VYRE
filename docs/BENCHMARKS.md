# How VYRE handles 100 tabs

The 31 December 2026 measurements used Windows 11 Pro build 26200, a Ryzen 9 7900X, 64 GB RAM, a Radeon RX 7900 XTX and a 3840 × 2160 display at 100% scaling. The 0.8.0 comparison used WebView2 159.0.4402.78 and Chrome 159.0.8154.113.

## Private working set

The harness sums private resident bytes across accessible processes in the browser tree and divides by 1,048,576. The original Swedish logs label this column MB. We report it here in MiB. Private committed memory is a different column.

| Swedish Wikipedia session | VYRE 0.8.0 | Chrome in the 0.8.0 trial | VYRE 0.9.0 with extension | VYRE 0.10.0 with extension |
| --- | ---: | ---: | ---: | ---: |
| Empty window | 1.9 | 184 | 1.8 | 1.8 |
| 10 tabs | 351.7 | 485 | 367.4 | 596.4 |
| 50 tabs | 534.9 | 2,300 | 532.9 | 437.9 |
| 100 tabs immediately | 423.4 | 10,195 | 527.0 | 634.2 |
| 100 tabs after 16 seconds | 394.4 | 13,667 | 418.7 | 414.8 |

**What changed between browsers?** VYRE kept five pages loaded. Chrome used default settings and was sampled once, earlier that night. It may release tabs on a different schedule. VYRE's empty window had no web engine process yet. These figures compare policies under this workload, and cannot predict memory use with 100 simultaneously active pages.

The original 0.8.0 report recorded a 352–598 MiB range for VYRE at 10 tabs. Its harness opened 100 articles in about 40 seconds versus 11 seconds for Chrome, using different launch and wait strategies. The 0.9.0 report recorded 398 and 419 MiB after 16 seconds. The table uses the retained 418.7 MiB trace.

[0.8.0 tab log](080/hundra.txt) · [0.9.0 tab log](090/hundra.txt) · [0.10.0 tab log](0100/hundra.txt) · [Measurement code](../app/tests/drive.py)

## Startup and page speed

| Measurement | VYRE 0.8.0 | Chrome in the same report |
| --- | ---: | ---: |
| Visible window | 21 ms | 159 ms |
| Local page title ready | 302 ms | 332 ms |
| Wikipedia load event, median of 20 navigations | 146 ms | 130 ms |
| Speedometer 3.1, higher is better | 42.4 ± 6.0 | 35.1 ± 4.8 |

Startup medians use five measured starts. Chrome's local page times ranged from 192 to 2,095 ms. The Speedometer intervals overlap. Neither result establishes a general speed advantage. The speed harness measures external navigation separately from the local startup test.

[0.8.0 startup](080/start.txt) · [VYRE](080/fart-vyre.txt) · [Chrome](080/fart-chrome.txt) · [0.9.0 startup](090/start.txt) · [0.10.0 startup](0100/start.txt)

**0.10.0 against 0.9.0.** One run each on the same day gave 206 and 138 ms versus 209 and 138 ms for the first and second visit to ten Wikipedia pages, and 40.2 ± 15 versus 40.6 ± 12 in Speedometer 3.1. [Log](0100/fart.txt). With five pages resident both versions used 2 to 14% of one core, all of it in the web engine. [Log](0100/vila.txt).

**After the password manager has been opened** VYRE keeps one hidden engine view, so that the vault stays unlocked until its own timeout. The browser tree then holds about 124 MiB even when only VYRE's own pages are open. [Log](0100/minne.txt).

**Closing and reopening at once.** If VYRE closes in the same moment as an HTTPS page finishes loading, WebView2 can take about six seconds to exit. A new window opened meanwhile waits for it. After two seconds of use all eight restarts took 0.4 to 0.6 seconds. [Log](0100/omstart.txt).

## Cost of the password manager

The [0.9.0 runs](090/fart.txt) used the then-bundled CF Auth Pass 0.1.15. Across two trials the first pass through ten Wikipedia pages took a median 202 and 216 ms with the extension versus 158 and 154 ms without. Revisiting those pages took 120 and 127 ms versus 121 and 115 ms. These timings predate the 0.1.16 distribution pin. The 0.10.0 runs above used 0.1.16. Release candidates 1 and 2 bundle 0.1.19, and later ones a newer version. Neither has been timed. They are historical measurements, not an estimate of every release.

## Repeat the experiment on Windows

Use an empty, disposable directory. The test scripts create and replace test profiles there. Close other test drivers first. The Wikipedia and Speedometer runs use the internet. Use the same software versions, network, scaling, tab count and power settings for both browsers.

```powershell
$work = Join-Path $env:TEMP ("vyre-bench-" + [guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
$vyre = (Resolve-Path .\build\windows-x64\VYRE.exe).Path
$chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
python app/tests/start_check.py $vyre $chrome $work
python app/tests/hundred_check.py vyre $vyre $work 100
python app/tests/hundred_check.py annan $chrome $work 100
python app/tests/speed_check.py vyre $vyre $work 5
python app/tests/speed_check.py annan $chrome $work 5
```

To measure the bundled edition, point `$vyre` to the executable inside a freshly extracted official package. Report the extension version, the number of loaded pages, reload delays and failed loads alongside memory. Repeat in alternating order. No live-site benchmark runs on a pull request.
