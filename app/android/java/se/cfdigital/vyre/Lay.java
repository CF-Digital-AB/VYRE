package se.cfdigital.vyre;

import java.util.HashMap;

/**
 * Where the rows of a list stand, what keeps its place when they change, and where a lifted row
 * would land. Only numbers and nothing of Android, so LayTest can try all of it on the computer.
 * A list is scrolled by `scroll` pixels: a row is seen at top - scroll.
 */
final class Lay {
    final long[] ids;
    final int[] tall, top;
    final int total;
    private final HashMap<Long, Integer> places = new HashMap<>();

    /** Two rows with the same id would share one view, so the second gets another. */
    Lay(long[] ids, int[] tall) {
        this.ids = ids.clone();
        this.tall = tall.clone();
        top = new int[tall.length];
        int y = 0;
        for (int i = 0; i < tall.length; i++) {
            top[i] = y;
            y += tall[i];
            while (places.putIfAbsent(this.ids[i], i) != null) this.ids[i] = this.ids[i] * 31 + 0x7f4a7c15L;
        }
        total = y;
    }

    int count() {
        return ids.length;
    }

    /** -1 when no row has it. */
    int index(long id) {
        Integer i = places.get(id);
        return i == null ? -1 : i;
    }

    /** The row at `y` from the top of the first row, or -1. */
    int at(int y) {
        if (y < 0 || y >= total) return -1;
        int from = 0, to = top.length - 1;
        while (from < to) {
            int half = (from + to + 1) >>> 1;
            if (top[half] <= y) from = half;
            else to = half - 1;
        }
        return from;
    }

    // --------------------------------------------------------------- Scrolling

    /** `low`: a list that is shorter than its place rests against the lower edge, and then scroll is below 0. */
    int least(int h, boolean low) {
        return low ? Math.min(0, total - h) : 0;
    }

    int most(int h, boolean low) {
        return Math.max(least(h, low), total - h);
    }

    int clamp(int scroll, int h, boolean low) {
        return Math.max(least(h, low), Math.min(most(h, low), scroll));
    }

    /** The scroll that puts a row at `part` of the height, 0 at the top. */
    int hold(int i, float part, int h, boolean low) {
        return clamp(Math.round(top[i] - (h - tall[i]) * part), h, low);
    }

    /** The shortest way that shows the whole row, below what covers the first `above` pixels. */
    int reveal(int i, int scroll, int above, int h, boolean low) {
        if (top[i] - scroll < above) return clamp(top[i] - above, h, low);
        if (top[i] + tall[i] - scroll > h) return clamp(top[i] + tall[i] - h, h, low);
        return scroll;
    }

    /**
     * The scroll after the rows of `old` have become these. `near` is the row that was touched, 0 for none. It
     * keeps its place, or when it is gone the first one after it that is left takes that place, so that the
     * finger that closed one stands on the next. Otherwise the first row that is seen keeps its own.
     */
    int keep(Lay old, int scroll, int h, boolean low, long near) {
        int from = near == 0 ? -1 : old.index(near);
        boolean touched = from >= 0;
        if (!touched) {
            from = Math.max(0, old.at(Math.max(0, scroll)));
            // One that is cut by the upper edge is less seen than the next.
            if (from + 1 < old.count() && old.top[from] < scroll && index(old.ids[from + 1]) >= 0) from++;
        }
        for (int i = from; i < old.count(); i++) {
            int now = index(old.ids[i]);
            if (now >= 0) return clamp(top[now] - (old.top[touched ? from : i] - scroll), h, low);
        }
        for (int i = from - 1; i >= 0; i--) {
            int now = index(old.ids[i]);
            if (now >= 0) return clamp(top[now] - (old.top[i] - scroll), h, low);
        }
        return clamp(scroll, h, low);
    }

    /** Where the band of a folder is seen while its rows scroll by, from 0 and up out of sight. `end` is where they end. */
    static int stick(int scroll, int tall, int end) {
        return Math.min(0, end - scroll - tall);
    }

    // --------------------------------------------------------------- A lifted row

