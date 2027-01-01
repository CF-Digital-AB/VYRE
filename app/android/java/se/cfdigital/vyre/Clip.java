package se.cfdigital.vyre;

import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Intent;
import android.os.Build;

/** Copying, and Android's sheet for sharing. */
final class Clip {
    private Clip() {}

    /** `links` is how many addresses there are in it, for the message on phones that say nothing themselves. */
    static void copy(Main m, String text, int links) {
        ClipData c = ClipData.newPlainText("", text);
        // Android then leaves the text out of the picture that it shows of what was copied.
        if (Build.VERSION.SDK_INT >= 33 && m.look.secret) {
            android.os.PersistableBundle quiet = new android.os.PersistableBundle();
            quiet.putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true);
            c.getDescription().setExtras(quiet);
        }
        m.getSystemService(ClipboardManager.class).setPrimaryClip(c);
        if (Build.VERSION.SDK_INT < 33) m.root.note(links == 1 ? m.core.say("Länken kopierades") : m.core.say("%1 länkar kopierades", links), null, null);
    }

    static void share(Main m, String text) {
        try {
            m.startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null));
        } catch (RuntimeException e) {
            // Too long a text for Android to carry, or no app at all.
            android.util.Log.w("VYRE", "Nothing to share with");
        }
    }

    /** Whether a link seems to have been copied. Only looks at what kind it is, so Android tells nobody that VYRE has read it. */
    static boolean hasLink(Main m) {
        ClipDescription d = m.getSystemService(ClipboardManager.class).getPrimaryClipDescription();
        if (d == null || !d.hasMimeType("text/*")) return false;
        return Build.VERSION.SDK_INT < 31 || d.getClassificationStatus() != ClipDescription.CLASSIFICATION_COMPLETE
                || d.getConfidenceScore(android.view.textclassifier.TextClassifier.TYPE_URL) >= .7f;
    }

    /** What was copied. Only after the user has asked for it. */
    static String text(Main m) {
        ClipData c = m.getSystemService(ClipboardManager.class).getPrimaryClip();
        CharSequence s = c == null || c.getItemCount() == 0 ? null : c.getItemAt(0).getText();
        return s == null ? "" : s.toString();
    }
}
