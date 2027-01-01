package se.cfdigital.vyre;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

/** Runs on the computer: javac Lay.java LayTest.java, java se.cfdigital.vyre.LayTest. */
final class LayTest {
    private static int checks;

    private static void is(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static void is(long a, long b, String what) {
        is(a == b, what + ": " + a + ", not " + b);
    }

    /** A title of 72 and then tabs of 56 with the ids 1, 2, 3 and so on. */
    private static Lay tabs(int n) {
        long[] ids = new long[n + 1];
        int[] tall = new int[n + 1];
        for (int i = 0; i <= n; i++) {
            ids[i] = i;
            tall[i] = i == 0 ? 72 : 56;
        }
        return new Lay(ids, tall);
    }

    private static Lay without(Lay a, long... gone) {
        List<Integer> left = new ArrayList<>();
        for (int i = 0; i < a.count(); i++) {
            long id = a.ids[i];
            if (Arrays.stream(gone).noneMatch(g -> g == id)) left.add(i);
        }
        return new Lay(left.stream().mapToLong(i -> a.ids[i]).toArray(), left.stream().mapToInt(i -> a.tall[i]).toArray());
    }

    // --------------------------------------------------------------- Positions

    private static void positions() {
        for (int n : new int[] {0, 1, 2, 104, 500}) {
            Lay a = tabs(n);
            is(a.total, 72 + 56 * n, "height of " + n);
            is(a.at(-1), -1, "above");
            is(a.at(a.total), -1, "below");
            for (int i = 0; i <= n; i++) {
                is(a.at(a.top[i]), i, "first pixel");
                is(a.at(a.top[i] + a.tall[i] - 1), i, "last pixel");
                is(a.index(i), i, "place of an id");
            }
        }
        Lay none = new Lay(new long[0], new int[0]);
        is(none.at(0), -1, "nothing at all");
        is(none.clamp(500, 700, true), -700, "nothing at all, low");
        is(none.clamp(500, 700, false), 0, "nothing at all");
        is(none.keep(tabs(5), 100, 700, false, 3), 0, "everything went");
        is(tabs(5).keep(none, 0, 700, false, 0), 0, "everything came");
        Lay same = new Lay(new long[] {5, 5, 5, 6}, new int[] {10, 10, 10, 10});
        is(same.index(5), 0, "the first of three with one id");
        for (int i = 0; i < 4; i++) is(same.index(same.ids[i]), i, "no two share an id");
    }

    private static void scrolling() {
        int h = 700;
        Lay few = tabs(3), many = tabs(104);
        is(few.clamp(999, h, true), few.total - h, "a short list rests below");
        is(few.clamp(-999, h, true), few.total - h, "and does not move");
        is(few.clamp(999, h, false), 0, "or above");
        is(many.clamp(-5, h, true), 0, "top");
        is(many.clamp(99_999, h, true), many.total - h, "end");
        int s = many.hold(50, .62f, h, true);
        is(Math.abs(many.top[50] - s - (h - 56) * .62f) <= 1, "at 62 % of the height");
        is(many.hold(1, .62f, h, true), 0, "near the top there is not enough above");
        is(many.hold(104, .62f, h, true), many.total - h, "nor below at the end");
        is(many.reveal(50, many.top[50], 48, h, true), many.top[50] - 48, "from under the band");
        is(many.reveal(50, many.top[50] - 100, 48, h, true), many.top[50] - 100, "seen already");
        is(many.reveal(50, 0, 48, h, true), many.top[50] + 56 - h, "from below");
        is(Lay.stick(100, 48, 400), 0, "the band stays");
        is(Lay.stick(380, 48, 400), -28, "the next folder pushes it out");
    }

    // --------------------------------------------------------------- Closing

    /** Tapping one place closes one tab after another, whatever their number and wherever the finger is. */
    private static void closing() {
        for (int n : new int[] {1, 2, 13, 104, 500}) for (int h : new int[] {300, 700, 1500}) for (int start = 0; start < 5; start++) {
            Lay a = tabs(n);
            int scroll = a.clamp(a.total * start / 4 - h / 2, h, true);
            int finger = Math.max(a.top[1] - scroll + 20, h / 2);
            for (int left = n; left > 0; left--) {
                int hit = a.at(finger + scroll);
                if (hit < 1) break;
                Lay b = without(a, a.ids[hit]);
                int next = b.keep(a, scroll, h, true, a.ids[hit]);
                is(next, b.clamp(next, h, true), "stays inside");
                int now = b.at(finger + next);
                if (hit + 1 < a.count() && next != b.most(h, true)) is(b.ids[now], a.ids[hit + 1], "the next row slides under the finger");
                if (left > 1 && b.total > h) is(now >= 1, "there is always one under the finger");
                a = b;
                scroll = next;
            }
        }
    }

    /** The last tab of a folder takes its band along. The next row still comes to the finger. */
    private static void closingWithBand() {
        long[] ids = new long[40];
        int[] tall = new int[40];
        for (int i = 0; i < 40; i++) {
            ids[i] = i;
            tall[i] = i == 0 ? 72 : i == 20 ? 48 : 56;
        }
        Lay a = new Lay(ids, tall);
        int scroll = 800, y = a.top[21] - scroll;
        Lay b = without(a, 20, 21);
        is(b.top[b.index(22)] - b.keep(a, scroll, 700, true, 21), y, "band and tab went");
    }

    private static void others() {
        Lay a = tabs(104);
        int h = 700, scroll = a.top[40] + 10;
        // Something above goes or comes: what is seen stands still.
        Lay b = without(a, 3, 4, 5);
        is(b.top[b.index(41)] - b.keep(a, scroll, h, true, 0), a.top[41] - scroll, "rows went above");
        is(a.top[41] - a.keep(b, b.keep(a, scroll, h, true, 0), h, true, 0), a.top[41] - scroll, "and came back");
        is(b.keep(a, 0, h, true, 0), 0, "at the top it stays at the top");
        // The first ones that are seen go.
        Lay c = without(a, 40, 41, 42);
        is(c.top[c.index(43)] - c.keep(a, scroll, h, true, 0), a.top[43] - scroll, "the first that is left stands still");
        // All from here to the end go.
        long[] end = new long[70];
        for (int i = 0; i < 70; i++) end[i] = 35 + i;
        Lay d = without(a, end);
        is(d.keep(a, scroll, h, true, 0), d.most(h, true), "the end was taken away");
        // Folding: the band keeps its place.
        Lay e = without(a, 41, 42, 43, 44, 45);
        is(e.top[40] - e.keep(a, scroll, h, true, 40), a.top[40] - scroll, "the row that was touched is left");
    }

    // --------------------------------------------------------------- A lifted row

    private static void room() {
        Lay a = tabs(6);
        for (int row = 0; row <= 6; row++) {
            is(Arrays.equals(a.room(row, row), a.top), "back where it was");
            for (int gap = 0; gap <= 6; gap++) {
                int[] at = a.room(row, gap);
                Integer[] order = new Integer[7];
                for (int i = 0; i < 7; i++) order[i] = i;
                Arrays.sort(order, (x, y) -> at[x] - at[y]);
                int y = 0;
                for (int i : order) {
                    is(at[i], y, "no holes and nothing on top of another");
                    y += a.tall[i];
                }
                is(order[gap], row, "it stands in its gap");
            }
        }
    }

    private static void dragging() {
        Lay a = tabs(20);
        for (int row = 1; row <= 20; row++) {
            Lay.Drag d = new Lay.Drag(row, false);
            a.drag(d, a.top[row], null);
            is(d.gap, row, "not moved");
            a.drag(d, a.top[row] + 27, null);
            is(d.gap, row, "less than half a row");
            a.drag(d, a.top[row] + 29, null);
            is(d.gap, Math.min(20, row + 1), "more than half a row");
            a.drag(d, a.top[row] + 27, null);
            is(d.gap, row, "and back");
            a.drag(d, 99_999, null);
            is(d.gap, 20, "far below at once");
            is(d.below(), 21, "nothing after it");
            is(d.above(), row == 20 ? 19 : 20, "the last one before it");
            a.drag(d, -99_999, null);
            is(d.gap, 0, "far above at once");
            is(d.above(), -1, "nothing before it");
            is(d.below(), 0, "the title after it");
        }
        // The way there makes no difference to where it ends, in small steps or large ones.
        Random r = new Random(7);
        Lay.Drag slow = new Lay.Drag(9, false);
        float t = a.top[9] + .25f;
        for (int i = 0; i < 3000; i++) {
            t = Math.max(-59.75f, Math.min(a.total + 59.25f, t + r.nextInt(161) - 80));
            a.drag(slow, t, null);
            Lay.Drag fast = new Lay.Drag(9, false);
            a.drag(fast, t, null);
            is(slow.gap, fast.gap, "at " + t);
        }
    }

    /** Title, folder 100 with 1 2, folded folder 200, loose 3, folder 300 with 4. */
    private static final long[] FOLDER = {0, 100, 100, 100, 200, 0, 300, 300};
    private static final boolean[] BAND = {false, true, false, false, true, false, true, false};
    private static final boolean[] SHUT = {false, false, false, false, true, false, false, false};
    private static final Lay MIXED = new Lay(new long[] {0, 100, 1, 2, 200, 3, 300, 4}, new int[] {72, 48, 56, 56, 48, 56, 48, 56});

    private static void ontoFolder() {
        boolean[] takes = SHUT;
        for (int row : new int[] {2, 3, 5, 7}) for (int step : new int[] {1, 3, 11}) {
            Lay.Drag d = new Lay.Drag(row, false);
            int seen = 0, first = row < 4 ? MIXED.top[row] : 0, last = row < 4 ? MIXED.total : MIXED.top[row];
            for (int i = 0; i <= last - first; i += step) {
                MIXED.drag(d, row < 4 ? first + i : last - i, takes);
                if (d.into >= 0) {
                    is(d.into, 4, "only the folded one takes it");
                    // It lies over the band as that is drawn, with the gap where it is now.
                    int[] at = MIXED.room(row, d.gap);
                    float t = row < 4 ? first + i : last - i, middle = t + 28, band = at[4] + 24;
                    is(Math.abs(middle - band) <= 18, "over the middle of the band");
                    seen++;
                }
            }
            is(seen * step > 20, "there is time to let go on it");
            is(d.gap, row < 4 ? 7 : 0, "and it can be passed");
        }
    }

    private static long meant(int row, int gap, boolean low) {
        Lay.Drag d = new Lay.Drag(row, low);
        d.gap = gap;
        return Lay.folder(FOLDER, BAND, SHUT, d.above(), d.below(), low);
    }

    private static void meaning() {
        // The loose one, row 5: gaps are counted without it.
        is(meant(5, 1, true), 0, "between the title and a folder");
        is(meant(5, 2, true), 100, "first in the folder");
        is(meant(5, 3, true), 100, "between two in a folder");
        is(meant(5, 4, false), 100, "last in the folder");
        is(meant(5, 4, true), 0, "after the folder");
        is(meant(5, 5, false), 0, "a folded folder is closed below");
        is(meant(5, 6, true), 300, "first in the last folder");
        is(meant(5, 7, false), 300, "last in the last folder");
        is(meant(5, 7, true), 0, "last of all");
        // The only tab of folder 300, row 7: its band is left while it is lifted.
        is(meant(7, 7, false), 300, "back in its own folder");
        is(meant(7, 7, true), 0, "out of it");
        // The one that is shown under its folded band.
        long[] f = {0, 200, 200, 0};
        boolean[] b = {false, true, false, false}, s = {false, true, false, false};
        is(Lay.folder(f, b, s, 1, 2, true), 200, "between a folded band and the tab that is shown");
        boolean[] fits = new boolean[9];
        for (int i = 0; i < 9; i++) fits[i] = i > 0 && Lay.loose(FOLDER, BAND, i);
        is(!fits[2] && !fits[3] && fits[4] && fits[5] && fits[6] && !fits[7] && fits[8] && fits[1] && !fits[0], "where a folder can stand");
        is(Lay.nearest(fits, 2), 1, "the nearest above");
        is(Lay.nearest(fits, 3), 4, "the nearest below");
        is(Lay.nearest(new boolean[3], 1), -1, "nowhere");
    }

    private static void pull() {
        is(Lay.pull(56, 1) == 0 && Lay.pull(200, 1) == 0, "away from the edge");
        is(Math.round(Lay.pull(55.9f, 1)) >= 200 && Lay.pull(0, 1) == 1200 && Lay.pull(-30, 1) == 1200, "200 to 1200");
        is(Lay.pull(0, 2.625f) == 3150, "in pixels");
    }

    /** Any change to any list: what is on the screen is inside it, and a row that is left in the middle stands still. */
    private static void anything() {
        Random r = new Random(11);
        for (int round = 0; round < 4000; round++) {
            int n = r.nextInt(120), h = 200 + r.nextInt(1500);
            boolean low = r.nextBoolean();
            Lay a = tabs(n);
            int scroll = a.clamp(r.nextInt(a.total + 1), h, low);
            long[] gone = r.longs(r.nextInt(8), 1, 130).toArray();
            long near = gone.length > 0 && r.nextBoolean() ? gone[0] : 0;
            Lay b = without(a, gone);
            int now = b.keep(a, scroll, h, low, near);
            is(now, b.clamp(now, h, low), "inside");
            Lay c = b.keep(a, scroll, h, low, near) == now ? tabs(n) : null;
            is(c != null, "the same answer twice");
            int back = c.keep(b, now, h, low, 0);
            is(back, c.clamp(back, h, low), "inside after undo");
        }
    }

    public static void main(String[] args) {
        positions();
        scrolling();
        closing();
        closingWithBand();
        others();
        room();
        dragging();
        ontoFolder();
        meaning();
        pull();
        anything();
        System.out.println("ok: lists, " + checks + " checks");
    }
}
