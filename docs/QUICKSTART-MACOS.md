# Start VYRE on macOS

VYRE needs macOS 15 or later and a Mac with Apple silicon. Extract the ZIP and move VYRE.app to Applications.

Preview builds are not signed with an Apple developer certificate, so macOS stops the first start. Compare the ZIP with its SHA-256 file. Then open VYRE once, open System Settings, choose Privacy & Security and click **Open Anyway** next to the message about VYRE.

- Press Cmd + L to enter a web address. Press Cmd + K to find a tab.
- Press Cmd + , for Settings: search engine, theme, tab position, language, memory and privacy.
- Press Cmd + Y for history. Press Cmd + F to find text in a page.
- Press Cmd + Shift + F for game mode, which gives the page the whole screen.
- Right-click a tab and choose **New folder with the tab** to create a folder. Double-click its name to rename it.
- Click the shield to pause filtering for a site.

## What differs from Windows

Extensions, and with them CF Auth Pass, work only on Windows.

## Local data

History, favorites, settings and tab information can contain personal data. They are in ~/Library/Application Support/VYRE. WebKit keeps cookies, sign-ins and cache in folders named se.cfdigital.vyre under ~/Library/WebKit, ~/Library/Caches and ~/Library/HTTPStorages. Clear them in Settings before you delete VYRE. Never attach a profile to an issue. Use --profil only for tests, with a new empty directory. VYRE then skips questions before it deletes data, and other programs that you run can give it orders. Do not use it for a second everyday profile.
