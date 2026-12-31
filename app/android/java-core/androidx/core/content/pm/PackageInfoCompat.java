package androidx.core.content.pm;

import android.content.pm.PackageInfo;

/** The only part of androidx.core that androidx.webkit needs. Android has had it itself since API 28. */
public final class PackageInfoCompat {
    private PackageInfoCompat() {}
    public static long getLongVersionCode(PackageInfo info) { return info.getLongVersionCode(); }
}
