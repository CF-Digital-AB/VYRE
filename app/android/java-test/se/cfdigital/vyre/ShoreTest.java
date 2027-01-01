package se.cfdigital.vyre;

/** Runs on the computer: javac Shore.java ShoreTest.java, java se.cfdigital.vyre.ShoreTest. */
final class ShoreTest {
    private static int checks;

    private static void is(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static void one(int wide, int high, float dp, int status, float text, int rows, int card, boolean clock) {
        Shore s = new Shore();
        s.dp = dp;
        s.w = Math.round(wide * dp);
        s.h = Math.round(high * dp);
        s.status = Math.round(status * dp);
        s.low = high + 52 < 480;
        s.row = Math.round((74 + 14 * text) * dp);
        s.rows = s.low || card > 0 ? Math.min(1, rows) : rows;
        s.card = s.low ? 0 : Math.round(card * dp);
        s.text = text;
        s.clock = clock;
        s.work();
        String at = wide + "x" + high + " text " + text + " rows " + rows + " card " + card + (clock ? " clock" : "");
        float one = dp;
        is(s.high >= 0, "hills below nothing: " + at);
        is(s.wide >= s.w, "gap beside the hills: " + at);
        is(s.aside <= 0 && s.aside + s.wide >= s.w - one, "gap at an edge: " + at);
        is(s.shown <= s.rows && (s.rows == 0) == (s.shown == 0), "rows: " + at);
        if (s.low) {
            is(s.big == 0, "a clock on a low window: " + at);
            is(s.base - s.high * .92f >= s.top + (s.shown > 0 ? s.row : 0) - one, "hills behind a name: " + at);
            return;
        }
        int foot = s.top + (s.shown > 0 ? s.shown * s.row + Math.round(16 * dp) : Math.round(48 * text * dp)) + s.card;
        is(foot <= s.h + 2 * one, "below the edge: " + at);
        is(s.top >= 0, "above the edge: " + at);
        // The lowest piece of land is the headland.
        is(s.base + s.high * .10f <= s.top + one, "land behind a name: " + at);
        if (s.big == 0) return;
        is(s.clockAt - s.big * dp * .75f >= s.status, "the clock is under the signs: " + at);
        is(s.dateAt < s.top, "the date is on a favourite: " + at);
        is(s.base - s.high * 1.0f >= s.dateAt, "the date is on a hill: " + at);
    }

    public static void main(String[] a) {
        for (int[] size : new int[][] {{411, 862}, {384, 780}, {360, 640}, {360, 588}, {360, 508}, {320, 430}, {600, 900}, {800, 1230}, {1280, 748}, {832, 336}, {914, 360}, {640, 308}})
            for (float dp : new float[] {1, 2.625f, 2.8125f, 3.5f}) for (float text : new float[] {.85f, 1, 1.3f, 2})
                for (int rows = 0; rows < 3; rows++) for (int card : new int[] {0, 190, 260}) for (boolean clock : new boolean[] {true, false})
                    one(size[0], size[1], dp, 32, text, rows, card, clock);
        // The numbers of the drawing: 411 x 914 with a bar of 24 below and the toolbar of 52, two rows and a clock.
        Shore s = new Shore();
        s.w = 411;
        s.h = 838;
        s.status = 32;
        s.row = 88;
        s.rows = 2;
        s.clock = true;
        s.work();
        is(s.clockAt == 136 && s.dateAt == 168 && s.big == 64, "the clock: " + s.clockAt + " " + s.dateAt);
        is(s.top == 838 - 192, "the favourites: " + s.top);
        is(Math.round(s.high) == 251, "the hills: " + s.high);
        System.out.println("ok: start page, " + checks + " checks");
    }
}
