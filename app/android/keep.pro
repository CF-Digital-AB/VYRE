# Blood finds these by name.
-keepclasseswithmembers,includedescriptorclasses class se.cfdigital.vyre.** { native <methods>; }
-dontobfuscate
-keepattributes SourceFile,LineNumberTable
# Only WebViewAssetLoader uses this class of androidx.core, and VYRE does not use WebViewAssetLoader.
-dontwarn androidx.core.util.Pair
# Annotations that only tools read.
-dontwarn androidx.annotation.**
-dontwarn org.jspecify.annotations.**
