package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.SystemClock;
import android.view.FocusFinder;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.function.Consumer;

/**
 * Rises from the bottom over everything else. Things are added from the top down, and the one used
 * most goes last, nearest the thumb. With ask() it becomes a question: it cannot be closed by
 * accident, and it takes no touch for a moment so that nothing already on its way down answers it.
 */
@SuppressLint("ViewConstructor")
final class Sheet extends ViewGroup {
    final Main m;
    private final LinearLayout list;
    private final Foot box;
    private final View grip;
    private Consumer<Boolean> answer;
    private Pair pair;
    private Runnable gone;
    private long shown;
    private int width = 480, low = 480;
    private boolean placed, leaving;
    /** How far down it is, and how far from where the keyboard will leave it. */
    private float down, ride;

    // A finger that drags it down.
    private float fromX, fromY, base;
    private boolean dragging;
    private VelocityTracker speed;
    /** How fast the finger that closed it went, in pixels a second. */
    private float fling;
    private Spring spring;

    Sheet(Main m, String name) {
        super(m);
        this.m = m;
        list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        box = new Foot(m);
        box.addView(list);
        box.setOverScrollMode(OVER_SCROLL_IF_CONTENT_SCROLLS);
        box.setVerticalFadingEdgeEnabled(true);
        box.setFadingEdgeLength(m.look.dp(24));
        android.graphics.drawable.GradientDrawable top = m.look.shape(m.look.panel, 0);
        float r = m.look.dp(20);
        top.setCornerRadii(new float[] {r, r, r, r, 0, 0, 0, 0});
        box.setBackground(top);
        addView(box);
        grip = new Grip();
        addView(grip);
        setBackgroundColor(0x66000000);
        setAccessibilityPaneTitle(name);
    }

    Sheet title(String s) {
        TextView v = m.look.label(Look.SHEET, m.look.text, s);
        v.setAccessibilityHeading(true);
        return add(v);
    }

    Sheet text(String s) {
        return add(m.look.label(Look.HOST, m.look.muted, s));
    }

    /** `icon` may be 0 and `second` null. The sheet closes before `act` runs. */
    Sheet row(int icon, String text, String second, Runnable act) {
        return bare(line(icon, text, second, act));
    }

    /** Red, for what deletes. */
    Sheet danger(int icon, String text, Runnable act) {
        Line v = line(icon, text, null, act);
        v.text.setTextColor(m.look.danger);
        if (icon != 0) v.icon(icon, m.look.danger);
        return bare(v);
    }

    /** One of several, with a mark on the chosen one. */
    Sheet choice(String text, boolean chosen, Runnable act) {
        Line v = line(0, text, null, act);
        if (chosen) v.end(new Mark(R.drawable.i_check, m.look.accent), m.look.dp(24), 20);
        Spoken.as(v, "android.widget.RadioButton").checked(chosen);
        return bare(v);
    }

