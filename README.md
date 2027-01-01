<div align="center">

# VYRE

**A light browser with a built-in ad blocker. Keep your tabs. Give idle pages' memory back.**

[![Build and test](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml)
[![License](https://img.shields.io/badge/license-MPL_2.0-176657)](LICENSE)
[![Blood](https://img.shields.io/badge/Blood-0.0.25-b43b32)](https://github.com/anomalyco/blood/releases/tag/v0.0.25)

[Download](https://github.com/CF-Digital-AB/VYRE/releases) · Quick start for [Windows](docs/QUICKSTART.md), [Linux](docs/QUICKSTART-LINUX.md), [macOS](docs/QUICKSTART-MACOS.md) and [Android](docs/QUICKSTART-ANDROID.md) · [Ad blocker](#shield-the-built-in-ad-blocker) · [Benchmarks](docs/BENCHMARKS.md) · [Build](#build) · [Contribute](CONTRIBUTING.md)

</div>

![VYRE's start page in English with the address bar, CF Auth Pass and a mountain lake illustration](docs/start.jpg)

VYRE is a browser for Windows, Linux, macOS and Android by **CF Digital AB**. [Blood](https://github.com/anomalyco/blood) powers the window, tab manager, session storage and Shield. Each system brings its own engine for web pages: [Microsoft Edge WebView2](https://learn.microsoft.com/en-us/microsoft-edge/webview2/) on Windows, [WebKitGTK](https://webkitgtk.org/) on Linux, WebKit on macOS and [Android System WebView](https://developer.android.com/develop/ui/views/layout/webapps) on Android. This **0.10.0 preview** speaks Swedish, English, Simplified Chinese and Indonesian. The Linux, macOS and Android versions are new and less tested than the Windows version.

## What you get

| Feature | What it does |
| --- | --- |
| **Ad and tracker blocking** | On from the first start. No extension to install. |
| **Low memory with many tabs** | 100 open tabs used about 415 MiB in our test, with the five most recent pages loaded. |
| **Tabs your way** | One row, two rows or a sidebar, with color-coded folders you can name. |
| **Password manager** | The bundled Windows edition includes CF Auth Pass for logins, addresses and cards. |
| **Your choice of search** | Qwant by default. DuckDuckGo, Google, Bing or Yahoo in one click. |
| **History you control** | See it day by day, search it, or clear it by period. Private windows forget history, cookies and cache when you close them. |
| **Full-screen game mode** | The page gets the whole screen, and your other tabs are unloaded to free memory. Press Ctrl + Shift + F. |
| **Light and dark theme** | Follows your system, or stays the way you set it. |

VYRE itself sends no usage statistics. History, favorites and settings are plain text files on your computer. History is kept until you clear it. If the file gets very large, only the 12,000 newest visits are kept. Files you download, favorites you add and settings you change in a private window stay when it closes.

On Windows the web engine does contact Microsoft. Microsoft Defender SmartScreen is on and warns about dangerous pages and files. To do that it sends addresses that it does not know, and details of the files you download, to Microsoft. WebView2 also sends diagnostic data. It does not send crash reports: VYRE keeps them on your computer and deletes them the next time the web engine starts. Read [what WebView2 sends](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/data-privacy) and [Microsoft's privacy statement](https://aka.ms/privacy).

On macOS, WebKit's own warning about fraudulent websites is on, as it is in Safari. Apple describes [what Safari sends for it](https://www.apple.com/legal/privacy/data/en/safari/).

## Install

Get the file for your system from [github.com/CF-Digital-AB/VYRE/releases](https://github.com/CF-Digital-AB/VYRE/releases). That is the only place where we publish VYRE. Release candidates are marked **Pre-release**.

| System | File | How |
| --- | --- | --- |
| **Windows 11** | `…-windows-x64-setup.exe` | Run it. It installs VYRE for you alone, without administrator rights, and asks if you want VYRE as your default browser. |
| Windows 11, no installation | `…-windows-x64.zip` | Extract all of it into a new folder and start `VYRE.exe`. Keep the `tillagg` folder next to it. |
| **Linux** | `…-linux-x64.tar.gz` or `…-linux-arm64.tar.gz` | Extract it and run `./install.sh`. [Packages you need](docs/QUICKSTART-LINUX.md). |
| **macOS 15 or later**, Apple silicon | `…-macos-arm64.zip` | Move `VYRE.app` to Applications. [Allow the first start](docs/QUICKSTART-MACOS.md). |
| **Android 10 or later**, 64-bit ARM | `…-android-arm64.apk` | Open it on the phone. [Android warns first, and this is what it means](docs/QUICKSTART-ANDROID.md). |

**The files for Windows, Linux and macOS are not signed yet**, so Windows and macOS warn the first time. They give the same warning for a false copy. The APK is signed by us, and Android still warns because it does not come from a store. Before you choose to run a file anyway, make sure that it comes from the page above and compare it with the `.sha256` file there. A checksum on another site proves nothing. [How to check a download](SECURITY.md#check-a-download).

**VYRE does not update itself.** Look for a newer version on the same page now and then. With a GitHub account you can choose **Watch**, **Custom** and **Releases** there to be told.

**Default browser.** Windows only lets you make that choice yourself. VYRE opens the right page in the Windows settings and tells you which button to press. You can also do it later under Settings (**Ctrl + ,**).

## Shield, the built-in ad blocker

Shield stops requests to advertising and tracking servers before they leave your computer. It is on by default.

- **347 built-in rules** cover large ad exchanges, Nordic ad networks, analytics and session recording, trackers from social networks and coin miners.
- **YouTube.** Shield removes ads from the data that the player reads. If one still starts, it is muted and skipped.
- **Pop-ups.** A page cannot open a window that you did not click for.
- **Empty ad boxes** from common ad systems are hidden.
- **You see what happens.** On Windows and Android the shield counts what was stopped on the page. WebKit does not tell VYRE what it stopped.
- **Pause it for one site** by clicking the shield, or turn it off in Settings. The page then loads again, so send or copy what you have written first.
- **Add your own rules** in the file `shield-egna.txt` in [your profile](#where-your-data-is), one per line: `ads.example.com` or `example.com/ads/`. A rule with only a name is not used on that site's own pages. Add a path to stop something there, such as `ads.example.com/banner`. Rules apply the next time VYRE starts. Android keeps that folder closed, so own rules are not for phones yet.

In our 0.10.0 test on Windows, requests to DoubleClick, Google Analytics and Google's ad server were stopped, and a YouTube video played without ads. Shield has far fewer rules than a full filter list such as EasyList, so some ads will get through. The rules are updated with new versions of VYRE, and YouTube can change in ways that bring ads back.

## Where the memory goes

Open a hundred articles, and VYRE keeps the five most recent pages loaded. It remembers the other tabs and reloads them when you return. A page that you have not looked at for 30 minutes is unloaded too, and fewer are kept when your computer is short of memory. You can choose another level in Settings. Audio, calls and unfinished forms can keep more pages awake.

| Windows 11 test | 0.8.0 | 0.9.0 with CF Auth Pass | 0.10.0 with CF Auth Pass |
| --- | ---: | ---: | ---: |
| Window visible, median of five starts | 21 ms | 25 ms | 25 ms |
| First local page ready, median | 302 ms | 351 ms | 320 ms |
| One Wikipedia tab | 88.8 MiB | 109.9 MiB | 112.2 MiB |
| 100 tabs after 16 seconds, five pages loaded | 394.4 MiB | 418.7 MiB | 414.8 MiB |
| Time to bring back two unloaded tabs | 298 / 318 ms | 311 / 322 ms | 356 / 316 ms |

These are individual measurements on one machine. Memory is the private working set across the browser process tree. **Unloading trades memory for reload time.** [See the Chrome comparison, raw logs and reproduction steps](docs/BENCHMARKS.md).

## Try it

On a Mac, press **Cmd** instead of Ctrl. History is **Cmd + Y** there.

- **Organize a session.** Choose one row, two rows or a sidebar. Drag tabs into color-coded folders. Press **Ctrl + K** to find a tab.
- **Pick a search engine.** Qwant is the default. DuckDuckGo, Google, Bing and Yahoo are one click away in Settings (**Ctrl + ,**), next to theme, tab position and language.
- **Look back, or forget.** **Ctrl + H** shows your history by day. Search it, or clear the last hour, 8 hours, 24 hours, 7 days, 4 weeks or everything.
- **Pause Shield for a site.** Click the shield in the address bar if blocking breaks the page. The page loads again.
- **Play full screen.** Press **Ctrl + Shift + F** to enter game mode. Your other tabs are unloaded, except those with sound, a call, a download or text that you have not sent. They load again when you open them. WebGL and WebGPU availability depends on your runtime, hardware and driver.
- **Fill logins, addresses and cards.** The bundled edition adds CF Auth Pass as the password manager to every standard profile, also one that you already use, unless you have removed it there. It never saves the card security code. Click its button beside the address bar. Private windows skip extensions.

The Windows files under [Releases](https://github.com/CF-Digital-AB/VYRE/releases) include CF Auth Pass. The [builds from CI](https://github.com/CF-Digital-AB/VYRE/actions/workflows/build.yml) are **developer snapshots** without it. **Removing the extension deletes its local vault.** Disable it to keep your data. Use a disposable vault for preview testing.

## What works where

| | Windows x64 | Linux x64 and ARM64 | macOS on Apple silicon | Android on 64-bit ARM |
| --- | --- | --- | --- | --- |
| Needs | Windows 11 with WebView2 | GTK 3 and WebKitGTK 4.1, for example Ubuntu 24.04 | macOS 15 or later | Android 10 or later with Android System WebView 111 or later |
| [Who repairs the web engine](SECURITY.md#keep-the-web-engine-up-to-date) | Microsoft | Your distribution | Apple. Use the newest macOS | Google, through Google Play |
| Tabs, folders, search, history, settings | Yes | Yes | Yes | Yes |
| Installation | Setup program or ZIP | Script | Move the app | Open the APK |
| Helps you make it the default browser | Yes | Yes | No | Yes |
| Shield | Yes | Yes | Yes | Yes |
| Extensions and CF Auth Pass | Yes | No | No | No |
| Films with DRM, such as Netflix | Depends on WebView2 | No | Not tested | Not tested |
| Hidden pages are put to sleep | Yes | No, WebKit slows them down | Yes | Yes |
| Memory measured with 100 tabs | [Yes](docs/BENCHMARKS.md) | Not yet | Not yet | Not yet |

## Where your data is

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\VYRE` |
| Linux | `~/.local/share/vyre` |
| macOS | `~/Library/Application Support/VYRE` |
| Android | In the app. Other apps cannot read it, and uninstalling VYRE deletes it |

On macOS, WebKit keeps cookies, sign-ins, site data and cache in folders named `se.cfdigital.vyre` under `~/Library/WebKit`, `~/Library/Caches` and `~/Library/HTTPStorages`. To remove them, clear **Cookies, sign-ins and cache** in Settings before you delete VYRE.

## Build

### Windows

Use Windows x64, Python 3.11+, LLVM/Clang, the Windows SDK with x64 tools and the WebView2 Runtime. The bootstrap option downloads Blood 0.0.25 to a temporary directory. The build verifies SHA-256 digests for the compiler and WebView2 SDK before use.

```powershell
python tools/ci.py windows --bootstrap
python tools/package.py --developer
.\build\windows-x64\VYRE.exe
```

### Linux

Use Python 3.11+, Clang, LLD and the development files for WebKitGTK 4.1. On Ubuntu 24.04:

```sh
sudo apt install libwebkit2gtk-4.1-dev clang lld binutils pkg-config bubblewrap xdg-dbus-proxy
python3 tools/ci.py linux --bootstrap
./build/linux-x64/vyre
```

### macOS

Use a Mac with Apple silicon, Python 3.11+ and Xcode's command line tools.

```sh
python3 tools/ci.py macos --bootstrap
open build/macos-arm64/VYRE.app
```

### Android

On Android the rules and the tabs are Blood, the window is a small Java shell around them, and Android System WebView shows the pages.

Use Python 3.11+, Java 21 and the Android SDK with platform 36, build-tools 36.0.0 and NDK 27. Set `JAVA_HOME`, `ANDROID_HOME` and `ANDROID_NDK_HOME`. There is no Gradle. The one library, androidx.webkit, is checked against its SHA-256 before use.

```sh
python3 tools/ci.py android --bootstrap
python3 tools/android.py --name mine    # a build of your own, with Blood installed
```

The first command leaves an unsigned APK in `build/android/release/apk`, and beside it two that only tests use. The second makes an APK for a phone with Android 10 or later and a 64-bit ARM processor.

### What CI runs

The public build needs no private repository, access token or extension. See [packaging](docs/RELEASE.md) for the separation between browser source and official bundles. After a push to main, a separate job has GitHub sign a statement of which commit the packages were built from.

| Platform | What CI runs |
| --- | --- |
| Windows x64 | Compile the browser, run Blood and packaging tests, use the browser in a real window, install, update and remove it with the setup program, upload the developer packages and checksums |
| Linux x64 and ARM64 | Compile the browser, run Blood and packaging tests, use the browser in a real window, upload the archive and checksum |
| macOS Apple silicon | Compile the browser, run Blood and packaging tests, use the browser in a real window, upload the ZIP and checksum |
| Android | Compile the browser twice in different folders and compare, run Blood, Java and packaging tests, use the browser with touches on emulators, upload the unsigned APK and checksum |

Most of the code is shared. `app/src` holds the shared code and the Windows host, `app/unix` what Linux and macOS have in common, and `app/linux`, `app/macos` and `app/android` the window, the drawing and the web engine of each system.

## Contribute

Start with [the contribution guide](CONTRIBUTING.md) or inspect [the tab policy](app/src/policy.blood) and [its tests](app/src/policy_tests.blood). Please keep vaults, user profiles and extension bundles out of pull requests.

VYRE source is available under the [Mozilla Public License 2.0](LICENSE). Commercial forks are welcome. Keep the corresponding covered source available when you distribute changes. The [brand policy and third-party notices](NOTICE.md) apply separately. CF Auth Pass is a separate proprietary extension.
