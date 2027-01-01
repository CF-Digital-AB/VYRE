package se.cfdigital.vyre;

import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.webkit.WebView.HitTestResult;
import android.widget.TextView;

/** The sheet for a link or picture that is held. */
final class Links {
    private Links() {}

    /** False leaves the finger to the page, and then text can be chosen. */
    static boolean held(Main m, Web w) {
        HitTestResult hit = w.getHitTestResult();
        int what = hit.getType();
        boolean link = what == HitTestResult.SRC_ANCHOR_TYPE || what == HitTestResult.SRC_IMAGE_ANCHOR_TYPE, image = what == HitTestResult.IMAGE_TYPE || what == HitTestResult.SRC_IMAGE_ANCHOR_TYPE;
        String other = what == HitTestResult.EMAIL_TYPE ? "mailto:" : what == HitTestResult.PHONE_TYPE ? "tel:" : null;
        if (!link && !image && other == null) return false;
        // A game needs the finger for itself.
        if (m.root.game()) return true;
        String extra = hit.getExtra() == null ? "" : hit.getExtra();
        w.requestFocusNodeHref(new Handler(Looper.getMainLooper(), x -> {
            String url = x.getData().getString("url"), text = x.getData().getString("title"), src = x.getData().getString("src");
            if (m.pages.seen(w)) open(m, w, other != null ? other + extra : link ? url == null || url.isEmpty() ? extra : url : "", image ? src == null || src.isEmpty() ? extra : src : "", Names.text(text, 300).trim());
            return true;
        }).obtainMessage());
        return true;
    }

    private static void open(Main m, Web w, String url, String src, String text) {
        // A page's own code in a link is nothing to copy or open.
        if (Names.scheme(url).equals("javascript")) url = "";
        if (url.isEmpty() && src.isEmpty()) return;
        m.look.feel(w, Look.HELD);
        String link = url, show = Names.text(link.isEmpty() ? src : link, 300);
        Sheet s = new Sheet(m, text.isEmpty() ? show : text);
        if (!text.isEmpty()) s.add(two(m.look.label(Look.ROW_STRONG, m.look.text, text)));
        s.add(two(m.look.label(Look.SMALL, m.look.muted, show)));
        if (!src.isEmpty()) {
            if (Names.web(src)) {
                s.row(R.drawable.i_copy, m.core.say("Kopiera bildens adress"), null, () -> Clip.copy(m, src, 1));
                s.row(R.drawable.i_share, m.core.say("Dela bilden"), null, () -> Clip.share(m, src));
                s.row(R.drawable.i_image, m.core.say("Öppna bilden i ny flik"), null, () -> m.core.turn(Core.line("open", src, "behind", w.id)));
            }
            s.row(R.drawable.i_download, m.core.say("Spara bilden"), null, () -> m.pages.loads.get(w, src));
            if (!link.isEmpty()) s.line();
        }
        if (!link.isEmpty()) {
            boolean web = Names.web(link);
            if (web) s.row(R.drawable.i_download, m.core.say("Ladda ned länk"), null, () -> m.pages.loads.get(w, link));
            s.row(R.drawable.i_share, m.core.say("Dela länk"), null, () -> Clip.share(m, link));
            s.row(R.drawable.i_copy, m.core.say("Kopiera länk"), null, () -> Clip.copy(m, link, 1));
            if (web && m.pages.canBePrivate()) s.row(R.drawable.i_private, m.core.say("Öppna i privat flik"), null, () -> m.core.turn(Core.line("open", link, "private", w.id)));
            if (web && !w.secret) s.row(R.drawable.i_plus, m.core.say("Öppna i ny flik"), null, () -> m.core.turn(Core.line("open", link, "behind", w.id)));
        }
        s.show();
    }

    private static TextView two(TextView v) {
        v.setMaxLines(2);
        v.setEllipsize(TextUtils.TruncateAt.END);
        return v;
    }
}
