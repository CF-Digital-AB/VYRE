package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.os.Bundle;
import android.text.TextPaint;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.animation.AnimationUtils;
import android.widget.OverScroller;
import java.util.ArrayList;
import java.util.List;

/**
 * A list of any length that only has views for the rows that are seen, and two more each way. The
 * heights are known before a row is drawn, so where everything stands is worked out in Lay. A
 * touch counts against where the rows will stand and not where they are on their way from.
 */
@SuppressLint("ViewConstructor")
final class Rows extends ViewGroup {
    final Main m;
    final Owner owner;
    /** A list that is shorter than its place rests against the lower edge. */
    private final boolean low;
    private final Look k;

    private List<Item> items = List.of();
    private Lay lay;
    /** Where each row stands from the top of the list. Not Lay's own while a lifted row has others make room. */
    private int[] stand = {};
    /** The view of each row, or null for the ones out of sight. */
    private Row[] shown = {};
    private final ArrayList<Row> spare = new ArrayList<>();
    private int scroll, left, wide;
    private Runnable watch;

    Rows(Main m, Owner owner, boolean low) {
        super(m);
        this.m = m;
        this.owner = owner;
        this.low = low;
        k = m.look;
        ViewConfiguration v = ViewConfiguration.get(m);
        slop = v.getScaledTouchSlop();
        slowest = v.getScaledMinimumFlingVelocity();
        fastest = v.getScaledMaximumFlingVelocity();
        wheel = v.getScaledVerticalScrollFactor();
        fling = new OverScroller(m);
        setFocusable(true);
        setDefaultFocusHighlightEnabled(false);
        setVerticalScrollBarEnabled(true);
        colours();
    }

    private boolean back;
    private Runnable outside;

    /** A screen reader begins with the lowest row. */
    void reverse() {
        back = true;
    }

    /** What a tap beside the rows does. */
    void outside(Runnable r) {
        outside = r;
    }

    /** The height of a row in pixels. */
    int tall(int index) {
        return lay == null || index >= lay.count() ? 0 : lay.tall[index];
    }

    /** Runs when the list has been scrolled or changed. */
    void watch(Runnable r) {
        watch = r;
    }

    // --------------------------------------------------------------- Text

    private final TextPaint[] pens = new TextPaint[Look.SLIM + 1];
    private final float[] highs = new float[Look.SLIM + 1];

    /** The same one each time, so set its colour before it is used. */
    TextPaint pen(int style) {
        if (pens[style] == null) pens[style] = new TextPaint(k.pen(style, k.text));
        return pens[style];
    }

    /** The height of a line. */
    float high(int style) {
        if (highs[style] == 0) {
            Paint.FontMetrics f = pen(style).getFontMetrics();
            highs[style] = (float) Math.ceil(f.descent - f.ascent);
        }
        return highs[style];
    }

    /** The theme or the size of text has changed. The owner calls show() after it. */
    void colours() {
        java.util.Arrays.fill(pens, null);
        java.util.Arrays.fill(highs, 0);
        setBackgroundColor(k.page);
        setVerticalScrollbarThumbDrawable(k.shape(k.outline & 0xffffff | 0x80000000, 2));
        setScrollBarSize(k.dp(3));
    }

    /** Pictures of sites have come. */
    void again() {
        for (Row r : shown) if (r != null) r.invalidate();
    }

    // --------------------------------------------------------------- What is shown

    /** The row that the owner is being asked about just now, 0 for none. What changes because of it moves around it. */
    private long near;
    private int wanted = -1;
    private float part;

    /** The rows have changed. With `animate` those that are left move to their new places. */
    void show(List<Item> now, boolean animate) {
        items = now;
        if (wide == 0) return;
        change(animate, scroll, getHeight());
    }

    private void change(boolean animate, int from, int high) {
        float[] was = seen();
        Lay old = lay;
        Row[] had = shown;
        int n = items.size(), h = getHeight();
        long[] ids = new long[n];
        int[] tall = new int[n];
        for (int i = 0; i < n; i++) {
            ids[i] = items.get(i).id;
            tall[i] = Row.tall(this, items.get(i), wide);
        }
        grows = false;
        for (int i = 0; i < n; i++) {
            if (items.get(i).tall < 0) grows = true;
            if (items.get(i).tall != Item.REST) continue;
            int others = -tall[i];
            for (int t : tall) others += t;
            tall[i] = Math.max(tall[i], h - others);
        }
        lay = new Lay(ids, tall);
        shown = new Row[n];
        int heardAt = -1, heardPart = 0;
        for (int j = 0; j < had.length; j++) {
            Row r = had[j];
            if (r == null) continue;
            int i = lay.index(old.ids[j]);
            if (i < 0 && r.isHeard()) {
                heardAt = j;
                heardPart = r.heard();
            }
            if (i >= 0) {
                shown[i] = r;
                r.show(items.get(i));
            } else if (animate && !k.still() && old.ids[j] != gone && r.getTranslationX() == 0) {
                ghosts.add(new Ghost(r, was[j]));
            } else {
                free(r);
            }
        }
        gone = 0;
        // Around a row that has just been moved there is nothing to hold on to.
        scroll = old == null || state == DROP ? lay.clamp(from, h, low) : lay.keep(old, from, h, low, near);
        settle();
        if (wanted >= 0) scroll = lay.hold(Math.min(wanted, n - 1), part, h, low);
        wanted = -1;
        if (animate && old != null && !k.still()) glide(old, was);
        else rest();
        if (focus != 0 && lay.index(focus) < 0) focus = old == null ? 0 : after(old, old.index(focus));
        place();
        if (heardAt >= 0) {
            int next = lay.index(after(old, heardAt)), p = heardPart;
            if (next >= 0) post(() -> {
                if (next < shown.length && shown[next] != null) shown[next].listen(p);
            });
        }
        if (watch != null) watch.run();
    }

