package se.cfdigital.vyre;

import android.os.Handler;
import android.os.Looper;
import android.view.View;

/** Finds text on the page. The page stays, and the toolbar becomes the field. */
final class Find extends Screen implements Typed {
    private final Handler clock = new Handler(Looper.getMainLooper());
    private final Web web;
    private final int page;
    private String text = "";
    private Dock dock;

    Find(Main m) {
        super(m);
        web = m.pages.front();
        page = web == null ? 0 : web.opened;
        if (web != null) web.setFindListener((at, count, done) -> tell(at, count, done));
    }

    @Override View view() {
        return null;
    }

    @Override String name() {
        return m.core.say("Hitta på sidan");
    }

    @Override void dock(Dock d) {
        dock = d;
        d.field(text, name(), this);
        if (!text.isEmpty()) look();
    }

    @Override public void typed(String s) {
        text = s;
        clock.removeCallbacksAndMessages(null);
        // A long page takes its time, and the next letter is already on its way.
        clock.postDelayed(this::look, 100);
    }

    private void look() {
        if (web == null || ended()) return;
        if (text.isEmpty()) {
            web.clearMatches();
            dock.found("", null, null);
        } else {
            web.findAllAsync(text);
        }
    }

    private void tell(int at, int count, boolean done) {
        if (m.root.screen() != this || text.isEmpty()) return;
        if (count > 0) dock.found(m.core.say("%1 av %2", at + 1, count), () -> web.findNext(false), () -> web.findNext(true));
        else if (done) dock.found(m.core.say("Inget hittades"), null, null);
    }

    @Override public void go(String s) {
        if (web != null && !ended() && !text.isEmpty()) web.findNext(true);
    }

    /** Another page is shown, in this tab or another. */
    private boolean ended() {
        return m.pages.front() != web || web != null && web.opened != page;
    }

    @Override void draw(String what) {
        if (ended()) clock.post(() -> {
            if (m.root.screen() == this) m.root.screen(null);
        });
    }

    @Override void closed() {
        clock.removeCallbacksAndMessages(null);
        if (web == null) return;
        web.setFindListener(null);
        if (m.pages.front() == web) web.clearMatches();
    }
}
