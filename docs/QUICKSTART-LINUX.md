# Start VYRE on Linux

VYRE uses GTK 3 and WebKitGTK 4.1 from your distribution. Use a distribution that still gets security updates, for example Ubuntu 24.04, Debian 13 or a Fedora that is still supported. The x64 program needs a processor with AVX2, which most have had since 2013 to 2015.

Preview builds are unsigned. Only use an archive from https://github.com/CF-Digital-AB/VYRE/releases. Compare what `sha256sum <file>` prints with the `.sha256` file on that page, and not with a number from another site. There are [more ways to check](https://github.com/CF-Digital-AB/VYRE/blob/main/SECURITY.md#check-a-download).

```sh
sudo apt install libwebkit2gtk-4.1-0 gstreamer1.0-plugins-good bubblewrap xdg-dbus-proxy    # Ubuntu and Debian
sudo dnf install webkit2gtk4.1 gstreamer1-plugins-good bubblewrap xdg-dbus-proxy            # Fedora
```

Extract the archive and run this in the folder:

```sh
./install.sh
```

VYRE is placed in `~/.local/bin` and in the menu of your desktop, for you alone. The script asks before it turns on the sandbox in Ubuntu, which needs sudo, and before it makes VYRE your default browser. `./install.sh --remove` removes VYRE and keeps your profile.

You can also start `./vyre` in the folder without installing it. In Ubuntu, web pages then run without the sandbox, because the profile below only fits the installed VYRE.

## Stay up to date

WebKitGTK shows the web pages, and your distribution repairs it. Install the updates of your distribution and restart VYRE afterwards.

VYRE does not update itself. Look for a newer version at https://github.com/CF-Digital-AB/VYRE/releases now and then, and run the script of the newer archive.

## Turn on the sandbox in Ubuntu

The sandbox keeps a hostile web page away from your files. Ubuntu 23.10 and later stop programs from making one unless they have an AppArmor profile. The script above offers to install one, and you can run it again to get the question back. To do it yourself, install VYRE with the script first. Then run this in the folder that you extracted, where `vyre.apparmor` is:

```sh
sudo install -m644 vyre.apparmor /etc/apparmor.d/vyre
sudo apparmor_parser -r /etc/apparmor.d/vyre
```

The profile fits a home folder directly under `/home`. If yours is somewhere else, or if `~/.local/bin` is a link, first change the path on the line that starts with `profile vyre` in `vyre.apparmor` to what `readlink -f ~/.local/bin/vyre` prints.

The profile lets the file `~/.local/bin/vyre` make a sandbox, for every user of the computer. That file is yours, so another program that you run could put itself there and get the same right. This is a small risk compared with visiting web pages without a sandbox.

If the sandbox does not work, VYRE still starts, and tells you so in the address bar each time. Do not visit sites you do not trust until it is on.

## Use VYRE

- Press Ctrl + L to enter a web address. Press Ctrl + K to find a tab.
- Press Ctrl + , for Settings: search engine, theme, tab position, language, memory and privacy.
- Press Ctrl + H for history. Press Ctrl + F to find text in a page.
- Right-click a tab and choose **New folder with the tab** to create a folder. Double-click its name to rename it.
- Click the shield to pause filtering for a site. The page loads again, so send or copy what you have written first.

## What differs from Windows

Extensions, and with them CF Auth Pass, work only on Windows. VYRE does not suggest names and addresses in forms here. Videos that need DRM do not play. Other video formats need the GStreamer plugins of your distribution.

## Local data

History, favorites, settings and tab information can contain personal data. Never attach a profile to an issue. Use --profil only for tests, with a new empty directory. VYRE then skips questions before it deletes data, and other programs that you run can give it orders. Do not use it for a second everyday profile.
