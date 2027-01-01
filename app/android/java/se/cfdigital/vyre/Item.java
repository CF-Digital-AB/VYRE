package se.cfdigital.vyre;

/** One row of a list: all that is seen in it. What it does is asked of the list's Owner. Made again whenever something changes. */
final class Item {
    /** What it looks like. TITLE is the name of the screen, BAND a folder, CARD a setting, EMPTY what stands where there are no rows. */
    static final int TITLE = 0, HEAD = 1, BAND = 2, LINE = 3, CARD = 4, TEXT = 5, EMPTY = 6, MORE = 7;

    /** A place in the row with something of its own to do. With `text` it is drawn as a button with that on it. */
    static final class Button {
        final int icon, color;
        final String name, text;

        Button(int icon, int color, String name) {
            this(icon, color, name, null);
        }

        Button(int icon, int color, String name, String text) {
            this.icon = icon;
            this.color = color;
            this.name = name;
            this.text = text;
        }
    }

    private static final Button[] NONE = {};

    final int kind;
    /** Stays with it when it moves. No two in a list have the same. */
    final long id;
    /** The row that the core sent, for the owner. */
    String[] row = {};
    String title = "", second = "";
    /** After `second`, and not cut when that is. */
    String word = "";
    /** Whose picture it has. Null for `icon`, and 0 there for none. */
    String host;
    int icon, iconColor;
    /** From the text to the edge that the thumb is at. */
    Button[] buttons = NONE;
    /** At least this many pixels, or one of these: what the other rows leave, or the title of a whole page. */
    int tall;
    static final int REST = -1, PAGE = -2;
    /** Can be tapped. */
    boolean taps;
    boolean swipes, lifts;
    /** The best suggestion. */
    boolean best;
    /** `second` stands in the accent colour. */
    boolean accent;

    /** A line above it: here something else begins. */
    boolean parted;

    // A tab.
    boolean strong, current, loaded;
    /** 16 dp, before `second`. */
    int mark, markColor;
    /** A circle in place of the picture, and whether it is filled. */
    boolean choosing, picked;
    /** The colour of the folder it is in, 0 for none, and the row that is that folder's band, 0 for none. */
    int rail;
    long band;

    // A folder.
    int solid, tint, number;
    String[] hosts = {};

    // A setting. `toggle` is 0 for none, 1 off and 2 on.
    boolean first, last;
    int toggle;

    // A file: how much of it has come, 0 to 1. Below 0 nothing is drawn. The name is cut in its middle.
    float part = -1;
    boolean file;

    Item(int kind, long id) {
        this.kind = kind;
        this.id = id;
        taps = kind == BAND || kind == LINE || kind == CARD || kind == MORE;
    }

    Item(int kind, long id, String title) {
        this(kind, id);
        this.title = title;
    }
}
