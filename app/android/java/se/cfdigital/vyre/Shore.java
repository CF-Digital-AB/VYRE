package se.cfdigital.vyre;

/**
 * Where everything on the start page is, so that no name ever lies on a hill or a tree. Nothing here
 * knows of Android, so ShoreTest can try every window on the computer. All in pixels.
 */
final class Shore {
    // What is known.
    float dp = 1;
    /** The place above the toolbar, with the status bar, and how high that bar is. */
    int w, h, status;
    /** The height of one row of favourites and how many there are. Without any it is a text. */
    int row, rows;
    /** The height of the card, 0 for none. */
    int card;
    /** How much larger than usual the text is. */
    float text = 1;
    boolean clock;
    /** A phone on its side. */
    boolean low;

    // What comes out.
    /** Where the clock and the date stand. `big` is the size of the clock, and 0 when there is no room for it. */
    float big, clockAt, dateAt;
    /** The rows that there is room for, and their upper edge. */
    int shown, top;
    /** The waterline, the height that the hills are measured from, and their size. */
    float shore, base, high, wide, aside;

    private float px(float v) {
        return v * dp;
    }

    void work() {
        shown = rows;
        float block = block(), sky = sky(clock ? 64 : 0);
        high = most(block, sky);
        if (low) {
            // The favourites stand in the sky, and the hills end below them.
            sky = status + px(16) + (rows > 0 ? row : px(40));
            shore = h * .80f;
            high = Math.max(0, Math.min(Math.min(h * .30f, px(300)), (shore - sky) / .6f));
            top = status + Math.round(px(8));
        } else {
            if (high < px(96) && shown > 1) {
                shown = 1;
                block = block();
                high = most(block, sky);
            }
            if (high < px(96) && clock) {
                sky = sky(44);
                high = most(block, sky);
            }
            if (high < px(96) && clock) {
                sky = sky(0);
                high = most(block, sky);
            }
            high = Math.max(0, high);
            shore = Math.min(h * .56f, h - block - high * .42f - px(8));
            top = Math.round(h - block + (shown > 0 ? 0 : px(8)));
        }
        base = shore + high * .32f;
        wide = Math.max(w, high * 3);
        aside = wide > w ? Math.max(w - wide, Math.min(0, -(wide * .77f - w * .66f))) : 0;
    }

    /** What is kept free above the toolbar. */
    private float block() {
        return (shown > 0 ? shown * row + px(16) : px(56) * text + px(16)) + (card > 0 ? card + px(24) : 0);
    }

    /** Puts the clock in its place and says where the sky under it begins. */
    private float sky(float size) {
        big = low ? 0 : size;
        if (big == 0) return status + px(16);
        // A clock that is large already grows less than the text.
        float grown = Math.min(text, 1.3f);
        big *= grown;
        clockAt = status + px(size == 64 ? 104 : 72) * (size == 64 ? grown : (1 + grown) / 2);
        dateAt = clockAt + px(size == 64 ? 32 : 28) * text;
        return dateAt + px(size == 64 ? 4 : 12);
    }

    /** The tallest hills that fit between the sky and the favourites, wherever the water stands. */
    private float most(float block, float sky) {
        return Math.min(Math.min(h * .30f, px(300)), Math.min((h - block - sky - px(24)) / 1.07f, (h * .56f - sky) / .68f));
    }
}
