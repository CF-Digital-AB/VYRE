package se.cfdigital.vyre;

import android.view.View;

/** Finds text on the page. The page stays, and the toolbar becomes the field. */
final class Find extends Screen implements Typed {
    Find(Main m) {
        super(m);
    }

    @Override View view() {
        return null;
    }

    @Override String name() {
        return m.core.say("Hitta på sidan");
    }

    @Override void dock(Dock d) {
        d.field("", name(), this);
    }

    @Override public void typed(String text) {
        if (m.pages.front() != null) m.pages.front().findAllAsync(text);
    }

    @Override public void go(String text) {
        if (m.pages.front() != null) m.pages.front().findNext(true);
    }

    @Override void closed() {
        if (m.pages.front() != null) m.pages.front().clearMatches();
    }
}
