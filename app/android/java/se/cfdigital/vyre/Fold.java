package se.cfdigital.vyre;

/**
 * How far the toolbar is folded, 0 to 1. It starts after 16 dp down and turns after 8 dp up, and
 * between the ends it follows the finger. The page grows once, when the folding starts, and
 * shrinks once, when the toolbar has come to rest. Knows nothing of Android, see PlacesTest.
 */
final class Fold {
    /** How far, and whether the page has the room. */
    float at;
    boolean slim;
    /** A finger has moved the page since it was opened. Before that it only finds its place. */
    private boolean touched;
    private boolean down;
    private float run;
    private long grown = -1000;
    /** How far down the page went before it got the room, and how much it gets. */
    private int most, more;

    /** The finger is on the page, or has left it. */
    void finger(boolean down) {
        this.down = down;
        if (down) touched = true;
    }

    /** Back to the whole toolbar at once: another page, or a screen. */
    void open() {
        at = 0;
        slim = false;
        touched = false;
        run = 0;
    }

    /**
     * The page has moved `by` pixels and stands at `y`, and `most` is as far down as it goes. `room` is how
     * far the toolbar moves and `dp` how many pixels a dp is. True when the page's height is to change.
     */
    boolean scrolled(int y, int by, int most, int room, float dp, long now) {
        if (!touched || by == 0) return false;
        // A page near its end is pushed up when it gets more room. That is not a finger. On a slow phone it takes
        // long, but the page stands at its end afterwards, and there no finger that goes up can leave it.
        if (by < 0 && at > 0 && (now - grown < 250 || most - y <= 1)) return false;
        if (run > 0 != by > 0) run = 0;
        float before = run;
        run += by;
        float first = 16 * dp, turn = -8 * dp;
        float move = by;
        if (at == 0) {
            if (y <= 0 || run <= first) return false;
            move = run - Math.max(before, first);
        } else if (at == 1) {
            if (run >= turn) return false;
            move = run - Math.min(before, turn);
        }
        at = Math.max(0, Math.min(1, at + move / Math.max(1, room)));
        if (at == 0 || slim) return false;
        slim = true;
        grown = now;
        this.most = most;
        more = room;
        return true;
    }

    /**
     * Nothing has happened for a while: where to go, or -1 while a finger is still there. At the end
     * of the page any folding goes all the way, or the last of the page would be covered again.
     */
    float rest(int y, int most) {
        if (down) return -1;
        // As long as the page goes as far down as before, it has not got its room yet, and the end is that much nearer.
        boolean end = most - y <= (slim && most == this.most ? more : 1);
        return at > (end ? 0 : .5f) && y > 0 ? 1 : 0;
    }

    /** It has come to rest. True when the page's height is to change. */
    boolean rested(float end) {
        at = end;
        run = 0;
        // What the page does by itself now, because its height changes, is nobody's scrolling.
        touched = down;
        boolean shrink = end == 0 && slim;
        if (end == 0) slim = false;
        return shrink;
    }
}
