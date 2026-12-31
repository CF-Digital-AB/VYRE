<div align="center">

# VYRE

**A light browser with a built-in ad blocker. Keep your tabs. Give idle pages' memory back.**

[![Build and test](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml)
[![License](https://img.shields.io/badge/license-MPL_2.0-176657)](LICENSE)
[![Blood](https://img.shields.io/badge/Blood-0.0.25-b43b32)](https://github.com/anomalyco/blood/releases/tag/v0.0.25)

[Quick start](docs/QUICKSTART.md) · [Ad blocker](#shield-the-built-in-ad-blocker) · [Benchmarks](docs/BENCHMARKS.md) · [Build](#build-on-windows) · [Contribute](CONTRIBUTING.md)

</div>

![VYRE's start page in English with the address bar, CF Auth Pass and a mountain lake illustration](docs/start.jpg)

VYRE is a Windows browser by **CF Digital AB**. [Blood](https://github.com/anomalyco/blood) powers the window, tab manager, session storage and Shield. [Microsoft Edge WebView2](https://learn.microsoft.com/en-us/microsoft-edge/webview2/) renders web pages. This **0.10.0 preview** speaks Swedish, English, Simplified Chinese and Indonesian.

## What you get

| Feature | What it does |
| --- | --- |
| **Ad and tracker blocking** | On from the first start. No extension to install. |
| **Low memory with many tabs** | 100 open tabs used about 415 MiB in our test, with the five most recent pages loaded. |
| **Tabs your way** | One row, two rows or a sidebar, with color-coded folders you can name. |
| **Password manager** | The bundled edition includes CF Auth Pass for logins, addresses and cards. |
| **Your choice of search** | Qwant by default. DuckDuckGo, Google, Bing or Yahoo in one click. |
| **History you control** | Search it by day, or clear it by period. Private windows save nothing when they close. |
| **Full-screen game mode** | The page gets the whole screen. Press Ctrl + Shift + F. |
| **Light and dark theme** | Follows Windows, or stays the way you set it. |

VYRE itself sends no usage statistics. History, favorites and settings are plain text files on your computer.

## Shield, the built-in ad blocker

Shield stops requests to advertising and tracking servers before they leave your computer. It is on by default.

- **347 built-in rules** cover large ad exchanges, Nordic ad networks, analytics and session recording, trackers from social networks and coin miners.
- **YouTube.** Shield removes ads from the data that the player reads. If one still starts, it is muted and skipped.
- **Pop-ups.** A page cannot open a window that you did not click for.
- **Empty ad boxes** from common ad systems are hidden.
- **You see what happens.** The shield in the address bar counts what was stopped on the page.
- **Pause it for one site** by clicking the shield, or turn it off in Settings.
- **Add your own rules** in `%LOCALAPPDATA%\VYRE\shield-egna.txt`, one per line: `ads.example.com` or `example.com/ads/`. They apply the next time VYRE starts.

In our 0.10.0 test, requests to DoubleClick, Google Analytics and Google's ad server were stopped, and a YouTube video played without ads. Shield has far fewer rules than a full filter list such as EasyList, so some ads will get through. The rules are updated with new versions of VYRE, and YouTube can change in ways that bring ads back.

## Where the memory goes

Open a hundred articles and keep the five most recent pages loaded under the default policy. VYRE remembers the other tabs and reloads them when you return. Audio, calls and unfinished forms can keep more pages awake.

| Windows 11 test | 0.8.0 | 0.9.0 with CF Auth Pass | 0.10.0 with CF Auth Pass |
| --- | ---: | ---: | ---: |
| Window visible, median of five starts | 21 ms | 25 ms | 25 ms |
| First local page ready, median | 302 ms | 351 ms | 320 ms |
| One Wikipedia tab | 88.8 MiB | 109.9 MiB | 112.2 MiB |
| 100 tabs after 16 seconds, five pages loaded | 394.4 MiB | 418.7 MiB | 414.8 MiB |
| Time to bring back two unloaded tabs | 298 / 318 ms | 311 / 322 ms | 356 / 316 ms |

These are individual measurements on one machine. Memory is the private working set across the browser process tree. **Unloading trades memory for reload time.** [See the Chrome comparison, raw logs and reproduction steps](docs/BENCHMARKS.md).

## Try it

- **Organize a session.** Choose one row, two rows or a sidebar. Drag tabs into color-coded folders. Press **Ctrl + K** to find a tab.
- **Pick a search engine.** Qwant is the default. DuckDuckGo, Google, Bing and Yahoo are one click away in Settings (**Ctrl + ,**), next to theme, tab position and language.
- **Look back, or forget.** **Ctrl + H** shows your history by day. Search it, or clear the last hour, 8 hours, 24 hours, 7 days, 4 weeks or everything.
- **Pause Shield for a site.** Click the shield in the address bar if blocking breaks the page.
- **Play full screen.** Press **Ctrl + Shift + F** to enter game mode. WebGL and WebGPU availability depends on your runtime, hardware and driver.
- **Fill logins, addresses and cards.** The bundled edition includes CF Auth Pass as the default password manager for new standard profiles. It never saves the card security code. Click its button beside the address bar. Private windows skip extensions.

[Windows builds](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml) are unsigned **developer snapshots** without CF Auth Pass. [Release packages](https://github.com/CF-Digital-AB/VYRE/releases) include the reviewed Chrome distribution when published. Keep the `tillagg` directory next to `VYRE.exe`. **Removing the extension deletes its local vault.** Disable it to keep your data. Use a disposable vault for preview testing.

## Build on Windows

Use Windows x64, Python 3.11+, LLVM/Clang, the Windows SDK with x64 tools and the WebView2 Runtime. The bootstrap option downloads Blood 0.0.25 to a temporary directory. The build verifies SHA-256 digests for the compiler and WebView2 SDK before use.

```powershell
python tools/ci.py windows --bootstrap
python tools/package.py --developer
.\build\windows-x64\VYRE.exe
```

The public build needs no private repository, access token or extension. See [packaging](docs/RELEASE.md) for the separation between browser source and official bundles.

| Platform | What CI runs |
| --- | --- |
| Windows x64 | Compile the browser, run Blood and packaging tests, upload the developer ZIP and checksum |
| Linux x64 and ARM64 | Check and test the shared Blood modules |
| macOS Apple silicon | Check and test the shared Blood modules |

The GUI uses Win32, COM and WebView2. Native Linux and macOS apps require their own window, rendering and extension hosts. No desktop binaries are produced for those platforms yet.

## Contribute

Start with [the contribution guide](CONTRIBUTING.md) or inspect [the tab policy](app/src/policy.blood) and [its tests](app/src/policy_tests.blood). Please keep vaults, user profiles and extension bundles out of pull requests.

VYRE source is available under the [Mozilla Public License 2.0](LICENSE). Commercial forks are welcome. Keep the corresponding covered source available when you distribute changes. The [brand policy and third-party notices](NOTICE.md) apply separately. CF Auth Pass is a separate proprietary extension.
