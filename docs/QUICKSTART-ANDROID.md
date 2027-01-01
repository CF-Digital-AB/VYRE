# Start VYRE on Android

VYRE needs Android 10 or later and a 64-bit ARM processor, as most phones from 2019 and later have. If your phone says that the app is not compatible, it lacks one of the two. It also needs Android System WebView 111 or later, which Google Play keeps up to date. VYRE is not in Google Play. You download one file, an APK, and open it. Your phone will warn you more than once, and this page tells you what the warnings mean.

## Install

1. Open the [releases](https://github.com/CF-Digital-AB/VYRE/releases) in the browser on your phone and download `VYRE-<version>-android-arm64.apk`. Get it nowhere else.
2. Open the file from the message about the finished download, or from the **Downloads** folder in the Files app.
3. Android says that your phone may not install unknown apps from this source. Touch **Settings**, turn on **Allow from this source** and go back.
4. Touch **Install**, and then **Open**.
5. Turn **Allow from this source** off again. You find it under Settings, if you search for **Install unknown apps**. Otherwise the browser you used may go on asking to install other files.

The words differ a little between phones.

## What your phone warns about

- **Unknown apps.** Android says this about every app that does not come from a store. It knows nothing about VYRE in particular. The warning is right in general: a harmful APK can do real damage, so only install files from people you trust.
- **Google Play Protect** may say that it has not seen the app before and offer to scan it. Let it. The scan sends the app to Google, and nothing of what you do in VYRE. If Play Protect calls the app harmful, do not install it. Tell us.
- **Auto Blocker on Samsung phones** stops every app from outside the stores, and is often on. You find it under Settings, **Security and privacy**. You have to turn it off to install VYRE and to update it. Turn it on again each time. If you would rather leave it on, VYRE is not for that phone yet.
- **Verified developers.** Google has begun to ask that whoever makes an app has proved who they are, first in Brazil, Indonesia, Singapore and Thailand, and is extending this to all countries during 2027. If the release notes do not say that VYRE is registered, your phone may refuse the file or ask you to go a longer way, with a wait of a day.

VYRE asks for the camera, the microphone or your location only when a site wants them, and asks you first. Your answer holds while the tab stays on the site, or longer if you choose **Remember for**. It never asks to read your messages, contacts, notifications or files. If a file that is called VYRE asks for that, it is not VYRE.

## Check the file

You can skip this, but it is the only way to know that the file is ours before it is installed. Every release has the SHA-256 of the file beside it, and the release notes have the SHA-256 of our certificate. On a computer with the Android build tools:

```sh
sha256sum VYRE-<version>-android-arm64.apk
apksigner verify --print-certs VYRE-<version>-android-arm64.apk
```

Once VYRE is installed, Android does the second check by itself. It refuses an update that is signed by anybody else.

Files from our automatic builds whose names end with `-unsigned`, `-test` or `-steered` are not releases. Do not install them.

## Update

VYRE does not update itself and does not look for updates. Look at the releases now and then, and install the new file over the old one. Your tabs, folders, favorites and settings stay.

The part that shows web pages is **Android System WebView**, or **Chrome** on some phones. Google Play updates it, and that is what keeps you safe from harmful pages. Leave those updates on.

## Use VYRE

- Everything is at the bottom. Touch the field to search or to enter an address. Touch **+** for a new tab, and hold it for a private one.
- Touch the number for all your tabs. Swipe a tab to the side to close it. Hold a tab to choose several, and then **New folder**.
- Swipe the address field to the side to go to the tab beside.
- Touch the shield, or the warning sign, for what Shield has stopped. You can pause it there for the site you are on.
- The menu **•••** has Settings, history, favorites, downloads and game mode. In Settings you choose if your right or your left thumb holds the phone.
- To open links from other apps in VYRE, choose **Default browser** in Settings.

## What differs from VYRE on a computer

- There are no extensions, so CF Auth Pass is not there.
- There is no sync between your phone and your computer.
- Android ends apps when it needs the memory. VYRE then starts again with the same tabs and folders, in the same place on the page. What you had written in a form can be lost, and private tabs are gone.
- We have not tried films with DRM, such as Netflix.

## Local data

History, favorites, settings and tabs can contain personal data. They are in VYRE's own folder on the phone, where other apps cannot read them, and they are not in Google's backup. A new phone starts empty. **If you uninstall VYRE, all of it is deleted.** Files that you downloaded stay in the Download folder.

What the pages in private tabs save is deleted when you close the last private tab. If Android ends VYRE before that, it is deleted the next time VYRE starts. The sites, your employer or school and your network provider can still see what you do.

VYRE itself sends nothing to us or to anybody else. The sites you visit can see that you use VYRE, also in private tabs. What you type goes to the search engine you have chosen when you search. **Warn about dangerous sites** is on from the start, and with it Google Play services check addresses against Google's list of harmful pages. You can turn it off in Settings.
