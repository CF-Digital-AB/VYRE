# Security

VYRE 0.10.0 is a development preview. It has no production signing or automatic update channel. Keep the web engine up to date and use disposable accounts. Windows updates WebView2, macOS updates WebKit with the system, on Linux your distribution updates WebKitGTK, and on Android Google Play updates Android System WebView or Chrome. The bundled extension has only been checked with synthetic vaults in this project.

Please do not publish exploits, passwords, browsing profiles or vault exports in issues. If GitHub shows **Report a vulnerability** under this repository's Security tab, use that private channel. Otherwise, ask a maintainer for a private channel without disclosing sensitive details.

Include the version, operating system, runtime, affected component and the smallest reproduction using invented data. Report CF Auth Pass issues to the extension maintainer separately. Never upload an extension distribution or vault to this repository.

## Local data

Bookmarks, tab records and history may be readable in the user profile. Clearing history for a period removes those lines from VYRE's log and empties the engine's own visited list. Backups you have made are unaffected. Clearing site data is designed to preserve extension storage. Removing an extension deletes that extension's local data. Disable it if you want to retain the vault. Private windows skip extensions.

## Releases

A developer artifact from Actions excludes CF Auth Pass. Official packages include only a reviewed extension distribution. Compare the ZIP with its published SHA-256 checksum before extraction. A checksum detects accidental changes and does not establish publisher identity.

Android requires a signature. Releases are signed with a key that CI never has, and the SHA-256 of its certificate is kept in `tools/android-cert.sha256` from the first one on. An APK that ends with `-test` or `-steered` is for our own tests only. `-steered` takes orders from a computer with a cable, and a released APK does not.
