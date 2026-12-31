# Start VYRE on Linux

VYRE uses GTK 3 and WebKitGTK 4.1 from your distribution. Ubuntu 24.04, Debian 13, Fedora 40 and later have versions that are new enough. The x64 program needs a processor with AVX2, which most have had since 2013 to 2015. Preview builds are unsigned. Compare the archive with its SHA-256 file.

```sh
sudo apt install libwebkit2gtk-4.1-0 gstreamer1.0-plugins-good    # Ubuntu and Debian
sudo dnf install webkit2gtk4.1 gstreamer1-plugins-good            # Fedora
```

Extract the archive and run `./vyre` in the folder. To get VYRE in the menu of your desktop, run this in the same folder:

```sh
install -Dm755 vyre ~/.local/bin/vyre
install -Dm644 vyre.png ~/.local/share/icons/hicolor/256x256/apps/vyre.png
install -Dm644 vyre.desktop ~/.local/share/applications/vyre.desktop
```

The menu finds the program when `~/.local/bin` is in the PATH of your desktop. Log out and in again if the folder is new.

- Press Ctrl + L to enter a web address. Press Ctrl + K to find a tab.
- Press Ctrl + , for Settings: search engine, theme, tab position, language, memory and privacy.
- Press Ctrl + H for history. Press Ctrl + F to find text in a page.
- Right-click a tab and choose **New folder with the tab** to create a folder. Double-click its name to rename it.
- Click the shield to pause filtering for a site.

## What differs from Windows

Extensions, and with them CF Auth Pass, work only on Windows. Videos that need DRM do not play. Other video formats need the GStreamer plugins of your distribution.

## Local data

History, favorites, settings and tab information can contain personal data. Never attach a profile to an issue. Use --profil with a new empty directory for tests.
