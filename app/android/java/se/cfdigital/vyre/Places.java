package se.cfdigital.vyre;

/**
 * Where everything in the window is. Every rectangle is worked out here and nowhere else. Nothing
 * here knows of Android, so PlacesTest can try every window on the computer. All in pixels.
 */
final class Places {
    static final class Box {
        int l, t, r, b;

        void set(int l, int t, int r, int b) {
            this.l = l;
            this.t = t;
            this.r = Math.max(l, r);
            this.b = Math.max(t, b);
        }

        int w() {
            return r - l;
        }

        int h() {
            return b - t;
        }
    }

    // What is known. Root fills it in before each work().
    float dp = 1;
    int w, h;
    /** What Android's bars and the camera take from each side. */
    int left, top, right, bottom;
    /** From the bottom of the window to the top of the keyboard, 0 without one. */
    int keyboard;
    /** The keyboard writes in a field of VYRE's own, so the toolbar rides on it. */
    boolean ours;
    /** This WebView does not know that a keyboard lies over it, so the page is made shorter. */
    boolean shorten;
    /** The page is seen while VYRE's own field is used: find. */
    boolean seen;
    /** The toolbar is folded, or about to be, and the page has the room it leaves. */
    boolean slim;
    /** The row of folders is there, and tabs are chosen that it can move. */
    boolean strip, picks;
    /** Only the page: game mode and full-screen video. */
    boolean alone;
    boolean leftHand;
    /** A line of text above the toolbar's row, for large text. */
    int extra;

    // What comes out.
    /** Under 480 dp high, as a phone on its side, and otherwise at least 600 dp wide. */
    boolean low, wide;
    /** The toolbar's height, when it is folded, and how far it moves between them. */
    int high, slimHigh, fold;
    final Box page = new Box(), over = new Box(), status = new Box(), folders = new Box(), screen = new Box(), dock = new Box(),
            row = new Box(), note = new Box(), sheet = new Box();
    /** Where the rows of a list go inside `screen`, from its left edge. */
    int listLeft, listRight;

    int px(float v) {
        return Math.round(v * dp);
    }

    void work() {
        low = h < px(480);
        wide = !low && w >= px(600);
        high = px(low ? 48 : 52) + extra;
        slimHigh = px(low ? 16 : bottom > px(40) ? 32 : 20);
        fold = high - slimHigh;

        int inside = w - left - right;
        // Down to below the window, so that nothing shows under it while it rides on the keyboard.
        int bar = h - (ours ? Math.max(bottom, keyboard) : bottom) - high;
        dock.set(0, bar, w, h + h / 2);
        int width = Math.min(inside, px(960));
        int x = left + (inside - width) / 2;
        row.set(x, 0, x + width, high);

        int foot = h - bottom - (slim ? slimHigh : high);
        // A screen over the page takes the keyboard, and the page behind it stays as it is.
        if (ours && seen) foot = bar;
        else if (!ours && shorten && keyboard > 0) foot = Math.min(foot + (slim ? slimHigh : high) + bottom, h - keyboard);
        if (alone) page.set(0, 0, w, shorten && !ours ? h - keyboard : h);
        else page.set(left, top, w - right, foot);
        over.set(0, 0, w, h - bottom - high);
        status.set(0, 0, w, alone ? 0 : top);

        int above = strip ? bar - px(48) : bar;
        folders.set(0, above, w, bar);
        screen.set(left, top, w - right, above);
        int rows = Math.min(screen.w(), px(640));
        listLeft = low ? (leftHand ? 0 : screen.w() - rows) : (screen.w() - rows) / 2;
        listRight = listLeft + rows;

        int gap = px(8), message = Math.min(inside - 2 * gap, px(560));
        x = left + (inside - message) / 2;
        // Over the row of folders and not over the lowest tab, which is the one that is closed next.
        int edge = alone ? h - bottom : picks ? above : bar;
        note.set(x, top, x + message, edge - (strip && !picks ? px(2) : gap));
        // A low window has no room to give away, and there the space beside or above a sheet is still enough to close it.
        sheet.set(left, top + px(low ? 16 : 56), w - right, h);
    }

    /** The left edge of something `width` wide that is kept at the thumb's side, and in the middle where nothing is near. */
    int near(int width) {
        if (width >= sheet.w()) return sheet.l;
        return leftHand ? sheet.l : sheet.r - width;
    }
}
