package se.cfdigital.vyre;

import android.view.View;
import java.util.List;

/** One of VYRE's own pages: a large title so far down that the first row is near the thumb, and rows under it. */
abstract class Own extends Screen implements Owner {
    static final long TITLE = -1, NOTHING = -2, MORE = -3;
    final Rows rows;
    /** The title is out of sight, so the toolbar has it. Null before the first look. */
    private Boolean gone;

    Own(Main m) {
        super(m);
        rows = new Rows(m, this, false);
        rows.keys();
        rows.watch(() -> {
            boolean now = rows.scrolled() > rows.tall(0) - m.look.dp(40);
            if (gone != null && now == gone) return;
            gone = now;
            m.root.dock.named(now);
        });
    }

    /** The rows under the title. */
    abstract List<Item> items();

    /** It has a field open, and the title makes room. */
    boolean narrow() {
        return false;
    }

    final void fill(boolean animate) {
        List<Item> out = items();
        Item title = new Item(Item.TITLE, TITLE, name());
        title.tall = narrow() ? m.look.dp(72) : Item.PAGE;
        out.add(0, title);
        rows.show(out, animate);
    }

    @Override final View view() {
        return rows;
    }

    /** What makes it fill its rows again. */
    boolean news(String what) {
        return false;
    }

    @Override void draw(String what) {
        if (what.equals("app")) rows.colours();
        if (what.equals("app") || news(what)) rows.later(() -> fill(!what.equals("app")));
        if (what.equals("faces")) rows.again();
    }

    /** A number for a row that stays the same for the same text, and is never one of the small ones above. */
    static long number(String s) {
        long n = 1125899906842597L;
        for (int i = 0; i < s.length(); i++) n = 31 * n + s.charAt(i);
        return n & 0x3fffffffffffffffL | 1L << 40;
    }

    /** Closes the page and lets the tab on show do something. */
    final void leave(String command) {
        m.root.screen(null);
        m.core.turn(command);
    }

    final void go(Object url) {
        leave(Core.line("go", m.tab.get("id"), url));
    }
}
