package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import java.util.List;

/**
 * Comes up when the tabs button is held: the last used tabs with the very last one lowest, just
 * above the thumb. The same finger can slide to a row and let go there, or let go at once and tap.
 */
@SuppressLint("ViewConstructor")
final class Quick extends ViewGroup {
    /** The finger that opened it is still down. */
    boolean held;
    private final Main m;
    private final LinearLayout box;
    private View under;
    private float fromX = -1, fromY;
    private boolean moved, leaving, placed;

    Quick(Main m, boolean held) {
        super(m);
        this.m = m;
        this.held = held;
        setBackgroundColor(0x66000000);
        setAccessibilityPaneTitle(m.core.say("Senaste flikar"));
        box = new LinearLayout(m);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackground(m.look.shape(m.look.panel, 20));
        box.setPadding(0, m.look.dp(8), 0, m.look.dp(8));
        boolean low = m.root.at.h < m.look.dp(500);
        String id = m.tab.get("id");
        int closed = Main.number(m.tab.get("closed"));
        LinearLayout acts = new LinearLayout(m);
        acts.setOrientation(low ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        box.addView(acts, new LinearLayout.LayoutParams(-1, -2));
        act(acts, low, R.drawable.i_private, m.core.say("Ny privat flik"), true, () -> m.lists.newTab(true));
        act(acts, low, R.drawable.i_undo, closed > 1 ? m.core.say("Öppna %1 stängda flikar igen", closed) : m.core.say("Öppna stängd flik igen"), closed > 0, () -> m.core.turn("reopen"));
        act(acts, low, R.drawable.i_close, m.core.say("Stäng fliken"), true, () -> m.core.turn(Core.line("close", id)));
        List<String[]> last = m.core.rows("recent", low ? 3 : 5);
        if (!last.isEmpty()) {
            View line = new View(m);
            line.setBackgroundColor(m.look.line);
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, m.look.dp(1));
            p.setMargins(m.look.dp(16), m.look.dp(4), m.look.dp(16), m.look.dp(4));
            box.addView(line, p);
        }
        for (int i = last.size() - 1; i >= 0; i--) {
            String[] t = last.get(i);
            if (t.length < 4) continue;
            Line v = new Line(m, t[2], t[3].isEmpty() ? null : t[3]);
            v.setPadding(0, 0, m.look.dp(16), 0);
            v.cut();
            row(t[3].isEmpty() ? v.begin(16, 54).icon(R.drawable.i_search, m.look.muted) : v.begin(14, 54).tile(t[3]), () -> m.core.turn(Core.line("show", t[1])));
            v.setMinimumHeight(m.look.dp(52));
            box.addView(v, new LinearLayout.LayoutParams(-1, -2));
        }
        addView(box);
        if (!isInTouchMode()) post(() -> box.requestFocus(FOCUS_UP));
    }

    /** Low windows have the three as icons beside each other. */
    private void act(LinearLayout acts, boolean low, int icon, String name, boolean able, Runnable run) {
        View v;
        if (low) {
            Key k = new Key(m, icon, () -> chosen(run)).named(name);
            k.set(icon, m.look.text);
            k.able(able);
            acts.addView(v = k, new LinearLayout.LayoutParams(0, m.look.dp(52), 1));
        } else {
            Line l = new Line(m, name, null).begin(16, 54).icon(icon, m.look.text);
            row(l, run);
            l.setPadding(l.getPaddingLeft(), 0, m.look.dp(16), 0);
            l.setMinimumHeight(m.look.dp(48));
            l.setEnabled(able);
            l.setAlpha(able ? 1 : .38f);
            acts.addView(v = l, new LinearLayout.LayoutParams(-1, -2));
        }
        v.setTag(run);
    }

    private void row(Line v, Runnable run) {
        v.act(() -> chosen(run));
        v.setBackground(m.look.touch(0, 14, 6, 1));
        v.setTag(run);
    }

    private void chosen(Runnable run) {
        if (leaving) return;
        m.root.quick(null);
        // Whatever is open belongs to the tab that was on show.
        m.root.screen(null);
        run.run();
    }

    // --------------------------------------------------------------- The finger that opened it

    void track(MotionEvent e) {
        int what = e.getActionMasked();
        if (fromX < 0) {
            fromX = e.getX();
            fromY = e.getY();
        }
        if (Math.hypot(e.getX() - fromX, e.getY() - fromY) > ViewConfiguration.get(m).getScaledTouchSlop()) moved = true;
        if (moved) at(find(box, e.getX() - box.getLeft(), e.getY() - box.getTop()));
        if (what == MotionEvent.ACTION_CANCEL) {
            held = false;
            at(null);
        } else if (what == MotionEvent.ACTION_UP) {
            held = false;
            View v = under;
            if (v != null) chosen((Runnable) v.getTag());
            else if (moved && !near(e)) m.root.quick(null);
        }
    }

    /** Back at the button: the card stays, and works by taps. */
    private boolean near(MotionEvent e) {
        return Math.hypot(e.getX() - fromX, e.getY() - fromY) < m.look.dp(32);
    }

    private void at(View v) {
        if (v == under) return;
        if (under != null) under.setSelected(false);
        under = v;
        if (v == null) return;
        v.setSelected(true);
        m.look.feel(v, Look.TICK);
    }

    private static View find(ViewGroup in, float x, float y) {
        for (int i = 0; i < in.getChildCount(); i++) {
            View v = in.getChildAt(i);
            if (x < v.getLeft() || x >= v.getRight() || y < v.getTop() || y >= v.getBottom()) continue;
            if (v.getTag() != null) return v.isEnabled() ? v : null;
            if (v instanceof ViewGroup) return find((ViewGroup) v, x - v.getLeft(), y - v.getTop());
        }
        return null;
    }

    // --------------------------------------------------------------- In and out, and places

    void leave() {
        if (leaving) return;
        leaving = true;
        held = false;
        Runnable away = () -> post(() -> {
            if (getParent() != null) ((ViewGroup) getParent()).removeView(this);
        });
        if (m.look.still() || !placed) away.run();
        else animate().alpha(0).setDuration(120).setInterpolator(Look.EASE).withEndAction(away);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        return !leaving && super.dispatchTouchEvent(e);
    }

    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_UP) m.root.quick(null);
        return true;
    }

    @Override public View focusSearch(View from, int direction) {
        return android.view.FocusFinder.getInstance().findNextFocus(this, from, direction);
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        Places at = m.root.at;
        int gap = m.look.dp(8), w = Math.min(at.sheet.w() - 2 * gap, m.look.dp(m.look.step == 0 ? 292 : 360)), foot = at.dock.t - gap;
        box.measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(foot - at.top, MeasureSpec.AT_MOST));
        // Beside the thumb, but in a large window over the button and not out at the edge.
        int x = Math.max(at.sheet.l + gap, Math.min(at.sheet.r - gap - w, m.look.left ? Math.max(at.near(w), at.row.l) + gap : Math.min(at.near(w), at.row.r - w) - gap));
        box.layout(x, foot - box.getMeasuredHeight(), x + w, foot);
        if (placed) return;
        placed = true;
        if (m.look.still()) return;
        setAlpha(0);
        box.setPivotX(m.look.left ? 0 : w);
        box.setPivotY(box.getMeasuredHeight());
        box.setScaleX(.96f);
        box.setScaleY(.96f);
        animate().alpha(1).setDuration(120).setInterpolator(Look.EASE);
        box.animate().scaleX(1).scaleY(1).setDuration(120).setInterpolator(Look.EASE);
    }
}
