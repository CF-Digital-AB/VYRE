package se.cfdigital.vyre;

/** Runs on the computer: javac Places.java Fold.java PlacesTest.java, java se.cfdigital.vyre.PlacesTest. */
final class PlacesTest {
    private static int checks;

    private static void is(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static Places window(float dp, int w, int h, int top, int bottom) {
        Places p = new Places();
        p.dp = dp;
        p.w = Math.round(w * dp);
        p.h = Math.round(h * dp);
        p.top = Math.round(top * dp);
        p.bottom = Math.round(bottom * dp);
        p.work();
        return p;
    }

    private static String at(Places.Box b) {
        return b.l + " " + b.t + " " + b.r + " " + b.b;
    }

    /** The drawings: 411 x 914 with gestures. */
    private static void drawing() {
        Places p = window(1, 411, 914, 24, 24);
        is(at(p.page).equals("0 24 411 838"), "page " + at(p.page));
        is(at(p.over).equals("0 0 411 838"), "start page " + at(p.over));
        is(p.dock.t == 838 && p.dock.b > 914 && p.high == 52, "toolbar");
        is(p.slimHigh == 20 && p.fold == 32, "folded");
        is(p.note.l == 8 && p.note.r == 403 && p.note.b == 830, "message " + at(p.note));
        p.slim = true;
        p.work();
        is(p.page.b == 870 && p.dock.t == 838, "the page has grown and the toolbar has not moved");
        p.slim = false;
        p.strip = true;
        p.work();
        is(p.folders.t == 790 && p.folders.b == 838 && p.screen.b == 790, "row of folders");
        // A message is at least 52 high, and the lowest tab has its cross in the middle of 64.
        is(p.note.b == 836 && p.note.b - 52 > p.screen.b - 16, "a message leaves the lowest tab alone");
        p.picks = true;
        p.work();
        is(p.note.b == 782, "and the folders that chosen tabs can be moved to");
    }

    /** The owner's phone: three buttons, and a camera in the status bar. */
    private static void buttons() {
        Places p = window(2.8125f, 384, 832, 34, 48);
        is(p.slimHigh == Math.round(32 * 2.8125f), "folded with buttons");
        is(p.dock.t == p.h - p.bottom - p.high, "over the buttons");
        p.keyboard = Math.round(300 * p.dp);
        p.ours = true;
        p.work();
        is(p.dock.t == p.h - p.keyboard - p.high && p.screen.b == p.dock.t, "on the keyboard");
        is(p.page.b == p.h - p.bottom - p.high, "a page behind a screen is left alone");
        p.seen = true;
        p.work();
        is(p.page.b == p.dock.t, "find: the page ends at the toolbar");
        p.ours = p.seen = false;
        p.work();
        is(p.page.b == p.h - p.bottom - p.high && p.dock.t == p.page.b, "WebView 139: the keyboard lies over the page");
        p.shorten = true;
        p.work();
        is(p.page.b == p.h - p.keyboard && p.dock.t == p.h - p.bottom - p.high, "older: the page ends at the keyboard");
        p.slim = true;
        p.work();
        is(p.page.b == p.h - p.keyboard, "also with the toolbar folded");
    }

    private static void sideways() {
        Places p = window(1, 914, 411, 24, 24);
        p.left = 40;
        p.work();
        is(p.low && !p.wide && p.high == 48 && p.slimHigh == 16, "low window");
        is(p.page.l == 40 && p.row.l == 40 && p.row.r == 914, "inside the camera");
        is(p.listRight == p.screen.w() && p.listRight - p.listLeft == 640, "rows at the right thumb");
        is(p.near(480) == 914 - 480, "sheet at the right thumb");
        p.leftHand = true;
        p.work();
        is(p.listLeft == 0 && p.near(480) == 40, "and at the left one");
        p.alone = true;
        p.work();
        is(at(p.page).equals("0 0 914 411") && p.status.b == 0, "a game has all of it");
    }

    private static void large() {
        Places p = window(2, 1280, 800, 24, 24);
        is(p.wide && p.row.w() == 1920 && p.row.l == 320, "the toolbar's contents are 960 in the middle");
        is(p.listRight - p.listLeft == 1280 && p.listLeft == 640, "rows 640 in the middle");
        is(p.note.w() == 1120, "message");
    }

    /** No window gives a rectangle that is turned inside out, and what stands over the toolbar never reaches into it. */
    private static void every() {
        for (int w = 200; w <= 1400; w += 60) for (int h = 200; h <= 1400; h += 60) for (int keyboard = 0; keyboard <= 420; keyboard += 140)
            for (int f = 0; f < 256; f++) {
                Places p = new Places();
                p.dp = 1 + (f & 3) * .75f;
                p.w = p.px(w);
                p.h = p.px(h);
                p.top = p.px(24);
                p.bottom = p.px((f & 4) == 0 ? 24 : 48);
                p.keyboard = p.px(Math.min(keyboard, h));
                p.ours = (f & 8) != 0;
                p.slim = (f & 16) != 0;
                p.strip = (f & 32) != 0;
                p.shorten = (f & 64) != 0;
                p.picks = (f & 128) != 0;
                p.work();
                for (Places.Box b : new Places.Box[] {p.page, p.over, p.status, p.folders, p.screen, p.dock, p.row, p.note, p.sheet}) is(b.w() >= 0 && b.h() >= 0, "turned");
                is(p.screen.b <= Math.max(p.screen.t, p.folders.t) && p.note.b <= Math.max(p.note.t, p.picks ? p.folders.t : p.dock.t), "over the toolbar");
                is(p.fold > 0 && p.listLeft >= 0 && p.listRight <= p.screen.w(), "rows");
            }
    }

    // --------------------------------------------------------------- Folding

    private static final int FAR = 5000;
    private static int resizes;

    private static void scroll(Fold f, int[] y, int to, int step, long[] now) {
        while (y[0] != to) {
            int by = Math.max(-step, Math.min(step, to - y[0]));
            y[0] += by;
            now[0] += 16;
            if (f.scrolled(y[0], by, FAR, 32, 1, now[0])) resizes++;
        }
    }

    private static void folding() {
        Fold f = new Fold();
        int[] y = {0};
        long[] now = {5000};
        scroll(f, y, 400, 10, now);
        is(f.at == 0 && !f.slim, "a page that finds its own place does not fold the toolbar");
        f.finger(true);
        scroll(f, y, 414, 7, now);
        is(f.at == 0, "14 dp are not enough");
        scroll(f, y, 424, 5, now);
        is(Math.abs(f.at - 8 / 32f) < .01f && f.slim && resizes == 1, "after 16 it follows the finger, " + f.at);
        is(f.rest(y[0], FAR) == -1, "it waits for the finger");
        scroll(f, y, 600, 9, now);
        is(f.at == 1, "folded");
        f.finger(false);
        is(f.rest(y[0], FAR) == 1 && !f.rested(1), "it stays folded");
        for (int n = 0; n < 10; n++) {
            resizes = 0;
            now[0] += 1000;
            f.finger(true);
            scroll(f, y, y[0] - 6, 2, now);
            is(f.at == 1, "6 dp up are not enough");
            scroll(f, y, y[0] - 60, 5, now);
            is(f.at == 0 && f.slim, "whole again, and the page waits");
            f.finger(false);
            if (f.rest(y[0], FAR) == 0 && f.rested(0)) resizes++;
            is(resizes == 1 && !f.slim, "one new height on the way out");
            scroll(f, y, y[0] + 32, 32, now);
            is(f.at == 0, "what the page does by itself afterwards does not count");
            f.finger(true);
            scroll(f, y, y[0] + 80, 4, now);
            f.finger(false);
            is(f.at == 1 && resizes == 2, "one on the way in");
            f.rested(1);
        }
        f.finger(true);
        scroll(f, y, 0, 3, now);
        f.finger(false);
        is(f.at == 0 && f.rest(0, FAR) == 0, "whole at the top");

        // At the end of the page the room it gets pushes it back up.
        f = new Fold();
        now[0] += 1000;
        f.finger(true);
        y[0] = 1000;
        scroll(f, y, 1020, 5, now);
        is(f.slim, "folds");
        float before = f.at;
        f.scrolled(990, -30, 990, 32, 1, now[0] + 40);
        is(f.at == before, "the push does not unfold it");
        f.scrolled(988, -2, 988, 32, 1, now[0] + 900);
        is(f.at == before, "and not when it comes late, on a slow phone");
        f.finger(false);
        is(before < .5f && f.rest(990, FAR) == 0 && f.rest(990, 990) == 1, "and there it folds all the way, or it would cover the last line");
        is(f.rest(0, 0) == 0, "but not on a page that is no longer than the window");
        f.open();
        is(f.at == 0 && !f.slim && f.rest(990, 990) == 0, "another page");

        // The finger leaves before the page has got its room. It is at the end as soon as it has.
        f.finger(true);
        y[0] = FAR - 30;
        scroll(f, y, FAR - 10, 5, now);
        f.finger(false);
        is(f.slim && f.at < .5f && f.rest(FAR - 10, FAR) == 1, "the end is that much nearer");
        is(f.rest(FAR - 40, FAR) == 0, "but not further up");
        is(f.rest(FAR - 60, FAR - 32) == 0, "and not when the page has got its room");
        now[0] += 1000;
        f.finger(true);
        scroll(f, y, FAR - 100, 6, now);
        is(f.at == 0, "a finger still brings the toolbar back from the end");
    }

    public static void main(String[] args) {
        drawing();
        buttons();
        sideways();
        large();
        every();
        folding();
        System.out.println("ok: places and folding, " + checks + " checks");
    }
}
