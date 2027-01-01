# VYRE notices

Copyright © 2026 CF Digital AB and VYRE contributors.

This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. If a copy of the MPL was not distributed with this file, You can obtain one at https://mozilla.org/MPL/2.0/.

This notice applies to the original VYRE files in this repository. Source and changes are available at [CF-Digital-AB/VYRE](https://github.com/CF-Digital-AB/VYRE). The LICENSE file contains the full terms. When you distribute a modified executable, tell recipients where to get the corresponding covered source, including your changes.

## Names and artwork

CF Digital AB reserves the VYRE, CF Digital AB and CF Auth Pass names and logos as brand identifiers. The source license grants no trademark rights. You may refer to VYRE accurately, preserve attribution and describe compatibility. Use your own name and logo for an unofficial distribution unless you have permission to use our branding. Do not imply endorsement. This policy does not limit rights granted under applicable law.

## Components with separate terms

The Windows host uses Microsoft's WebView2 Runtime. The runtime is installed separately. WebView2 loader and Blood notices accompany the executable in the notices folder and are available under app/vendor in the source tree. Their respective licenses apply.

app/src/suffixes.blood is made from the [Public Suffix List](https://publicsuffix.org/), which is subject to the terms of the Mozilla Public License, v. 2.0. The file names the version it comes from.

The Linux version uses GTK, WebKitGTK, Cairo and Pango from your distribution, and the macOS version uses WebKit and other frameworks that are part of macOS. VYRE does not include copies of them.

The Android version uses Android's own framework and Android System WebView, which are part of the phone. The APK includes androidx.webkit by the Android Open Source Project under the Apache License 2.0. The license is under app/vendor in the source tree, and the APK has the terms of all its parts in `assets/licences.txt`.

CF Auth Pass is a separate proprietary Chrome extension by CF Digital AB. Official portable bundles include its compiled distribution. Its source project, build tools and development files are outside this repository. No permission to redistribute that extension is granted by VYRE's MPL license. The browser builds without it. The extension contains open source code. Its licenses are in `CF-Auth-Pass-NOTICES.txt` in the notices folder of the Windows packages and under app/vendor in the source tree.
