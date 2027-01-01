package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.View;
import android.view.ViewGroup;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** The row of folders above the toolbar, only in the overview. While tabs are chosen it is where they can go. */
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

        /** One of the chosen tabs is in a folder, so there is something to take it out of. */
        default boolean filed() {
            return true;
        }
    }

    private final Main m;
    private final LinearLayout chips;
    private final HorizontalScrollView all;
    private final Map<Long, Chip> folders = new HashMap<>();
    private final Paint paint = new Paint();
    private View first;
    private Taps taps;
    private boolean secret, choosing;
    private long top;
    private String drawn = "";
    /** Just filled: it stands at its beginning, which is the right end for the left thumb. */
    private boolean fresh, left;

    Strip(Main m) {
        super(m);
        this.m = m;
        setWillNotDraw(false);
        chips = new LinearLayout(m);
        all = new HorizontalScrollView(m);
        all.setHorizontalScrollBarEnabled(false);
        all.setOverScrollMode(OVER_SCROLL_IF_CONTENT_SCROLLS);
        all.setDefaultFocusHighlightEnabled(false);
        all.addView(chips);
        addView(all);
    }

    /** `secret`: the private tabs are shown. `choosing`: the chips are places to move to. */
    void show(Taps taps, boolean secret, boolean choosing) {
        boolean turned = this.secret != secret || this.choosing != choosing;
        this.taps = taps;
        this.secret = secret;
        this.choosing = choosing;
        if (turned) drawn = "";
        draw();
    }

    /** The folder that the list stands at gets an outline. 0 for none. */
    void at(long folder) {
        if (top == folder) return;
        Chip old = folders.get(top), now = folders.get(folder);
        top = folder;
        if (old != null) old.invalidate();
        if (now == null) return;
        now.invalidate();
        // A row that has just come back has no places yet. Then onLayout does it.
        late = !isLaidOut() || isLayoutRequested() || !now.isLaidOut();
        if (!late) reveal(now, !m.look.still());
    }

    /** The folder that the list stands in could not be scrolled to yet. */
    private boolean late;

    private void reveal(Chip now, boolean softly) {
        int x = now.getLeft() - (all.getWidth() - now.getWidth()) / 2;
        if (now.getLeft() < all.getScrollX() || now.getRight() > all.getScrollX() + all.getWidth()) {
            if (softly) all.smoothScrollTo(x, 0);
            else all.scrollTo(x, 0);
        }
    }

    /** From view `tabs`. */
    void draw() {
        if (taps == null) return;
        List<String[]> rows = new ArrayList<>();
        // The same row again is not built again: it would lose a finger that rests on it.
        StringBuilder key = new StringBuilder().append(secret).append(choosing).append(m.look.page).append(m.look.left).append(m.look.sp(14)).append(choosing && taps.filed()).append(m.core.say("Ny mapp"));
        for (String[] p : m.core.rows("tabs", secret ? 1 : 0, "")) {
            if (!p[0].equals("head") && !p[0].equals("folder")) continue;
            rows.add(p);
            key.append('\n').append(p[0].equals("head") ? p[2] : p[1] + " " + p[2] + " " + p[3]);
        }
        if (key.toString().equals(drawn)) return;
        fresh = drawn.isEmpty() || left != m.look.left;
        left = m.look.left;
        drawn = key.toString();
        chips.removeAllViews();
        folders.clear();
        if (first != null) removeView(first);
        first = null;
        List<View> made = new ArrayList<>();
        if (choosing) {
            first = m.look.label(Look.SMALL, m.look.muted, m.core.say("Flytta till"));
            ((android.widget.TextView) first).setGravity(android.view.Gravity.CENTER);
            ((android.widget.TextView) first).setSingleLine();
            Chip fresh = new Chip(m.core.say("Ny mapp"), R.drawable.i_folder_new, -1, () -> taps.moveTo(-1));
            fresh.edge = m.look.accent;
            made.add(fresh);
            if (taps.filed()) {
                Chip none = new Chip(m.core.say("Ingen mapp"), 0, -1, () -> taps.moveTo(0));
                none.edge = m.look.outline;
                made.add(none);
            }
        }
        for (String[] p : rows) {
            if (p[0].equals("head")) {
                // Without separate profiles there are no private tabs to go to.
                if (choosing || !m.pages.canBePrivate()) continue;
                first = new Chip(m.core.say(secret ? "Flikar %1" : "Privat %1", p[2]), secret ? R.drawable.i_tabs : R.drawable.i_private, -1, () -> taps.side());
                continue;
            }
            // Private tabs have no folders.
            if (secret) continue;
            long id = Long.parseLong(p[1]);
            Chip c = new Chip(p[2], 0, Main.number(p[3]), () -> {
                if (choosing) taps.moveTo(id);
                else taps.folder(id);
            });
            c.id = id;
            if (!choosing) {
                c.setOnLongClickListener(v -> {
                    m.look.feel(v, Look.HELD);
                    taps.options(id);
                    return true;
                });
                Spoken.as(c, "android.widget.Button").action(m.core.say("Alternativ för %1", p[2]), () -> taps.options(id));
            }
            folders.put(id, c);
            made.add(c);
        }
        if (!choosing && !secret) made.add(new Chip(m.core.say("Ny mapp"), R.drawable.i_folder_new, -1, () -> taps.newFolder()));
        if (first != null) addView(first);
        // Counted from the far side, so the newest chip is nearest the thumb.
        if (m.look.left) Collections.reverse(made);
        for (View v : made) chips.addView(v, new LinearLayout.LayoutParams(-2, -1));
        requestLayout();
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        // The same width as the toolbar's own row.
        int from = m.root.at.row.l + m.look.dp(4), to = m.root.at.row.r - m.look.dp(4), h = b - t;
        if (first != null) {
            first.measure(MeasureSpec.UNSPECIFIED, MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
            int w = first.getMeasuredWidth() + (choosing ? m.look.dp(20) : 0);
            if (m.look.left) {
                first.layout(to - w, 0, to, h);
                to -= w + m.look.dp(9);
            } else {
                first.layout(from, 0, from + w, h);
                from += w + m.look.dp(9);
            }
        }
        all.measure(MeasureSpec.makeMeasureSpec(Math.max(0, to - from), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
        all.layout(from, 0, Math.max(from, to), h);
        // A row that is shorter than its place stands at the far side's end of it, like the words of a line.
        chips.setMinimumWidth(m.look.left ? to - from : 0);
        chips.setGravity(m.look.left ? android.view.Gravity.RIGHT : android.view.Gravity.LEFT);
        if (fresh) all.scrollTo(m.look.left ? chips.getMeasuredWidth() : 0, 0);
        if ((late || fresh) && folders.get(top) != null) reveal(folders.get(top), false);
        late = fresh = false;
    }

    /** The line between what stands still and what scrolls. */
    @Override protected void onDraw(Canvas c) {
        c.drawColor(m.look.page);
        if (first == null || chips.getChildCount() == 0) return;
        paint.setColor(m.look.line);
        float x = m.look.left ? first.getLeft() - m.look.dp(4.5f) : first.getRight() + m.look.dp(4.5f), y = getHeight() / 2f, half = m.look.dp(12);
        c.drawRect(x, y - half, x + m.look.dp(1), y + half, paint);
    }

    /** As high as the row to touch, with a lower shape in it. */
    @SuppressLint("ViewConstructor")
    private final class Chip extends View {
        private final String name;
        private final int icon, color;
        private final TextPaint pen = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        long id;
        /** The colour of its outline, 0 for none. */
        int edge;

        /** `color` is a folder's, or -1. */
        Chip(String name, int icon, int color, Runnable act) {
            super(Strip.this.m);
            this.name = name;
            this.icon = icon;
            this.color = color;
            pen.setTextSize(m.look.barSp(14));
            pen.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            pen.setColor(m.look.text);
            setContentDescription(name);
            setDefaultFocusHighlightEnabled(false);
            setOnClickListener(v -> act.run());
            Spoken.as(this, "android.widget.Button");
        }

        private float before() {
            return m.look.dp(icon != 0 ? 40 : color >= 0 ? 29 : 14);
        }

        private float room() {
            return Math.min(m.look.dp(140), pen.measureText(name) + 1);
        }

        @Override protected void onMeasure(int w, int h) {
            setMeasuredDimension(Math.max(m.look.dp(48), Math.round(before() + room()) + m.look.dp(14 + 8)), MeasureSpec.getSize(h));
        }

        @Override protected void drawableStateChanged() {
            super.drawableStateChanged();
            invalidate();
        }

        @Override protected void onDraw(Canvas c) {
            Look k = m.look;
            int side = k.dp(4), half = k.dp(18), y = getHeight() / 2;
            int ground = color >= 0 ? k.folder(color, true) : edge != 0 ? k.page : k.field;
            GradientDrawable g = k.shape(isPressed() ? k.press : ground, 18);
            int ring = isFocused() ? k.text : edge != 0 ? edge : id != 0 && id == top && !choosing ? k.folder(color, false) : 0;
            if (ring != 0) g.setStroke(k.dp(isFocused() ? 2 : 1.5f), ring);
            g.setBounds(side, y - half, getWidth() - side, y + half);
            g.draw(c);
            if (icon != 0) k.icon(c, icon, side + k.dp(12), y - k.dp(10), k.dp(20), edge != 0 ? edge : k.muted);
            if (color >= 0) {
                paint.setAntiAlias(true);
                paint.setColor(k.folder(color, false));
                c.drawCircle(side + k.dp(17), y, k.dp(5), paint);
            }
            CharSequence cut = TextUtils.ellipsize(name, pen, room(), TextUtils.TruncateAt.END);
            c.drawText(cut, 0, cut.length(), side + before(), y - (pen.ascent() + pen.descent()) / 2, pen);
        }
    }
}
