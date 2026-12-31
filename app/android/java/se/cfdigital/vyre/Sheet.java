package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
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
    private final ScrollView box;
    private Consumer<Boolean> answer;
    private Runnable gone;
    private long shown;

    Sheet(Main m, String name) {
        super(m);
        this.m = m;
        list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(0, m.look.dp(20), 0, m.look.dp(8));
        box = new ScrollView(m);
        box.addView(list);
        box.setBackground(m.look.shape(m.look.panel, 20));
        addView(box);
        setBackgroundColor(0x66000000);
        setClipToPadding(false);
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
        return add(line(icon, text, second, act));
    }

    /** Red, for what deletes. */
    Sheet danger(int icon, String text, Runnable act) {
        TextView v = line(icon, text, null, act);
        v.setTextColor(m.look.danger);
        return add(v);
    }

    /** One of several, with a mark on the chosen one. */
    Sheet choice(String text, boolean chosen, Runnable act) {
        TextView v = line(chosen ? R.drawable.i_check : 0, text, null, act);
        v.setSelected(chosen);
        return add(v);
    }

    /** Stays open when it is switched. */
    Sheet toggle(int icon, String text, String second, boolean on, Consumer<Boolean> act) {
        LinearLayout row = new LinearLayout(m);
        Toggle t = new Toggle(m, on);
        TextView v = line(icon, text, second, null);
        row.addView(v, new LinearLayout.LayoutParams(0, -2, 1));
        row.addView(t, new LinearLayout.LayoutParams(m.look.dp(48), m.look.dp(48)));
        row.setPadding(0, 0, m.look.dp(20), 0);
        row.setOnClickListener(w -> {
            t.set(!t.on());
            act.accept(t.on());
        });
        list.addView(row);
        return this;
    }

    Sheet line() {
        View v = new View(m);
        v.setBackgroundColor(m.look.line);
        list.addView(v, new LinearLayout.LayoutParams(-1, m.look.dp(1)));
        return this;
    }

    /** Anything else, with the sheet's side margins. */
    Sheet add(View v) {
        if (!v.hasOnClickListeners()) v.setPadding(m.look.dp(20), m.look.dp(4), m.look.dp(20), m.look.dp(12));
        list.addView(v, new LinearLayout.LayoutParams(-1, -2));
        return this;
    }

    /** Two buttons. `answer` runs once, with false also for Back and when another sheet takes its place. */
    Sheet ask(String no, String yes, boolean deletes, Consumer<Boolean> answer) {
        this.answer = answer;
        LinearLayout row = new LinearLayout(m);
        row.setPadding(m.look.dp(16), m.look.dp(4), m.look.dp(16), m.look.dp(4));
        button(row, no, m.look.field, m.look.text, false);
        button(row, yes, deletes ? m.look.field : m.look.accent, deletes ? m.look.danger : m.look.onAccent, true);
        list.addView(row);
        return this;
    }

    /** Runs when the sheet has gone, whatever closed it. */
    Sheet closed(Runnable gone) {
        this.gone = gone;
        return this;
    }

    void show() {
        shown = android.os.SystemClock.uptimeMillis();
        if (m.root.sheet() != null) m.root.sheet().refuse();
        m.root.sheet(this);
    }

    void close() {
        if (getParent() != null) m.root.sheet(null);
        Runnable g = gone;
        gone = null;
        if (g != null) g.run();
    }

    /** Back, or the space above the sheet. */
    void refuse() {
        end(false);
    }

    private void end(boolean yes) {
        Consumer<Boolean> a = answer;
        answer = null;
        close();
        if (a != null) a.accept(yes);
    }

    private TextView line(int icon, String text, String second, Runnable act) {
        TextView v = m.look.label(Look.ROW, m.look.text, second == null ? text : text + "\n" + second);
        v.setMinHeight(m.look.dp(52));
        v.setGravity(Gravity.CENTER_VERTICAL);
        v.setPadding(m.look.dp(20), 0, m.look.dp(20), 0);
        if (icon != 0) {
            android.graphics.drawable.Drawable d = m.getDrawable(icon).mutate();
            d.setTint(m.look.text);
            v.setCompoundDrawablesRelativeWithIntrinsicBounds(d, null, null, null);
            v.setCompoundDrawablePadding(m.look.dp(14));
        }
        if (act != null) v.setOnClickListener(w -> {
            close();
            act.run();
        });
        return v;
    }

    private void button(LinearLayout row, String text, int back, int front, boolean yes) {
        TextView v = m.look.label(Look.BUTTON, front, text);
        v.setGravity(Gravity.CENTER);
        v.setBackground(m.look.shape(back, 14));
        v.setOnClickListener(w -> end(yes));
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, m.look.dp(50), 1);
        p.setMargins(m.look.dp(4), 0, m.look.dp(4), 0);
        row.addView(v, p);
    }

    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        return answer != null && android.os.SystemClock.uptimeMillis() - shown < 400;
    }

    /** Not a click listener: a sheet that can be clicked is read as one lump by a screen reader. */
    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (e.getAction() == MotionEvent.ACTION_UP && answer == null && e.getY() < box.getTop()) refuse();
        return true;
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int from = getPaddingLeft(), to = r - l - getPaddingRight(), w = Math.min(to - from, m.look.dp(480));
        int room = b - t - getPaddingTop() - m.look.dp(56);
        list.setPadding(0, m.look.dp(20), 0, m.look.dp(8) + getPaddingBottom());
        box.measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(room, MeasureSpec.AT_MOST));
        int x = m.look.left ? from : to - w;
        box.layout(x, b - t - box.getMeasuredHeight(), x + w, b - t);
    }
}