    /** Stays open when it is switched. The whole row is the switch. */
    Sheet toggle(int icon, String text, String second, boolean on, Consumer<Boolean> act) {
        Toggle t = new Toggle(m, on);
        Line v = line(icon, text, second, null).end(t, m.look.dp(48), 20);
        if (second != null) v.setMinimumHeight(m.look.dp(76));
        Runnable turn = () -> {
            t.set(!t.on());
            m.look.feel(v, t.on() ? Look.ON : Look.OFF);
            Spoken.as(v, "android.widget.Switch").checked(t.on());
            v.sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);
            act.accept(t.on());
        };
        v.act(turn);
        Spoken.as(v, "android.widget.Switch").checked(on);
        return bare(v);
    }

    Sheet line() {
        View v = new View(m);
        v.setBackgroundColor(m.look.line);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, m.look.dp(1));
        p.setMargins(m.look.dp(20), m.look.dp(4), m.look.dp(20), m.look.dp(4));
        list.addView(v, p);
        return this;
    }

    /** Anything else, with the sheet's side margins. */
    Sheet add(View v) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.setMargins(m.look.dp(20), m.look.dp(4), m.look.dp(20), m.look.dp(12));
        list.addView(v, p);
        return this;
    }

    /** Anything else, from edge to edge. */
    Sheet bare(View v) {
        list.addView(v, new LinearLayout.LayoutParams(-1, -2));
        return this;
    }

    /** How wide it may be where there is room, in dp, and in a low window. */
    Sheet wide(int width, int low) {
        this.width = width;
        this.low = low;
        return this;
    }

    /** It starts at its beginning also when not all of it fits. */
    Sheet read() {
        box.top = true;
        return this;
    }

    /** Two buttons, or one as wide as the sheet when `no` is null. `answer` runs once, with false also for Back and when another sheet takes its place. */
    Sheet ask(String no, String yes, boolean deletes, Consumer<Boolean> answer) {
        this.answer = answer;
        read();
        grip.setVisibility(GONE);
        // Another app must not lie over the question and catch or lend a tap.
        setFilterTouchesWhenObscured(true);
        Pair row = new Pair(no == null ? null : button(no, m.look.field, m.look.text, false),
                button(yes, deletes ? m.look.field : m.look.accent, deletes ? m.look.danger : m.look.onAccent, true));
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.setMargins(m.look.dp(20), m.look.dp(8), m.look.dp(20), m.look.dp(8));
        list.addView(row, p);
        pair = row;
        return this;
    }

    /** After ask(): neither answer is put forward. For what a page wants to be allowed. */
    Sheet even() {
        TextView yes = (TextView) pair.getChildAt(pair.getChildCount() - 1);
        yes.setTextColor(m.look.text);
        yes.setBackground(m.look.touch(m.look.field, 14, 0, 0));
        return this;
    }

    /** Runs when the sheet has gone, whatever closed it. */
    Sheet closed(Runnable gone) {
        this.gone = gone;
        return this;
    }

    void show() {
        shown = SystemClock.uptimeMillis();
        if (m.root.sheet() != null) m.root.sheet().take();
        m.root.sheet(this);
        if (m.root.spoken()) read();
        if (!isInTouchMode()) post(() -> box.requestFocus(FOCUS_DOWN));
    }

    void close() {
        if (m.root.sheet() == this) m.root.sheet(null);
        leave();
        Runnable g = gone;
        gone = null;
        if (g != null) g.run();
    }

    /** It was taken away before anybody had answered. */
    boolean taken;

    /** Something else needs its place, or what it was about is gone. Whoever asked gets a no all the same. */
    void take() {
        taken = answer != null;
        refuse();
    }

    /** Back, or the space around the sheet. */
    void refuse() {
        end(false);
    }

    private void end(boolean yes) {
        Consumer<Boolean> a = answer;
        answer = null;
        close();
        if (a != null) a.accept(yes);
    }

    private Line line(int icon, String text, String second, Runnable act) {
        Line v = new Line(m, text, second);
        if (icon != 0) v.icon(icon, m.look.text);
        if (act != null) v.act(() -> {
            if (leaving) return;
            close();
            act.run();
        });
        return v;
    }

    private TextView button(String text, int back, int front, boolean yes) {
        TextView v = m.look.button(text, back, front);
        v.setOnClickListener(w -> {
            if (!leaving) end(yes);
        });
        return v;
    }

    // --------------------------------------------------------------- In and out

    /** 0 is in its place and 1 below the window. */
    private void at(float part) {
        down = part * box.getHeight();
        box.setTranslationY(down + ride);
        grip.setTranslationY(down + ride);
        getBackground().setAlpha(Math.round(255 * (1 - Math.min(1, Math.max(0, part)))));
    }

    private float part() {
        return box.getHeight() == 0 ? 0 : down / box.getHeight();
    }

    /** The keyboard moves, and the sheet goes with it. */
    void ride(float y) {
        ride = y;
        at(part());
    }

    private void enter() {
        if (m.look.still()) return;
        move(1, 0, 240, null);
    }

    private void move(float from, float to, int time, Runnable done) {
        android.animation.ValueAnimator a = android.animation.ValueAnimator.ofFloat(from, to);
        a.setDuration(time);
        a.setInterpolator(Look.EASE);
        a.addUpdateListener(v -> {
            if (spring == null && !dragging) at((float) v.getAnimatedValue());
        });
        if (done != null) a.addListener(new android.animation.AnimatorListenerAdapter() {
            @Override public void onAnimationEnd(android.animation.Animator x) {
                done.run();
            }
        });
        a.start();
        at(from);
    }

    /** It has been answered or refused and only has to go. */
    private void leave() {
        if (leaving) return;
        leaving = true;
        Runnable away = () -> post(() -> {
            if (getParent() != null) ((ViewGroup) getParent()).removeView(this);
        });
        if (spring != null) spring.stop();
        spring = null;
        dragging = false;
        if (getParent() == null || !placed || m.look.still()) away.run();
        else if (fling > 0) spring = new Spring(down, box.getHeight(), fling, .30f, y -> at(y / Math.max(1, box.getHeight())), away);
        else move(part(), 1, 180, away);
    }

    /** Follows the gesture of Back a little way down, before it is known whether it will be one. */
    void lean(float part) {
        if (!leaving) at(part * m.look.dp(48) / Math.max(1, box.getHeight()));
    }

    // --------------------------------------------------------------- Touch

    /** A sheet on its way out is only a picture. */
    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        return !leaving && super.dispatchTouchEvent(e);
    }

    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        if (answer != null) return SystemClock.uptimeMillis() - shown < 400;
        if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
            fromX = e.getX();
            fromY = e.getY();
            if (spring != null) {
                spring.stop();
                spring = null;
                grab(e);
                return true;
            }
        } else if (e.getActionMasked() == MotionEvent.ACTION_MOVE && !outside(fromX, fromY) && (fromY < box.getTop() + box.getPaddingTop() || !box.canScrollVertically(-1))) {
            float dy = e.getY() - fromY;
            if (dy > ViewConfiguration.get(m).getScaledTouchSlop() && dy > 1.2f * Math.abs(e.getX() - fromX)) {
                grab(e);
                return true;
            }
        }
        return false;
    }

    private void grab(MotionEvent e) {
        dragging = true;
        base = down;
        fromY = e.getY();
        speed = VelocityTracker.obtain();
    }

    /** Not a click listener: a sheet that can be clicked is read as one lump by a screen reader. */
    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        int what = e.getActionMasked();
        if (dragging) {
            speed.addMovement(e);
            float y = Math.max(0, base + e.getY() - fromY);
            at(y / Math.max(1, box.getHeight()));
            if (what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL) {
                speed.computeCurrentVelocity(1000);
                float v = speed.getYVelocity();
                speed.recycle();
                dragging = false;
                if (what == MotionEvent.ACTION_UP && (y > .3f * box.getHeight() && v > -m.look.dp(200) || v > m.look.dp(600))) {
                    fling = Math.max(v, m.look.dp(400));
                    refuse();
                } else {
                    spring = new Spring(y, 0, v, .30f, to -> at(to / Math.max(1, box.getHeight())), () -> spring = null);
                }
            }
            return true;
        }
        if (what == MotionEvent.ACTION_UP && answer == null && outside(fromX, fromY) && outside(e.getX(), e.getY())) refuse();
        return true;
    }

    private boolean outside(float x, float y) {
        return y < box.getTop() || x < box.getLeft() || x >= box.getRight();
    }

    /** Focus stays inside as long as the sheet is open. */
    @Override public View focusSearch(View from, int direction) {
        return FocusFinder.getInstance().findNextFocus(this, from, direction);
    }

    // --------------------------------------------------------------- Places

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        Places at = m.root.at;
        int foot = Math.max(at.bottom, m.root.keyboard()), w = Math.min(at.sheet.w(), m.look.dp(at.low ? low : width));
        // What is scrolled goes under the edge below the grip.
        box.setPadding(0, m.look.dp(grip.getVisibility() == VISIBLE ? 20 : 24), 0, 0);
        list.setPadding(0, 0, 0, m.look.dp(8) + foot);
        box.measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(at.sheet.h(), MeasureSpec.AT_MOST));
        int x = at.near(w), y = b - t - box.getMeasuredHeight();
        box.layout(x, y, x + w, b - t);
        // As high as anything to touch, but most of it lies above the sheet, where a tap closes it anyway.
        int half = m.look.dp(24);
        grip.layout(x + w / 2 - half, y + m.look.dp(20) - 2 * half, x + w / 2 + half, y + m.look.dp(20));
        if (!placed) {
            placed = true;
            enter();
        }
    }

    /** Shows that the sheet can be dragged. */
    private final class Grip extends View {
        Grip() {
            super(Sheet.this.m);
            setContentDescription(m.core.say("Stäng"));
            setOnClickListener(v -> refuse());
            setFocusable(false);
            Spoken.as(this, "android.widget.Button");
        }

        @Override protected void onDraw(Canvas c) {
            Paint p = m.look.pen(Look.ROW, m.look.outline);
            float x = getWidth() / 2f, y = getHeight() - m.look.dp(12), w = m.look.dp(18), h = m.look.dp(4);
            p.setAlpha(120);
            c.drawRoundRect(x - w, y, x + w, y + h, h / 2, h / 2, p);
        }
    }

    /** A picture that says nothing by itself. */
    final class Mark extends View {
        private final int icon, color;

        Mark(int icon, int color) {
            super(Sheet.this.m);
            this.icon = icon;
            this.color = color;
        }

        @Override protected void onDraw(Canvas c) {
            float s = m.look.dp(24);
            m.look.icon(c, icon, (getWidth() - s) / 2, (getHeight() - s) / 2, s, color);
        }
    }

    /** Two buttons beside each other when both fit on one line, or else with the main one lowest. */
    private final class Pair extends ViewGroup {
        Pair(View no, View yes) {
            super(Sheet.this.m);
            if (no != null) addView(no);
            addView(yes);
        }

        private boolean beside(int w) {
            int half = (w - m.look.dp(12)) / 2;
            if (getChildCount() == 1) return false;
            for (int i = 0; i < 2; i++) {
                getChildAt(i).measure(MeasureSpec.UNSPECIFIED, MeasureSpec.UNSPECIFIED);
                if (getChildAt(i).getMeasuredWidth() > half) return false;
            }
            return m.look.step == 0;
        }

        @Override protected void onMeasure(int ws, int hs) {
            int w = MeasureSpec.getSize(ws), gap = m.look.dp(12), high = 0;
            boolean beside = beside(w);
            for (int i = 0; i < getChildCount(); i++) {
                getChildAt(i).measure(MeasureSpec.makeMeasureSpec(beside ? (w - gap) / 2 : w, MeasureSpec.EXACTLY), MeasureSpec.UNSPECIFIED);
                int h = getChildAt(i).getMeasuredHeight();
                high = beside ? Math.max(high, h) : high + h + (i == 0 ? m.look.dp(8) : 0);
            }
            setMeasuredDimension(w, high);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            View no = getChildAt(0), yes = getChildAt(getChildCount() - 1);
            if (no == yes) {
                yes.layout(0, 0, r - l, b - t);
                return;
            }
            boolean beside = no.getMeasuredWidth() < r - l;
            no.layout(0, 0, no.getMeasuredWidth(), beside ? b - t : no.getMeasuredHeight());
            if (beside) yes.layout(r - l - yes.getMeasuredWidth(), 0, r - l, b - t);
            else yes.layout(0, b - t - yes.getMeasuredHeight(), r - l, b - t);
        }
    }
}
