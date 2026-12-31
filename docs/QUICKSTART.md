# Start VYRE on Windows x64

Extract the entire ZIP into a new folder. Launch VYRE.exe. Windows 11 with the current Microsoft Edge WebView2 Runtime is the tested configuration. Preview builds are unsigned. The interface in this snapshot is Swedish.

- Press Ctrl + L to enter a web address. Press Ctrl + K to find a tab.
- Press Alt + F to change the theme, tab position or memory policy.
- Right-click a tab and choose **Ny mapp med fliken** to create a folder.
- Press Ctrl + Shift + F to toggle game mode.
- Click the shield to pause filtering for a site.

## Passwords

The official package keeps CF Auth Pass in the tillagg folder next to VYRE.exe. Keep both together. The button next to the address bar opens the vault. On a fresh standard profile, use it to save logins and fill forms on HTTPS pages. The public developer ZIP omits the extension.

Private windows do not load extensions. Disabling an extension preserves its data. Removing it deletes its local data, including any vault. Back up important data first. Use a disposable vault to evaluate preview builds.

## Local data

The default profile is under %LOCALAPPDATA%\VYRE. History, favorites, settings and tab information can contain personal data. Never attach a profile or vault to an issue. Use --profil with a new empty directory for tests.
