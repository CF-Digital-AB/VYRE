package se.cfdigital.vyre;

import android.view.View;
import android.view.ViewGroup;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The row of folders above the toolbar, only in the overview. */
final class Strip extends ViewGroup {
    /** What the overview does when something in the row is touched. */
    interface Taps {
        void folder(long id);

        /** A folder was held: its sheet. */
        void options(long id);

        /** To the private tabs or from them. */
        void side();

        void newFolder();

        /** While tabs are chosen: move them. 0 is out of the folder and -1 a new one. */
        void moveTo(long id);
    }

    private final Main m;
    private final LinearLayout chips;
    private Taps taps;
    private boolean secret, choosing;
    private long top;

    Strip(Main m) {
        super(m);
        this.m = m;
        chips = new LinearLayout(m);
        HorizontalScrollView all = new HorizontalScrollView(m);
        all.setHorizontalScrollBarEnabled(false);
        all.addView(chips);
        addView(all);
    }

    /** `secret`: the private tabs are shown. `choosing`: the chips are places to move to. */
    void show(Taps taps, boolean secret, boolean choosing) {
        this.taps = taps;
        this.secret = secret;
        this.choosing = choosing;
        draw();
    }

    /** The folder that the list stands at gets an outline. */
    void at(long folder) {
        top = folder;
    }

    /** From view `tabs`. */
    void draw() {
        chips.removeAllViews();
        setBackgroundColor(m.look.page);
        if (taps == null) return;
        for (String[] p : m.core.rows("tabs", secret ? 1 : 0, "")) {
            if (p[0].equals("head") && !choosing) chip(m.core.say(secret ? "Flikar %1" : "Privat %1", p[2]), m.look.field, v -> taps.side());
            if (!p[0].equals("folder")) continue;
            long id = Long.parseLong(p[1]);
            chip(p[2], m.look.folder(Main.number(p[3]), true), v -> {
                if (choosing) taps.moveTo(id);
                else taps.folder(id);
            });
        }
        if (!secret) chip(m.core.say("Ny mapp"), m.look.field, v -> {
            if (choosing) taps.moveTo(-1);
            else taps.newFolder();
        });
    }

    private void chip(String text, int color, OnClickListener act) {
        TextView v = m.look.label(Look.HEAD, m.look.text, text);
        v.setGravity(android.view.Gravity.CENTER);
        v.setPadding(m.look.dp(14), 0, m.look.dp(14), 0);
        v.setBackground(m.look.shape(color, 18));
        v.setOnClickListener(act);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-2, m.look.dp(36));
        p.setMargins(m.look.dp(4), m.look.dp(6), m.look.dp(4), 0);
        chips.addView(v, p);
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
        measureChildren(w, h);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        View v = getChildAt(0);
        v.layout(0, 0, r - l, b - t);
    }
}
