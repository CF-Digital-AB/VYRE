package se.cfdigital.vyre;

import android.view.View;
import android.widget.FrameLayout;

/** Everything that is a list or stands in a page's place. Opens the screens. */
final class Lists implements Part {
    private final Main m;
    private final FrameLayout over;
    private final Start start;
    private final Wrong wrong;

    Lists(Main m) {
        this.m = m;
        start = new Start(m);
        wrong = new Wrong(m);
        over = new FrameLayout(m);
        over.addView(start);
        over.addView(wrong);
    }

    /** Lies over the page: the start page, or why a page did not open. Not there at all over a page. */
    View over() {
        return over;
    }

    @Override public boolean order(String[] p) {
        if (p[0].equals("screen")) {
            if (p[1].equals("page")) m.root.screen(null);
            else open(p[1]);
            return true;
        }
        if (p[0].equals("options")) {
            Tabs.options(m, Long.parseLong(p[1]));
            return true;
        }
        return false;
    }

    @Override public void draw(String what) {
        String state = m.tab.getOrDefault("state", "start");
        over.setVisibility(state.equals("start") || state.equals("wrong") ? View.VISIBLE : View.GONE);
        start.setVisibility(state.equals("start") ? View.VISIBLE : View.GONE);
        wrong.setVisibility(state.equals("wrong") ? View.VISIBLE : View.GONE);
        if (what.equals("app") || what.equals("page") || what.equals("marks")) {
            if (state.equals("start")) start.draw();
            if (state.equals("wrong")) wrong.draw();
        }
    }

    /** tabs, setup, past, marks or loads. */
    void open(String screen) {
        switch (screen) {
            case "tabs": m.root.screen(new Tabs(m)); break;
            case "setup": m.root.screen(new Setup(m)); break;
            case "past": m.root.screen(new Past(m)); break;
            case "marks": m.root.screen(new Marks(m)); break;
            case "loads": m.root.screen(new Files(m)); break;
            default: break;
        }
    }

    /** The tabs button. */
    void toggleTabs() {
        if (m.root.screen() instanceof Tabs) m.root.screen(null);
        else open("tabs");
    }

    /** A new tab with the field open. */
    void newTab(boolean secret) {
        m.root.screen(null);
        m.core.turn(Core.line("new", secret ? 1 : 0));
        edit("");
    }

    /** The address of the tab on show, or a new search. */
    void edit(String text) {
        m.root.screen(new Typing(m, text));
    }
}
