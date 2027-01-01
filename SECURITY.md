# Security

VYRE 0.10.0 is a development preview. Its files for Windows, Linux and macOS are not signed, and it does not update itself. Use disposable accounts. The bundled extension has only been checked with synthetic vaults in this project.

Faults in VYRE are repaired in a new version on [Releases](https://github.com/CF-Digital-AB/VYRE/releases). Older versions are not repaired, so use the newest one.

## Keep the web engine up to date

The engine that shows web pages is not part of VYRE. Others repair it, and VYRE uses the one that your computer or phone has.

| System | Who repairs it | What you need to do |
| --- | --- | --- |
| Windows | Microsoft updates WebView2 by itself. | Restart VYRE now and then. A VYRE that is open keeps the old engine until it is restarted. |
| Linux | Your distribution updates WebKitGTK. | Use a distribution that still gets security updates, install them, and restart VYRE. |
| macOS | Apple updates WebKit with macOS. | Use the newest macOS. On macOS 15 and 26, Apple can repair WebKit through an update of Safari, and VYRE does not get that one. Safari can then be safe while VYRE is not. |
| Android | Google Play updates Android System WebView or Chrome. | Let Google Play update apps by itself, and restart VYRE now and then. |

## Report a security hole

[Report it privately on GitHub](https://github.com/CF-Digital-AB/VYRE/security/advisories/new). Only you and the maintainers can read the report. You need a GitHub account. If the page does not work for you, ask a maintainer for another private channel, without telling what you have found.

Report holes in the password manager CF Auth Pass in the same place. It is made by the same company and comes with VYRE for Windows. Its source is not public yet.

Holes in the web engine are repaired by those who make it: [Microsoft](https://msrc.microsoft.com/report/) for WebView2, [WebKit](https://webkit.org/security-policy/) for Linux and macOS, and [Google](https://www.chromium.org/Home/chromium-security/reporting-security-bugs/) for Android System WebView. If you are not sure where the fault is, report it to us.

Include the version, operating system, runtime, affected component and the smallest reproduction using invented data. Please do not publish exploits, passwords, browsing profiles or vault exports in issues. Never upload an extension distribution or vault to this repository.

## Local data

Bookmarks, tab records and history may be readable in the user profile. Clearing history for a period removes those visits from VYRE's log. On Windows and macOS it also empties the engine's own list of visited pages, all of it and not only the period. On Linux it clears the engine's list of page icons. On Android, links to pages you have visited keep their color until VYRE is restarted. Backups you have made are unaffected. Clearing site data is designed to preserve extension storage. Removing an extension deletes that extension's local data. Disable it if you want to retain the vault. Private windows skip extensions. On Linux and macOS, cookies and sign-ins are not encrypted. On Linux they are in the profile, and on macOS in WebKit's own folders in your Library. Other users cannot read them, but programs that you run can. On Android, other apps cannot read VYRE's folder, it is not in Google's backup, and uninstalling VYRE deletes it.

## Check a download

We publish VYRE only on [github.com/CF-Digital-AB/VYRE/releases](https://github.com/CF-Digital-AB/VYRE/releases). A developer artifact from Actions excludes CF Auth Pass. The official Windows packages include only a reviewed extension distribution.

**Checksum.** Each file has a `.sha256` file beside it on that page. Work out the checksum of your file and compare the two before you extract or run anything.

| System | Command |
| --- | --- |
| Windows, in PowerShell | `Get-FileHash <file>` |
| Linux | `sha256sum <file>` |
| macOS | `shasum -a 256 <file>` |

This finds a damaged file and a false one from another site. It does not establish who made the file, because somebody who can change the files on the page can change the checksums too.

**Statement from GitHub.** The checks below also find a file that was changed after it was built or published. They need [GitHub CLI](https://cli.github.com/) and a GitHub account.

If the release page says **Immutable**, GitHub has locked the files and signed a list of them. This works for every file, also the Windows setup program. Use the name of the release and of your file:

```sh
gh release verify-asset v0.10.0 VYRE-0.10.0-windows-x64-setup.exe --repo CF-Digital-AB/VYRE
```

In releases after 0.10.0-rc.2, the Linux and macOS packages and the program VYRE.exe also have a statement of which commit they were built from:

```sh
gh attestation verify VYRE-0.10.0-linux-x64.tar.gz --repo CF-Digital-AB/VYRE --source-ref refs/heads/main
```

On Windows, extract the ZIP and check VYRE.exe in it before you start it. The ZIP and the setup program as a whole have no such statement, because the extension is added after the public build. A statement tells where a file comes from. It does not promise that the program is free from faults.

**Android.** The APK has our own signature, and Android refuses an update that is signed by somebody else. The key is never in CI, so the statement from GitHub is about the APK as it was before we signed it. From the first release on, the SHA-256 of its certificate is in `tools/android-cert.sha256`. Compare it with what `apksigner verify --print-certs <file>` prints. An APK that ends with `-test` or `-steered` is for our own tests only. `-steered` takes orders from a computer with a cable, and a released APK does not.