    /** Gaps are counted among the other rows: gap 0 is above them all. */
    static final class Drag {
        final int row;
        int gap;
        /** The row that it lies on and would go into, or -1. */
        int into = -1;
        /** It hangs in the lower part of the gap. At the end of a folder that means after it, not last in it. */
        boolean low;

        Drag(int row, boolean low) {
            this.row = row;
            gap = row;
            this.low = low;
        }

        /** The row that would come after it, or the number of rows for none. */
        int below() {
            return gap < row ? gap : gap + 1;
        }

        /** The row that would come before it, or -1. */
        int above() {
            return gap - 1 < row ? gap - 1 : gap;
        }
    }

    /** Where every row stands while the others make room for the lifted one. */
    int[] room(int row, int gap) {
        int[] out = new int[top.length];
        int y = 0, g = 0;
        for (int i = 0; i <= top.length; i++) {
            if (i == row) continue;
            if (g++ == gap) {
                out[row] = y;
                y += tall[row];
            }
            if (i == top.length) break;
            out[i] = y;
            y += tall[i];
        }
        return out;
    }

    /**
     * The lifted row has come to `t` from the top of the list. `takes` says which rows it can go into: those stay
     * where they are until it has passed them, the others move away when it is half over them.
     */
    void drag(Drag d, float t, boolean[] takes) {
        int high = tall[d.row], n = top.length - 1;
        d.into = -1;
        int above = 0;
        for (int g = 0; g < d.gap; g++) above += tall[other(d, g)];
        for (int turns = 0; turns <= 2 * n; turns++) {
            if (d.gap < n) {
                int i = other(d, d.gap);
                float half = tall[i] / 2f, on = above + high / 2f + half, zone = tall[i] * .35f;
                if (takes != null && takes[i] ? t > on + zone : t > above + half) {
                    above += tall[i];
                    d.gap++;
                    continue;
                }
                if (takes != null && takes[i] && t > on - zone) {
                    d.into = i;
                    return;
                }
            }
            if (d.gap > 0) {
                int i = other(d, d.gap - 1);
                float from = above - tall[i], half = tall[i] / 2f, on = from + half - high / 2f, zone = tall[i] * .35f;
                if (takes != null && takes[i] ? t < on - zone : t < from + half) {
                    above -= tall[i];
                    d.gap--;
                    continue;
                }
                if (takes != null && takes[i] && t < on + zone) {
                    d.into = i;
                    return;
                }
            }
            break;
        }
        if (t - above > high * .2f) d.low = true;
        if (t - above < high * -.2f) d.low = false;
    }

    private static int other(Drag d, int g) {
        return g < d.row ? g : g + 1;
    }

    /** The nearest gap that is allowed, or -1. `fits` has one more place than there are other rows. */
    static int nearest(boolean[] fits, int gap) {
        for (int far = 0; far < fits.length; far++) {
            if (gap - far >= 0 && fits[gap - far]) return gap - far;
            if (gap + far < fits.length && fits[gap + far]) return gap + far;
        }
        return -1;
    }

    /** How fast the list scrolls while a lifted row is `far` pixels from an edge: 200 to 1200 dp a second within 56 dp. */
    static float pull(float far, float dp) {
        float zone = 56 * dp;
        return far >= zone ? 0 : (200 + 1000 * (1 - Math.max(0, far) / zone)) * dp;
    }

    // --------------------------------------------------------------- What a gap means among tabs and folders

    /**
     * The folder that a tab would be in between two rows, 0 for none. `folder` has for each row the folder it is in
     * or is the band of, `band` which are bands and `shut` which bands are folded. -1 or the count means no row.
     */
    static long folder(long[] folder, boolean[] band, boolean[] shut, int above, int below, boolean low) {
        boolean under = below < folder.length && !band[below] && folder[below] != 0;
        if (under) return folder[below];
        if (above < 0 || folder[above] == 0 || band[above] && shut[above]) return 0;
        return low ? 0 : folder[above];
    }

    /** A folder can stand anywhere but between the tabs of another. */
    static boolean loose(long[] folder, boolean[] band, int below) {
        return below >= folder.length || band[below] || folder[below] == 0;
    }
}
