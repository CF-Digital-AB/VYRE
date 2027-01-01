# Start VYRE on macOS

VYRE needs macOS 15 or later and a Mac with Apple silicon. The newest macOS is the safest, see below. Extract the ZIP and move VYRE.app to Applications.

Preview builds are not signed with an Apple developer certificate, so macOS stops the first start, and it would stop a false copy in the same way. Only use a ZIP from https://github.com/CF-Digital-AB/VYRE/releases. Compare what `shasum -a 256 <file>` prints with the `.sha256` file on that page, and not with a number from another site. There are [more ways to check](https://github.com/CF-Digital-AB/VYRE/blob/main/SECURITY.md#check-a-download). Then open VYRE once, open System Settings, choose Privacy & Security and click **Open Anyway** next to the message about VYRE.

- Press Cmd + L to enter a web address. Press Cmd + K to find a tab.
- Press Cmd + , for Settings: search engine, theme, tab position, language, memory and privacy.
- Press Cmd + Y for history. Press Cmd + F to find text in a page.
- Press Cmd + Shift + F for game mode, which gives the page the whole screen and unloads your other tabs until you open them again.
- Right-click a tab and choose **New folder with the tab** to create a folder. Double-click its name to rename it.
- Click the shield to pause filtering for a site. The page loads again, so send or copy what you have written first.

## Stay up to date

WebKit shows the web pages, and VYRE uses the one that comes with macOS. Use the newest macOS. On macOS 15 and 26, Apple can repair WebKit through an update of Safari, and VYRE does not get that one. Safari can then be safe while VYRE is not.

VYRE does not update itself. Look for a newer version at https://github.com/CF-Digital-AB/VYRE/releases now and then, and replace VYRE.app with it.

## What differs from Windows

Extensions, and with them CF Auth Pass, work only on Windows. VYRE does not suggest names and addresses in forms here.

## Local data

History, favorites, settings and tab information can contain personal data. They are in ~/Library/Application Support/VYRE. WebKit keeps cookies, sign-ins and cache in folders named se.cfdigital.vyre under ~/Library/WebKit, ~/Library/Caches and ~/Library/HTTPStorages. Clear them in Settings before you delete VYRE. Never attach a profile to an issue. Use --profil only for tests, with a new empty directory. VYRE then skips questions before it deletes data, and other programs that you run can give it orders. Do not use it for a second everyday profile.
