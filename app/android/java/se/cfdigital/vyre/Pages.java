package se.cfdigital.vyre;

import android.content.Intent;
import android.content.pm.PackageInfo;
import android.graphics.Bitmap;
import android.view.View;
import android.webkit.WebView;
import android.widget.FrameLayout;
import androidx.webkit.ProfileStore;
import androidx.webkit.WebViewFeature;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/** Every loaded page. A tab without a WebView is only a line in the core. */
final class Pages implements Part {
    private static final String SECRET = "privat-";
    private final Main m;
    private final FrameLayout box;
    private final Map<Long, Web> all = new HashMap<>();
    private Web front;
    private String secret;

    Pages(Main m) {
        this.m = m;
        box = new FrameLayout(m);
        // What a session that ended badly has left.
        if (canBePrivate()) for (String name : ProfileStore.getInstance().getAllProfileNames()) if (name.startsWith(SECRET)) ProfileStore.getInstance().deleteProfile(name);
    }

    /** Where the pages are. Root gives it its place, and it never gets any insets. */
    View view() {
        return box;
    }

    /** The page on show. Null on the start page and where a page did not open. */
    Web front() {
        return front;
    }

    boolean canBePrivate() {
        return WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE);
    }

    /** The name and version of what draws the pages. */
    String engine() {
        PackageInfo p = WebView.getCurrentWebViewPackage();
        return p == null ? "" : p.applicationInfo.loadLabel(m.getPackageManager()) + " " + p.versionName;
    }

    @Override public boolean order(String[] p) {
        if (p[0].equals("guard")) {
            for (Web w : all.values()) w.scripts();
            return true;
        }
        if (p[0].equals("clean")) {
            if (secret != null) ProfileStore.getInstance().deleteProfile(secret);
            secret = null;
            return true;
        }
        if (p.length < 2) return false;
        long id;
        try {
            id = Long.parseLong(p[1]);
        } catch (NumberFormatException e) {
            return false;
        }
        if (p[0].equals("make")) {
            boolean hidden = p[2].equals("1");
            if (hidden && secret == null) secret = SECRET + UUID.randomUUID();
            Web w = new Web(m, id, hidden ? secret : null, p[3].equals("1"));
            w.setVisibility(View.INVISIBLE);
            box.addView(w);
            all.put(id, w);
            return true;
        }
        Web w = all.get(id);
        switch (p[0]) {
            case "front":
                front = w;
                for (Web o : all.values()) o.setVisibility(o == w ? View.VISIBLE : View.INVISIBLE);
                if (w != null) w.onResume();
                return true;
            case "shield": if (w != null) w.shield(p[2].equals("1")); return true;
            case "load": if (w != null) w.loadUrl(p[2]); return true;
            case "hide": if (w != null) w.onPause(); return true;
            case "sleep": return true;
            case "wake": return true;
            case "drop": if (w != null) drop(w); return true;
            case "step": if (w != null) w.goBackOrForward(Integer.parseInt(p[2])); return true;
            case "reload": if (w != null) w.reload(); return true;
            case "stop": if (w != null) w.stopLoading(); return true;
            case "place": if (w != null) w.scrollTo(0, Integer.parseInt(p[2])); return true;
            default: return false;
        }
    }

    private void drop(Web w) {
        all.values().remove(w);
        if (front == w) front = null;
        box.removeView(w);
        w.end();
    }

    /** The core has started again and knows of none of them. */
    void dropAll() {
        for (Web w : all.values().toArray(new Web[0])) drop(w);
    }

    @Override public void draw(String what) {
        if (what.equals("app")) for (Web w : all.values()) w.look();
    }

    /** The app has been left or is back. */
    void away(boolean away) {
        if (front == null) return;
        if (away) front.onPause();
        else front.onResume();
    }

    /** Tells the core how far down the page on show is, before it is saved. */
    void places() {
        if (front != null) m.core.turn(Core.line("!place", front.id, front.getScrollY()));
    }

    /** A site's own picture, 48 x 48. Null when it has none, and always for private tabs. */
    Bitmap face(String host) {
        return null;
    }

    /** Full-screen video: tells the page to leave it, and the page then takes its view away. */
    void leaveFull() {}

    /** Android's print view for the page on show. */
    void print() {}

    /** The answers to what this part has asked Android. Request numbers below 100 are its own. */
    void result(int request, int result, Intent data) {}

    void allowed(int request, String[] names, int[] results) {}
}