    /** What is being done with a finger goes on if its row is still there. */
    private void settle() {
        stand = lay.top;
        if (state == DROP) {
            drag = null;
            return;
        }
        if (swept != 0 && lay.index(swept) < 0) {
            swept = 0;
            sweep = 0;
            if (state == SWIPE) state = DEAD;
        }
        if (lifted != 0) {
            int i = lay.index(lifted);
            if (i < 0) {
                state = DEAD;
                lifted = 0;
                drag = null;
                pointed = null;
                return;
            }
            boolean under = drag != null && drag.low;
            drag = new Lay.Drag(i, under);
            allowed();
        } else if ((state == DOWN || state == HELD) && down != 0 && lay.index(down) < 0) {
            quiet();
            state = DEAD;
        }
    }

    /** The first row after `at` of the old ones that is left and can be used, or else the last before it. */
    private long after(Lay old, int at) {
        if (at < 0) return 0;
        for (int j = at; j < old.count(); j++) if (usable(lay.index(old.ids[j]))) return old.ids[j];
        for (int j = at; j >= 0; j--) if (usable(lay.index(old.ids[j]))) return old.ids[j];
        return 0;
    }

    private boolean usable(int i) {
        return i >= 0 && (items.get(i).taps || items.get(i).buttons.length > 0);
    }

    /** Scrolls so that the row stands at `part` of the height, 0 at the top. */
    void hold(int index, float part) {
        if (lay == null || wide == 0) {
            wanted = index;
            this.part = part;
            return;
        }
        if (index < 0 || index >= lay.count()) return;
        stop();
        to(lay.hold(index, part, getHeight(), low));
    }

    /** Scrolls no more than it takes to see the row. */
    void reveal(int index) {
        if (lay == null || index < 0 || index >= lay.count()) return;
        stop();
        to(lay.reveal(index, scroll, items.get(index).band != 0 ? bandHigh() : 0, getHeight(), low));
    }

    /** The height of a band at the upper edge. */
    private int bandHigh() {
        for (Item i : items) if (i.kind == Item.BAND) return Row.tall(this, i, wide);
        return 0;
    }

    boolean sees(int index) {
        return lay != null && index >= 0 && index < lay.count() && lay.top[index] >= scroll && lay.top[index] + lay.tall[index] <= scroll + getHeight();
    }

    int scrolled() {
        return scroll;
    }

    /** Before the first layout, or later. */
    void scrolled(int y) {
        if (wide == 0) scroll = y;
        else to(lay.clamp(y, getHeight(), low));
    }

    /** The row at the upper edge, or null. */
    Item first() {
        int i = lay == null ? -1 : lay.at(Math.max(0, scroll));
        return i < 0 ? null : items.get(i);
    }

    /** A finger is on the list. Whoever has news that can wait should wait. */
    boolean touched() {
        return state != NONE;
    }

    int index(Row r) {
        for (int i = 0; i < shown.length; i++) if (shown[i] == r) return i;
        return -1;
    }

