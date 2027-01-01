# Start VYRE on Windows x64

There are two ways to start. The setup program installs VYRE for you alone, without administrator rights. The ZIP needs no installation: extract all of it into a new folder and launch VYRE.exe. Windows 11 with the current Microsoft Edge WebView2 Runtime is the tested configuration. Preview builds are unsigned. The interface follows the language of Windows when it is Swedish, English, Chinese or Indonesian. Change it in Settings.

- Press Ctrl + L to enter a web address. Press Ctrl + K to find a tab.
- Press Ctrl + , for Settings: search engine, theme, tab position, language, memory and privacy.
- Press Ctrl + H for history. Clear it by period at the top of the page.
- Right-click a tab and choose **New folder with the tab** to create a folder. Double-click its name to rename it.
- Press Ctrl + Shift + F to toggle game mode. The page gets the whole screen, and your other tabs are unloaded until you open them again.
- Click the shield to pause filtering for a site. The page loads again, so send or copy what you have written first.

## Setup program

Run the file that ends in `-setup.exe`. Choose whether VYRE should become the default browser and whether you want a shortcut on the desktop, then press **Install**. VYRE is placed in %LOCALAPPDATA%\Programs\VYRE and appears in the Start menu and under Installed apps.

The setup program is not signed yet. Windows SmartScreen may therefore say that it protected your PC, and it says the same about a false copy. Only use a file from https://github.com/CF-Digital-AB/VYRE/releases. Compare its checksum with the `.sha256` file on that page, and not with a number from another site, before you choose **More info** and **Run anyway**. In PowerShell, `Get-FileHash <file>` shows the checksum. There are [more ways to check](https://github.com/CF-Digital-AB/VYRE/blob/main/SECURITY.md#check-a-download).

VYRE does not update itself. Look for a newer version at https://github.com/CF-Digital-AB/VYRE/releases now and then, and run the newer setup program to update. If VYRE is open it is asked to close first. Your tabs come back if VYRE is set to open the tabs from last time, as it is from the start. Private windows are closed too, and their tabs are not saved.

Uninstall under Installed apps in the Windows settings. Your profile stays in %LOCALAPPDATA%\VYRE unless you select **Remove my data as well**.

## Keep the web engine up to date

Microsoft updates WebView2, the engine that shows web pages, by itself. A VYRE that is open keeps the old one, so restart VYRE now and then.

## Default browser

Windows only lets you choose the default browser yourself. VYRE opens the right page in the Windows settings, and you press **Set default** at the top of it. On Windows 10 you choose VYRE under **Web browser** instead. VYRE asks once. You can change your mind at any time in Settings, also when you use the ZIP.

VYRE.exe remembers the folder that it was in when you made the choice. If you move the ZIP edition, start it once from the new folder.

To remove the ZIP edition, first choose another default browser in the Windows settings. Then run `VYRE.exe --avinstallera` in its folder, and delete the folder. This takes VYRE out of the list of browsers. Your profile stays unless you select **Remove my data as well**.

## Passwords

The official package keeps CF Auth Pass in the tillagg folder next to VYRE.exe. Keep both together. The button next to the address bar opens the vault. On a fresh standard profile, use it to save logins, names, addresses and payment cards and fill them on HTTPS pages. It never saves the card security code. The public developer ZIP omits the extension.

Private windows do not load extensions. Disabling an extension preserves its data. Removing it deletes its local data, including any vault. Back up important data first. Use a disposable vault to evaluate preview builds.

When CF Auth Pass is off or missing, the web engine offers to save passwords itself. They stay in your VYRE profile. **Cookies, sign-ins and cache** in Settings deletes them, but not the vault of CF Auth Pass.

## Local data

The default profile is under %LOCALAPPDATA%\VYRE. History, favorites, settings and tab information can contain personal data. Never attach a profile or vault to an issue. Use --profil only for tests, with a new empty directory. VYRE then skips questions before it deletes data or adds an extension, and other programs that you run can give it orders. Do not use it for a second everyday profile.
