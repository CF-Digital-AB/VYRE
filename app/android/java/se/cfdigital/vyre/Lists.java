package se.cfdigital.vyre;

import android.view.View;
import android.widget.FrameLayout;

/** Everything that is a list or stands in a page's place. Opens the screens. */
final class Lists implements Part {
    final Tabs.Place place = new Tabs.Place();
    private final Main m;
    private final FrameLayout over;
    private final Start start;
    private final Wrong wrong;

    Lists(Main m) {
        this.m = m;
        start = new Start(m);
        wrong = new Wrong(m);
        over = new FrameLayout(m);
        // The landscape goes on behind a camera at the side.
        over.setClipToPadding(false);
        over.setClipChildren(false);
        over.addView(start);
        over.addView(wrong);
    }

    /** Lies over the page: the start page, or why a page did not open. Not there at all over a page. */
    View over() {
        return over;
    }

    @Override public boolean order(String[] p) {
        if (p[0].equals("screen") && p.length > 1) {
            if (p[1].equals("page")) m.root.screen(null);
            else open(p[1]);
            return true;
        }
        if (p[0].equals("options") && p.length > 1) {
            Tabs.options(m, Long.parseLong(p[1]), true);
            return true;
        }
        return false;
    }

    @Override public void draw(String what) {
        String state = m.tab.getOrDefault("state", "start");
        over.setVisibility(state.equals("start") || state.equals("wrong") ? View.VISIBLE : View.GONE);
        start.setVisibility(state.equals("start") ? View.VISIBLE : View.GONE);
        wrong.setVisibility(state.equals("wrong") ? View.VISIBLE : View.GONE);
        boolean all = what.equals("app") || what.equals("page");
        if (state.equals("start") && (all || what.equals("marks"))) start.draw();
        if (state.equals("start") && what.equals("faces")) start.faces();
        if (state.equals("wrong") && all) wrong.draw();
    }

    /** tabs, setup, past, marks or loads. */
    void open(String screen) {
        Screen s = switch (screen) {
            case "tabs" -> new Tabs(m);
            case "setup" -> new Setup(m);
            case "past" -> new Past(m);
            case "marks" -> new Marks(m);
            case "loads" -> new Files(m);
            default -> null;
        };
        if (s != null) m.root.screen(s);
    }

    /** The tabs button. */
    void toggleTabs() {
        if (m.root.screen() instanceof Tabs) m.root.screen(null);
        else open("tabs");
    }

    /** A new tab with the field open. In the overview it comes into the folder that is being looked at. */
    void newTab(boolean secret) {
        newTab(secret, !secret && m.root.screen() instanceof Tabs t ? t.unfolded() : 0);
    }

    void newTab(boolean secret, long folder) {
        String before = m.tab.get("id");
        m.core.turn(Core.line("new", secret ? 1 : 0, folder));
        // Without a WebView that keeps private tabs apart there is none, and the core has said so.
        if (!m.tab.getOrDefault("id", "").equals(before)) edit("");
    }

    /** The address of the tab on show, or a new search. */
    void edit(String text) {
        m.root.screen(new Typing(m, text));
    }

    /** What a held favourite, visit or the like can also do. */
    void others(Sheet s, String url) {
        s.row(R.drawable.i_private, m.core.say("Öppna i privat flik"), null, () -> away(Core.line("open", url, "private", m.tab.get("id"))));
        s.row(R.drawable.i_plus, m.core.say("Öppna i ny flik"), null, () -> away(Core.line("open", url, "front", m.tab.get("id"))));
    }

    private void away(String command) {
        m.root.screen(null);
        m.core.turn(command);
    }
}