    // --------------------------------------------------------------- Places

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int w = r - l, before = wide;
        // On a wide window the rows keep a width that can be read, and stay where the thumb is when it lies down.
        Configuration c = getResources().getConfiguration();
        wide = Math.min(w, k.dp(640));
        left = c.screenHeightDp >= 480 ? (w - wide) / 2 : k.left ? 0 : w - wide;
        int was = height;
        height = b - t;
        if (lay == null || wide != before || was != height && grows) {
            stop();
            change(false, scroll, height);
        } else if (was != height) {
            // The keyboard: what rests on the lower edge goes with it.
            scroll = lay.clamp(low ? scroll + was - height : scroll, height, low);
        }
        place();
    }

    private int height;
    /** The height of some row depends on the height of the list. */
    private boolean grows;

    /** Where every row is seen at this moment, also on its way. */
    private float[] seen() {
        if (lay == null) return new float[0];
        float[] out = new float[stand.length];
        float left = 1 - share();
        for (int i = 0; i < out.length; i++) out[i] = stand[i] - scroll + (from == null ? 0 : from[i] * left);
        if (drag != null) out[drag.row] = liftY;
        return out;
    }

    /** Gives every row that is within reach a view, and puts each where it is now. */
    private void place() {
        if (lay == null || wide == 0) return;
        int h = getHeight(), reach = 2 * k.dp(56), n = shown.length;
        float left = 1 - share();
        int band = band();
        for (int pass = 0; pass < 2; pass++) for (int i = 0; i < n; i++) {
            float shift = i == band ? stick(band) - (stand[i] - scroll) : drag != null && drag.row == i ? liftY - (stand[i] - scroll) : from == null ? 0 : from[i] * left;
            float y = stand[i] - scroll + shift;
            boolean in = y + lay.tall[i] > -reach && y < h + reach || drag != null && drag.row == i;
            if (pass == 0) {
                if (!in && shown[i] != null) {
                    spare.add(shown[i]);
                    shown[i] = null;
                }
                continue;
            }
            if (!in) continue;
            if (shown[i] == null) {
                shown[i] = take();
                shown[i].show(items.get(i));
            }
            Row r = shown[i];
            int top = stand[i] - scroll, tall = lay.tall[i];
            if (r.getWidth() != wide || r.getHeight() != tall || r.getLeft() != this.left) {
                r.measure(MeasureSpec.makeMeasureSpec(wide, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(tall, MeasureSpec.EXACTLY));
                r.layout(this.left, top, this.left + wide, top + tall);
            } else {
                r.offsetTopAndBottom(top - r.getTop());
            }
            r.setTranslationY(shift);
            r.setTranslationX(lay.ids[i] == swept ? sweep : 0);
            r.setAlpha(from != null && fresh[i] ? 1 - left : 1);
            boolean up = drag != null && drag.row == i;
            r.lifted(up, up ? colour : 0);
            r.stuck(i == band);
            r.aimed(pointed != null && items.get(i) == pointed);
            r.setTranslationZ(up || lay.ids[i] == raised ? k.dp(2) : i == band ? 1 : 0);
            r.ring(isFocused() && !isInTouchMode() && lay.ids[i] == focus ? focusPart : -1);
            r.setVisibility(VISIBLE);
        }
        if (back) for (int i = 0; i < n; i++) if (shown[i] != null) shown[i].setAccessibilityTraversalAfter(i + 1 < n && shown[i + 1] != null ? shown[i + 1].getId() : NO_ID);
        for (Ghost g : ghosts) {
            g.row.setTranslationY(g.y - g.row.getTop());
            g.row.setAlpha(left);
        }
        for (Row r : spare) if (r.getVisibility() != INVISIBLE) r.setVisibility(INVISIBLE);
    }

    private Row take() {
        if (!spare.isEmpty()) return spare.remove(spare.size() - 1);
        Row r = new Row(this);
        r.setId(generateViewId());
        addViewInLayout(r, -1, new LayoutParams(-1, -2), true);
        return r;
    }

    private void free(Row r) {
        r.setAlpha(1);
        r.setTranslationX(0);
        r.setTranslationY(0);
        spare.add(r);
    }

    /** The band of the folder whose rows are at the upper edge, or -1. It stays there while they scroll by. */
    private int band() {
        int i = scroll <= 0 ? -1 : lay.at(scroll);
        if (i < 0) return -1;
        Item it = items.get(i);
        int b = it.kind == Item.BAND ? i : it.band == 0 ? -1 : lay.index(it.band);
        return b >= 0 && lay.top[b] < scroll && b + 1 < items.size() && items.get(b + 1).band == items.get(b).id ? b : -1;
    }

    /** Where that band is seen. */
    private int stick(int band) {
        int end = band + 1;
        while (end < items.size() && items.get(end).band == items.get(band).id) end++;
        return Lay.stick(scroll, lay.tall[band], end < lay.count() ? lay.top[end] : lay.total);
    }

    /** The row under a point, or -1. */
    private int hit(float y) {
        int b = band();
        if (b >= 0 && y < stick(b) + lay.tall[b]) return b;
        return lay.at(Math.round(y) + scroll);
    }

    // --------------------------------------------------------------- Movement

    /** How far each row is from its place, and which ones are new. Null when nothing moves. */
    private float[] from;
    private boolean[] fresh;
    private long began;
    private static final int TIME = 160;
    private boolean asked;
    /** Drawn above the others until everything rests. */
    private long raised;
    private final OverScroller fling;
    private int flung;
    private Spring spring;

    /** A row that has gone and fades where it was. */
    private static final class Ghost {
        final Row row;
        float y;

        Ghost(Row row, float y) {
            this.row = row;
            this.y = y;
        }
    }

    private final ArrayList<Ghost> ghosts = new ArrayList<>();

    private float share() {
        if (from == null) return 1;
        float t = Math.min(1, (AnimationUtils.currentAnimationTimeMillis() - began) / (float) TIME);
        return Look.EASE.getInterpolation(Math.max(0, t));
    }

    private void glide(Lay old, float[] was) {
        int n = lay.count(), h = getHeight();
        from = new float[n];
        fresh = new boolean[n];
        boolean moves = !ghosts.isEmpty();
        for (int i = 0; i < n; i++) {
            int j = old.index(lay.ids[i]);
            if (j < 0) fresh[i] = true;
            else from[i] = Math.max(-h, Math.min(h, was[j] - (stand[i] - scroll)));
            moves |= j < 0 || Math.abs(from[i]) >= 1;
        }
        if (!moves) {
            rest();
            return;
        }
        began = AnimationUtils.currentAnimationTimeMillis();
        next();
    }

    private void rest() {
        from = null;
        fresh = null;
        raised = 0;
        for (Ghost g : ghosts) free(g.row);
        ghosts.clear();
    }

    private void next() {
        if (asked) return;
        asked = true;
        postOnAnimation(this::frame);
    }

    private void frame() {
        asked = false;
        boolean more = false;
        if (fling.computeScrollOffset()) {
            int y = fling.getCurrY(), by = y - flung;
            flung = y;
            if (by != 0 && !by(by)) fling.forceFinished(true);
            more = !fling.isFinished();
        }
        if (from != null) {
            if (AnimationUtils.currentAnimationTimeMillis() - began >= TIME) rest();
            else more = true;
        }
        if (state == DRAG && drag != null) more |= pull();
        place();
        if (more) next();
    }

    private void stop() {
        fling.forceFinished(true);
    }

    /** False when the list is already as far as it goes. */
    private boolean by(int by) {
        int y = lay.clamp(scroll + by, getHeight(), low);
        if (y == scroll) return false;
        for (Ghost g : ghosts) g.y -= y - scroll;
        scroll = y;
        awakenScrollBars();
        place();
        // Android's own lists send nothing in it either. A screen reader waits for the event it gives.
        onScrollChanged(0, 0, 0, 0);
        if (watch != null) watch.run();
        return true;
    }

    private void to(int y) {
        by(y - scroll);
    }

    // --------------------------------------------------------------- Fingers

    private static final int NONE = 0, DOWN = 1, SCROLL = 2, SWIPE = 3, HELD = 4, DRAG = 5, DEAD = 6, DROP = 7;
    private final int slop, slowest, fastest;
    private final float wheel;
    private int state = NONE, finger;
    private float downX, downY, lastY;
    private long down;
    private int downPart;
    private boolean aside;
    private VelocityTracker speed;
    private final Runnable press = () -> press(downPart);
    private final Runnable held = this::held;
    /** The row that is pushed aside, how far, and what its end does. */
    private long swept, gone;
    private float sweep;
    private boolean past;
    private Runnable out;

    /** The rows are only pictures of themselves: every touch is taken here. */
    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        return true;
    }

    private void press(int part) {
        int i = lay == null ? -1 : lay.index(down);
        if (i >= 0 && shown[i] != null && (part < 0 || part > 0 || items.get(i).taps)) shown[i].press(part);
    }

    private void quiet() {
        removeCallbacks(press);
        removeCallbacks(held);
        press(-1);
    }

    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (lay == null) return false;
        int what = e.getActionMasked();
        if (what == MotionEvent.ACTION_DOWN) {
            down(e);
            return true;
        }
        if (state == NONE) return false;
        if (speed != null) speed.addMovement(e);
        int p = e.findPointerIndex(finger);
        switch (what) {
            case MotionEvent.ACTION_POINTER_DOWN:
                quiet();
                if (state == DRAG) drop(false);
                else if (state == SWIPE) back(0);
                if (state != SCROLL) state = DEAD;
                break;
            case MotionEvent.ACTION_MOVE:
                if (p >= 0) move(e.getX(p), e.getY(p));
                break;
            case MotionEvent.ACTION_POINTER_UP:
                if (e.getPointerId(e.getActionIndex()) == finger) {
                    // The finger that is left goes on with the list.
                    int other = e.getActionIndex() == 0 ? 1 : 0;
                    finger = e.getPointerId(other);
                    lastY = e.getY(other);
                }
                break;
            case MotionEvent.ACTION_UP:
                if (p >= 0) up(e.getX(p), e.getY(p));
                end();
                break;
            case MotionEvent.ACTION_CANCEL:
                quiet();
                if (state == DRAG) drop(false);
                else if (state == SWIPE) back(0);
                end();
                break;
            default: break;
        }
        return true;
    }

    private void end() {
        state = NONE;
        if (speed != null) speed.recycle();
        speed = null;
        if (then != null) {
            Runnable t = then;
            then = null;
            t.run();
        }
    }

    private Runnable then;

    /** Runs at once, or when the finger that is on the list has left it. The last one asked for is the one that runs. */
    void later(Runnable r) {
        if (touched()) then = r;
        else r.run();
    }

    private void down(MotionEvent e) {
        // A row on its way out is out before the next touch looks for one, so that quick fingers close one after another.
        if (out != null) finish();
        boolean moving = !fling.isFinished();
        stop();
        speed = VelocityTracker.obtain();
        speed.addMovement(e);
        finger = e.getPointerId(0);
        downX = e.getX();
        downY = lastY = e.getY();
        int i = downX < left || downX >= left + wide ? -1 : hit(downY);
        down = i < 0 ? 0 : lay.ids[i];
        state = DOWN;
        aside = false;
        if (spring != null) {
            spring.stop();
            spring = null;
            if (i >= 0 && down == swept) {
                downX -= sweep;
                state = SWIPE;
                return;
            }
            sweep = 0;
            swept = 0;
        }
        if (moving) {
            // Stopping the list is all that this touch does.
            state = SCROLL;
            return;
        }
        if (i < 0) {
            aside = outside != null;
            return;
        }
        downPart = part(i, downX, downY);
        if (e.isFromSource(InputDevice.SOURCE_MOUSE) && e.getButtonState() != MotionEvent.BUTTON_PRIMARY) {
            state = DEAD;
            if (e.getButtonState() == MotionEvent.BUTTON_SECONDARY && items.get(i).taps) near(down, () -> owner.hold(item(down)));
            if (e.getButtonState() == MotionEvent.BUTTON_TERTIARY && items.get(i).swipes) near(down, () -> owner.swiped(item(down)));
            return;
        }
        postDelayed(press, ViewConfiguration.getTapTimeout());
        if (items.get(i).taps) postDelayed(held, ViewConfiguration.getLongPressTimeout());
    }

    private int part(int i, float x, float y) {
        Row r = shown[i];
        float at = i == band() ? stick(i) : stand[i] - scroll;
        return r == null ? 0 : r.part(x - left, y - at);
    }

    private Item item(long id) {
        int i = lay.index(id);
        return i < 0 ? null : items.get(i);
    }

    private void move(float x, float y) {
        float dx = x - downX, dy = y - downY;
        switch (state) {
            case DOWN: {
                if (Math.abs(dx) <= slop && Math.abs(dy) <= slop) return;
                Item i = item(down);
                quiet();
                boolean side = Math.abs(dx) > 1.2f * Math.abs(dy);
                if (side && i != null && i.swipes && downX > k.dp(32) && downX < getWidth() - k.dp(32)) {
                    state = SWIPE;
                    swept = down;
                    past = false;
                    downX += Math.signum(dx) * slop;
                    move(x, y);
                } else if (!side) {
                    state = SCROLL;
                    lastY = downY + Math.signum(dy) * slop;
                    move(x, y);
                } else {
                    state = DEAD;
                }
                break;
            }
            case SCROLL:
                by(Math.round(lastY - y));
                lastY = y;
                break;
            case SWIPE: {
                sweep = dx;
                boolean now = Math.abs(sweep) > wide * .4f;
                if (now && !past) k.feel(this, Look.LIMIT);
                past = now;
                invalidate();
                place();
                break;
            }
            case HELD: {
                if (Math.hypot(dx, dy) <= slop) return;
                Item i = item(down);
                if (i == null || !i.lifts) return;
                press(-1);
                lift(i, y);
                break;
            }
            case DRAG: carry(y); break;
            default: break;
        }
    }

    private void held() {
        if (state != DOWN) return;
        state = HELD;
        removeCallbacks(press);
        press(downPart = 0);
        k.feel(this, Look.HELD);
    }

    private void up(float x, float y) {
        int i = lay.index(down);
        switch (state) {
            case DOWN:
                if (aside) outside.run();
                removeCallbacks(held);
                removeCallbacks(press);
                if (i >= 0 && (downPart > 0 || items.get(i).taps)) {
                    press(downPart);
                    press(-1);
                    state = NONE;
                    near(down, () -> owner.tap(item(down), downPart));
                }
                break;
            case HELD:
                quiet();
                state = NONE;
                if (i >= 0) near(down, () -> owner.hold(item(down)));
                break;
            case SCROLL: {
                speed.computeCurrentVelocity(1000, fastest);
                int v = -Math.round(speed.getYVelocity(finger));
                if (Math.abs(v) < slowest) break;
                flung = 0;
                fling.fling(0, 0, 0, v, 0, 0, -10_000_000, 10_000_000);
                next();
                break;
            }
            case SWIPE: {
                // Where the finger leaves counts, also when no move has told of it.
                sweep = x - downX;
                speed.computeCurrentVelocity(1000, fastest);
                float v = speed.getXVelocity(finger);
                if (Math.abs(sweep) > wide * .4f && v * sweep >= 0 || Math.abs(v) > k.dp(800) && v * sweep > 0) away();
                else back(v);
                break;
            }
            case DRAG:
                if (y != lastY) carry(y);
                drop(true);
                break;
            default: break;
        }
    }

    /** Asks the owner something about a row, and lets what follows happen around it. */
    void near(long id, Runnable r) {
        long was = near;
        near = id;
        try {
            if (item(id) != null) r.run();
        } finally {
            near = was;
        }
    }

    /** From a key or a screen reader. */
    void act(Row r, int part) {
        near(r.it.id, () -> owner.tap(r.it, part));
    }

    void delete(Row r) {
        near(r.it.id, () -> owner.swiped(r.it));
    }

    // --------------------------------------------------------------- A row pushed aside

    /** All the way out, and then the owner takes it away. */
    private void away() {
        long id = swept;
        float to = Math.signum(sweep) * wide, start = sweep;
        out = () -> {
            gone = id;
            near(id, () -> owner.swiped(item(id)));
            gone = 0;
            // It may be asked about first, or not go at all.
            if (swept == id) back(0);
            invalidate();
        };
        if (k.still()) {
            finish();
            return;
        }
        long began = AnimationUtils.currentAnimationTimeMillis();
        Runnable mine = out;
        postOnAnimation(new Runnable() {
            @Override public void run() {
                if (out != mine) return;
                float t = (AnimationUtils.currentAnimationTimeMillis() - began) / 160f;
                if (t >= 1) {
                    finish();
                    return;
                }
                sweep = start + (to - start) * Look.EASE.getInterpolation(t);
                place();
                invalidate();
                postOnAnimation(this);
            }
        });
    }

    private void finish() {
        Runnable o = out;
        out = null;
        if (o != null) o.run();
    }

    private void back(float v) {
        long id = swept;
        spring = new Spring(sweep, 0, v, .3f, x -> {
            if (swept != id) return;
            sweep = x;
            place();
            invalidate();
        }, () -> {
            spring = null;
            if (swept == id) swept = 0;
            sweep = 0;
            place();
            invalidate();
        });
    }

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

    @Override protected void dispatchDraw(Canvas c) {
        int i = swept == 0 || lay == null ? -1 : lay.index(swept);
        if (i >= 0 && sweep != 0 && shown[i] != null) {
            Row r = shown[i];
            float y = r.getY(), b = y + r.getHeight();
            paint.setColor(k.danger & 0xffffff | 0x1f000000);
            c.drawRect(left, y, left + wide, b, paint);
            float size = k.dp(24), x = sweep > 0 ? left + k.dp(20) : left + wide - k.dp(20) - size;
            k.icon(c, R.drawable.i_close, x, (y + b - size) / 2, size, k.danger);
            paint.setColor(k.page);
            c.drawRect(left + sweep, y, left + wide + sweep, b, paint);
        }
        super.dispatchDraw(c);
    }

    // --------------------------------------------------------------- A row on its way to another place

    private long lifted;
    private Lay.Drag drag;
    private float liftY, grab, lifting;
    private boolean armed;
    private boolean[] fits, takes;
    private int gap, colour;
    private Item pointed;
    private long pulled;
    private final Runnable waited = this::waited;

    private void waited() {
        Item i = item(lifted), onto = pointed;
        if (state == DRAG && i != null && onto != null) near(onto.id, () -> owner.waits(i, onto));
    }

    private void lift(Item i, float y) {
        lifted = i.id;
        lifting = y;
        armed = false;
        grab = downY - (stand[lay.index(lifted)] - scroll);
        if (lay.index(lifted) == band()) grab = downY - stick(band());
        liftY = y - grab;
        state = DRAG;
        drag = new Lay.Drag(lay.index(lifted), i.band == 0);
        near(lifted, () -> owner.lifted(i));
        if (drag == null) return;
        allowed();
        carry(y);
    }

    /** Asks where the lifted row can go. Again when the rows have changed. */
    private void allowed() {
        int n = lay.count();
        Item i = items.get(drag.row);
        fits = new boolean[n];
        takes = new boolean[n];
        for (int g = 0; g < n; g++) fits[g] = owner.fits(i, g < drag.row ? g : g + 1);
        for (int j = 0; j < n; j++) takes[j] = j != drag.row && owner.takes(i, items.get(j));
        pointed = null;
        lay.drag(drag, liftY + scroll, takes);
        gap = Lay.nearest(fits, drag.gap);
        if (gap < 0) gap = drag.row;
        stand = lay.room(drag.row, gap);
        colour();
    }

    private void colour() {
        int at = drag.gap;
        drag.gap = gap;
        colour = owner.into(items.get(drag.row), drag.above(), drag.below(), drag.low);
        drag.gap = at;
    }

    private void carry(float y) {
        lastY = y;
        float high = lay.tall[drag.row];
        liftY = Math.max(-high * .3f, Math.min(getHeight() - high * .7f, y - grab));
        if (Math.abs(y - lifting) > k.dp(24) || y > k.dp(56) && y < getHeight() - k.dp(56)) armed = true;
        aim();
        place();
        next();
    }

    private void aim() {
        int before = colour;
        lay.drag(drag, liftY + scroll, takes);
        Item onto = drag.into < 0 ? null : items.get(drag.into);
        if (onto != pointed) {
            pointed = onto;
            removeCallbacks(waited);
            if (onto != null) {
                k.feel(this, Look.TICK);
                postDelayed(waited, 600);
            }
        }
        int g = Lay.nearest(fits, drag.gap);
        if (g >= 0 && g != gap) {
            float[] was = seen();
            gap = g;
            stand = lay.room(drag.row, gap);
            if (!k.still()) glide(lay, was);
            k.feel(this, Look.TICK);
        }
        colour();
        if (colour != before && g == gap) k.feel(this, Look.TICK);
    }

    /** Scrolls while the row is held at an edge. True as long as it should be asked again. */
    private boolean pull() {
        long now = AnimationUtils.currentAnimationTimeMillis();
        float dt = Math.min(.05f, (now - pulled) / 1000f), dp = k.dp(100) / 100f;
        pulled = now;
        if (!armed) return false;
        float up = Lay.pull(lastY, dp), dn = Lay.pull(getHeight() - lastY, dp);
        if (up == 0 && dn == 0) return false;
        rest += (dn - up) * dt;
        int by = (int) rest;
        rest -= by;
        if (by != 0 && !by(by)) return false;
        if (by != 0) aim();
        return true;
    }

    private float rest;

    private void drop(boolean done) {
        removeCallbacks(waited);
        long id = lifted;
        Item i = item(id), onto = pointed;
        Lay.Drag d = drag;
        if (i == null || d == null) return;
        d.gap = gap;
        int above = d.above(), below = d.below();
        boolean moved = gap != d.row || onto != null || colour != i.rail;
        state = DROP;
        raised = id;
        lifted = 0;
        pointed = null;
        near(id, () -> {
            if (done && moved) owner.dropped(i, above, below, d.low, onto);
            owner.landed(i);
        });
        if (drag != null) {
            float[] was = seen();
            drag = null;
            stand = lay.top;
            if (k.still()) rest();
            else glide(lay, was);
        }
        raised = id;
        state = DEAD;
        if (done && moved) k.feel(this, onto != null || colour != 0 ? Look.FILED : Look.TICK);
        place();
    }

    // --------------------------------------------------------------- Keys and wheels

    private long focus;
    private int focusPart;

    /** Keys come to this list as soon as it is shown, and not to the page under it. */
    void keys() {
        setFocusableInTouchMode(true);
        post(() -> {
            if (m.root.sheet() == null && !m.root.dock.writing()) requestFocus();
        });
    }

    private final ViewTreeObserver.OnTouchModeChangeListener touch = this::touch;

    /** The ring is only there for keys. */
    private void touch(boolean on) {
        if (!on && isFocused()) begin(low ? FOCUS_UP : FOCUS_DOWN);
        place();
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        getViewTreeObserver().addOnTouchModeChangeListener(touch);
    }

    /** The row that the keyboard starts at. */
    void focus(long id) {
        focus = id;
        focusPart = 0;
    }

    @Override protected void onFocusChanged(boolean gain, int direction, Rect from) {
        super.onFocusChanged(gain, direction, from);
        if (gain && !isInTouchMode()) begin(direction);
        place();
    }

    /** At the same row as before, or the nearest to where the keys come from if that one is out of sight. */
    private void begin(int direction) {
        if (lay == null) return;
        int i = lay.index(focus);
        if (i >= 0 && sees(i)) return;
        boolean up = direction == FOCUS_UP || low && direction != FOCUS_DOWN;
        i = lay.at(up ? Math.min(lay.total, scroll + getHeight()) - 1 : Math.max(0, scroll));
        while (i >= 0 && i < lay.count() && !usable(i)) i += up ? -1 : 1;
        if (i >= 0 && i < lay.count()) focus(lay.ids[i]);
    }

    private boolean step(int by) {
        int i = lay.index(focus);
        do i += by; while (i >= 0 && i < lay.count() && !usable(i));
        if (i < 0 || i >= lay.count()) {
            // The title has no button, but may be out of sight above the first row.
            if (by < 0) to(lay.least(getHeight(), low));
            return false;
        }
        focus = lay.ids[i];
        focusPart = items.get(i).taps ? 0 : 1;
        reveal(i);
        place();
        return true;
    }

    private boolean sideways(int by) {
        int i = lay.index(focus);
        if (i < 0) return false;
        int p = focusPart + (k.left ? -by : by);
        if (p < (items.get(i).taps ? 0 : 1) || p > items.get(i).buttons.length) return false;
        focusPart = p;
        place();
        return true;
    }

    @Override public boolean onKeyDown(int key, KeyEvent e) {
        if (lay == null) return false;
        Item i = item(focus);
        switch (key) {
            case KeyEvent.KEYCODE_DPAD_UP: return step(-1) || super.onKeyDown(key, e);
            case KeyEvent.KEYCODE_DPAD_DOWN: return step(1) || super.onKeyDown(key, e);
            case KeyEvent.KEYCODE_DPAD_LEFT: return sideways(-1) || super.onKeyDown(key, e);
            case KeyEvent.KEYCODE_DPAD_RIGHT: return sideways(1) || super.onKeyDown(key, e);
            case KeyEvent.KEYCODE_PAGE_UP: return leap(-1);
            case KeyEvent.KEYCODE_PAGE_DOWN: return leap(1);
            case KeyEvent.KEYCODE_MOVE_HOME: return edge(1, 0);
            case KeyEvent.KEYCODE_MOVE_END: return edge(-1, lay.count() - 1);
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_NUMPAD_ENTER:
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_SPACE:
                if (i != null && e.getRepeatCount() == 0) near(focus, () -> owner.tap(i, focusPart));
                return true;
            case KeyEvent.KEYCODE_DEL:
            case KeyEvent.KEYCODE_FORWARD_DEL:
                if (i != null && i.swipes) near(focus, () -> owner.swiped(i));
                return true;
            case KeyEvent.KEYCODE_F10:
                if (!e.isShiftPressed()) break;
                // Falls through.
            case KeyEvent.KEYCODE_MENU:
                if (i != null && i.taps) near(focus, () -> owner.hold(i));
                return true;
            default: break;
        }
        return super.onKeyDown(key, e);
    }

    private boolean leap(int by) {
        int i = lay.index(focus);
        if (i < 0) return true;
        int y = Math.max(0, Math.min(lay.total - 1, lay.top[i] + by * (getHeight() - k.dp(56))));
        return edge(by, lay.at(y));
    }

    /** From this row in this direction to the first that can be used. */
    private boolean edge(int by, int i) {
        while (i >= 0 && i < lay.count() && !usable(i)) i += by;
        if (i < 0 || i >= lay.count()) return true;
        focus(lay.ids[i]);
        if (by > 0 && i <= 1) to(lay.least(getHeight(), low));
        reveal(i);
        place();
        return true;
    }

    @Override public boolean onGenericMotionEvent(MotionEvent e) {
        if (e.getActionMasked() != MotionEvent.ACTION_SCROLL || lay == null) return super.onGenericMotionEvent(e);
        stop();
        by(-Math.round(e.getAxisValue(MotionEvent.AXIS_VSCROLL) * wheel));
        return true;
    }

    // --------------------------------------------------------------- What Android asks

    @Override protected int computeVerticalScrollRange() {
        return lay == null ? 0 : Math.max(lay.total, getHeight());
    }

    @Override protected int computeVerticalScrollOffset() {
        return Math.max(0, scroll);
    }

    @Override protected int computeVerticalScrollExtent() {
        return getHeight();
    }

    @Override public CharSequence getAccessibilityClassName() {
        return "android.widget.ListView";
    }

    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo n) {
        super.onInitializeAccessibilityNodeInfo(n);
        if (lay == null) return;
        int h = getHeight();
        n.setCollectionInfo(AccessibilityNodeInfo.CollectionInfo.obtain(items.size(), 1, false));
        n.setScrollable(lay.total > h);
        n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_TO_POSITION);
        if (scroll < lay.most(h, low)) n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD);
        if (scroll > lay.least(h, low)) n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD);
    }

    @Override public void onInitializeAccessibilityEvent(AccessibilityEvent e) {
        super.onInitializeAccessibilityEvent(e);
        if (lay == null || e.getEventType() != AccessibilityEvent.TYPE_VIEW_SCROLLED) return;
        int h = getHeight();
        e.setScrollable(lay.total > h);
        e.setItemCount(items.size());
        e.setFromIndex(Math.max(0, lay.at(Math.max(0, scroll))));
        e.setToIndex(Math.max(0, lay.at(Math.max(0, Math.min(lay.total, scroll + h) - 1))));
        e.setScrollY(Math.max(0, scroll));
        e.setMaxScrollY(Math.max(0, lay.most(h, low)));
    }

    @Override public boolean performAccessibilityAction(int action, Bundle more) {
        if (lay != null) {
            int page = getHeight() - k.dp(104);
            if (action == AccessibilityNodeInfo.ACTION_SCROLL_FORWARD) return by(page);
            if (action == AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD) return by(-page);
            if (action == AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_TO_POSITION.getId() && more != null) {
                hold(more.getInt(AccessibilityNodeInfo.ACTION_ARGUMENT_ROW_INT, 0), .5f);
                return true;
            }
        }
        return super.performAccessibilityAction(action, more);
    }

    @Override protected void onDetachedFromWindow() {
        super.onDetachedFromWindow();
        getViewTreeObserver().removeOnTouchModeChangeListener(touch);
        quiet();
        removeCallbacks(waited);
        stop();
        if (spring != null) spring.stop();
        // A row that was swept out is gone also when the screen closes at once.
        finish();
    }
}
