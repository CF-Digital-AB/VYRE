package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.os.Build;
import android.os.Bundle;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextDirectionHeuristics;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewOutlineProvider;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityManager;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityNodeProvider;
import android.view.animation.AnimationUtils;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Draws one row of any kind. Its buttons are places in it and not views, so a list of hundreds makes
 * a dozen of these. Rows gives it fingers and keys, and a screen reader finds the buttons as nodes.
 */
@SuppressLint("ViewConstructor")
final class Row extends View {
    private final Rows rows;
    private final Look k;
    Item it = new Item(Item.TEXT, 0);
    /** -1, or the part that a finger is on or that the keyboard stands at: 0 the row, then the buttons. */
    private int pressed = -1, ring = -1;
    private long let;
    private int faded = -1;
    /** Held at the upper edge while the rows of its folder scroll by. */
    private boolean stuck;
    private boolean lifted, aimed;
    private int into;
    // Worked out when the row is drawn for the first time with new contents or a new width.
    private boolean ready;
    private CharSequence title, second;
    private StaticLayout lines, note;
    private float from, to;

    Row(Rows rows) {
        super(rows.m);
        this.rows = rows;
        k = rows.m.look;
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        setOutlineProvider(new ViewOutlineProvider() {
            @Override public void getOutline(View v, Outline o) {
                if (lifted) o.setRoundRect(k.dp(8), k.dp(2), v.getWidth() - k.dp(8), v.getHeight() - k.dp(2), k.dp(12));
                else o.setEmpty();
            }
        });
    }

    void show(Item i) {
        if (i.id != it.id) {
            pressed = faded = ring = -1;
            aimed = false;
            hear(0);
        }
        it = i;
        ready = false;
        invalidate();
    }

    void press(int part) {
        if (part == pressed) return;
        if (part < 0) {
            faded = pressed;
            let = AnimationUtils.currentAnimationTimeMillis();
        } else {
            faded = -1;
        }
        pressed = part;
        invalidate();
    }

    void ring(int part) {
        if (part == ring) return;
        ring = part;
        invalidate();
    }

    void stuck(boolean on) {
        if (on == stuck) return;
        stuck = on;
        invalidate();
    }

    void aimed(boolean on) {
        if (on == aimed) return;
        aimed = on;
        invalidate();
    }

    /** `into`: the colour of the folder it would come into. */
    void lifted(boolean on, int into) {
        if (on == lifted && into == this.into) return;
        boolean turn = on != lifted;
        lifted = on;
        this.into = into;
        invalidate();
        if (!turn) return;
        invalidateOutline();
        setElevation(on ? k.dp(8) : 0);
        float size = on ? 1.03f : 1;
        if (k.still()) {
            animate().cancel();
            setScaleX(size);
            setScaleY(size);
        } else {
            animate().scaleX(size).scaleY(size).setDuration(120).setInterpolator(Look.EASE);
        }
    }

    // --------------------------------------------------------------- Measures

    /** The height of a row in pixels. Titles may take two lines when Android's text is large. */
    static int tall(Rows r, Item i, int width) {
        Look k = r.m.look;
        float row = r.high(Look.ROW), small = r.high(Look.SMALL);
        switch (i.kind) {
            case Item.TITLE: {
                Places at = r.m.root.at;
                // So far down that the first row is near the thumb.
                int page = at.low ? k.dp(72) : Math.min(k.dp(380), Math.round(at.h * (k.step > 0 ? .25f : .4f)));
                return Math.max(i.tall == Item.PAGE ? page : i.tall, Math.round(r.high(Look.TITLE)) + k.dp(24));
            }
            case Item.HEAD: return Math.max(Math.max(i.tall, k.dp(36)), Math.round(r.high(Look.HEAD)) + k.dp(16));
            case Item.BAND: return Math.max(k.dp(48), Math.round(row) + k.dp(24));
            case Item.MORE: return Math.max(k.dp(66), Math.round(r.high(Look.BUTTON)) + k.dp(44));
            case Item.TEXT: return Math.max(i.tall, block(r, i.title, Look.ROW, width - k.dp(40), Layout.Alignment.ALIGN_NORMAL).getHeight() + k.dp(16));
            case Item.EMPTY: return Math.max(i.tall, k.dp(48 + 16 + 12 + 32) + Math.round(r.high(Look.SHEET))
                    + block(r, i.second, Look.ROW, Math.min(width - k.dp(40), k.dp(320)), Layout.Alignment.ALIGN_CENTER).getHeight() + (i.buttons.length > 0 ? k.dp(74) : 0));
            default:
                float titles = !twice(r, i, width) ? row : slender(i.title) ? 2 * row : two(r, i, room(k, i, width)).getHeight();
                StaticLayout note = note(r, i, width);
                float under = note != null ? note.getHeight() : small;
                float text = titles + (i.second.isEmpty() && i.word.isEmpty() ? 0 : under + k.dp(2)) + (i.part >= 0 ? k.dp(8) : 0);
                int least = i.kind == Item.CARD ? i.second.isEmpty() ? 56 : 64 : i.file ? 64 : 56;
                return Math.max(k.dp(least), Math.round(text) + k.dp(16));
        }
    }

    private static boolean twice(Rows r, Item i, int width) {
        if (r.m.look.step == 0 && !i.file && i.kind != Item.CARD) return false;
        return r.pen(i.strong ? Look.ROW_STRONG : Look.ROW).measureText(brief(i.title)) > room(r.m.look, i, width);
    }

    /** Two lines of it are twice as high as one. Arabic, Hebrew, Thai and others stand higher, and have to be laid out to know. */
    private static boolean slender(String s) {
        for (int i = 0; i < s.length(); i++) if (s.charAt(i) >= 0x590) return false;
        return true;
    }

    /** The title in two lines, the last one cut if it is longer. */
    private static StaticLayout two(Rows r, Item i, float room) {
        TextPaint p = r.pen(i.strong ? Look.ROW_STRONG : Look.ROW);
        String all = brief(i.title);
        CharSequence cut = i.file ? TextUtils.ellipsize(all, p, room * 1.8f, TextUtils.TruncateAt.MIDDLE) : all;
        boolean back = TextDirectionHeuristics.FIRSTSTRONG_LTR.isRtl(cut, 0, cut.length());
        return StaticLayout.Builder.obtain(cut, 0, cut.length(), new TextPaint(p), Math.max(1, (int) room)).setMaxLines(2).setEllipsize(TextUtils.TruncateAt.END)
                .setAlignment(back ? Layout.Alignment.ALIGN_OPPOSITE : Layout.Alignment.ALIGN_NORMAL).setUseLineSpacingFromFallbacks(true).build();
    }

    /** What a setting says about itself is never cut. Null when one line is enough. */
    private static StaticLayout note(Rows r, Item i, int width) {
        float room = room(r.m.look, i, width);
        if (i.kind != Item.CARD || r.pen(Look.SMALL).measureText(i.second) <= room) return null;
        return block(r, i.second, Look.SMALL, room, Layout.Alignment.ALIGN_NORMAL);
    }

    /** The width that the title of a tab or a setting has. */
    private static float room(Look k, Item i, int width) {
        float ends = i.kind == Item.CARD ? k.dp(56) + (i.toggle > 0 ? k.dp(60) : 0) : k.dp(20) + (i.rail != 0 ? k.dp(10) : 0) + near(k, i);
        for (Item.Button b : i.buttons) if (b.text != null) ends += k.dp(24);
        return width - ends - (i.kind == Item.LINE && (i.host != null || i.icon != 0 || i.choosing) ? k.dp(tile(k) + 14) : 0);
    }

    /** What the buttons take from the edge that the thumb is at. */
    private static float near(Look k, Item i) {
        return i.buttons.length == 0 ? k.dp(20) : k.dp(8 + 48 * i.buttons.length + 4);
    }

    private static int tile(Look k) {
        return k.step == 0 ? 28 : 32;
    }

    /** No row has room for more, and a page can call itself anything. */
    private static String brief(String s) {
        return s.length() <= 300 ? s : s.substring(0, s.offsetByCodePoints(0, s.codePointCount(0, 300)));
    }

    private static StaticLayout block(Rows r, String s, int style, float width, Layout.Alignment how) {
        return StaticLayout.Builder.obtain(s, 0, s.length(), new TextPaint(r.pen(style)), Math.max(1, (int) width)).setAlignment(how).setUseLineSpacingFromFallbacks(true).build();
    }

    private void work() {
        ready = true;
        lines = null;
        note = null;
        second = "";
        int w = getWidth();
        boolean left = k.left;
        float in = it.rail != 0 ? k.dp(10) : 0;
        from = left ? near(k, it) : k.dp(20) + in;
        to = left ? w - k.dp(20) - in : w - near(k, it);
        if (it.kind == Item.CARD) {
            from = k.dp(28);
            to = w - k.dp(28);
        }
        if (it.kind == Item.TEXT) lines = block(rows, it.title, Look.ROW, w - k.dp(40), Layout.Alignment.ALIGN_NORMAL);
        if (it.kind == Item.EMPTY) lines = block(rows, it.second, Look.ROW, Math.min(w - k.dp(40), k.dp(320)), Layout.Alignment.ALIGN_CENTER);
        if (it.kind != Item.LINE && it.kind != Item.CARD) return;
        TextPaint p = rows.pen(it.strong ? Look.ROW_STRONG : Look.ROW), q = rows.pen(Look.SMALL);
        float room = Math.max(0, room(k, it, w));
        if (twice(rows, it, w)) lines = two(rows, it, room);
        else title = TextUtils.ellipsize(brief(it.title), p, room, it.file ? TextUtils.TruncateAt.MIDDLE : TextUtils.TruncateAt.END);
        note = note(rows, it, w);
        // An address is cut at its start: the end of it says whose it is.
        float rest = room - q.measureText(it.word) - (it.mark != 0 ? k.dp(18) : it.loaded ? k.dp(11) : 0);
        second = TextUtils.ellipsize(brief(it.second), q, Math.max(0, rest), it.kind == Item.LINE && it.host != null ? TextUtils.TruncateAt.START : TextUtils.TruncateAt.END);
    }

    /** The place of a part: 0 the row, then its buttons. */
    RectF box(int part) {
        float w = getWidth(), h = getHeight();
        if (part == 0) return new RectF(0, 0, w, h);
        int j = part - 1, n = it.buttons.length;
        Item.Button b = it.buttons[j];
        if (b.text != null) {
            float wide = Math.max(k.dp(64), rows.pen(Look.BUTTON).measureText(b.text) + k.dp(32)), high = Math.max(k.dp(48), rows.high(Look.BUTTON) + k.dp(24));
            if (it.kind == Item.EMPTY) {
                float x = (w - wide) / 2, y = blank() + k.dp(48 + 16 + 12 + 24) + rows.high(Look.SHEET) + lines().getHeight();
                return new RectF(x, y, x + wide, y + high);
            }
            float x = k.left ? k.dp(12) : w - k.dp(12) - wide, y = it.kind == Item.TITLE ? h - k.dp(12) - high : (h - high) / 2;
            return new RectF(x, y, x + wide, y + high);
        }
        float at = k.dp(32 + 48 * (n - 1 - j)), x = k.left ? at : w - at, half = k.dp(24);
        // The outermost reaches all the way to the edge.
        return new RectF(k.left && j == n - 1 ? 0 : x - half, 0, !k.left && j == n - 1 ? w : x + half, h);
    }

    private StaticLayout lines() {
        if (!ready) work();
        return lines;
    }

    /** Where the picture of an empty list begins. */
    private float blank() {
        float high = k.dp(48 + 16 + 12) + rows.high(Look.SHEET) + lines().getHeight() + (it.buttons.length > 0 ? k.dp(74) : 0);
        return Math.max(k.dp(16), (getHeight() - high) / 2);
    }

    int part(float x, float y) {
        for (int p = 1; p <= it.buttons.length; p++) if (box(p).contains(x, y)) return p;
        return 0;
    }

    /** A new width or height. */
    @Override protected void onSizeChanged(int w, int h, int was, int high) {
        ready = false;
        invalidateOutline();
    }

    // --------------------------------------------------------------- Drawing

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

    private void fill(Canvas c, float l, float t, float r, float b, float round, int color) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(color);
        c.drawRoundRect(l, t, r, b, k.dp(round), k.dp(round), paint);
    }

    private void edge(Canvas c, float l, float t, float r, float b, float round, float width, int color) {
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(width);
        paint.setColor(color);
        c.drawRoundRect(l + width / 2, t + width / 2, r - width / 2, b - width / 2, k.dp(round), k.dp(round), paint);
    }

    /** One line, with the middle of its letters' height at `y`. */
    private void text(Canvas c, CharSequence s, int style, int color, float x, float y) {
        TextPaint p = rows.pen(style);
        p.setColor(color);
        c.drawText(s, 0, s.length(), x, y - (p.ascent() + p.descent()) / 2, p);
    }

    private int faint(int color, float part) {
        return color & 0xffffff | Math.round((color >>> 24) * part) << 24;
    }

    /** The colour of a press on this part, or 0. It is there at once and fades when the finger has gone. */
    private int glow(int part) {
        if (pressed == part) return k.press;
        if (faded != part || k.still()) return 0;
        float t = (AnimationUtils.currentAnimationTimeMillis() - let) / 120f;
        if (t >= 1) {
            faded = -1;
            return 0;
        }
        postInvalidateOnAnimation();
        return faint(k.press, 1 - t);
    }

    @Override protected void onDraw(Canvas c) {
        if (!ready) work();
        float w = getWidth(), h = getHeight();
        switch (it.kind) {
            case Item.TITLE: {
                TextPaint p = rows.pen(Look.TITLE);
                p.setColor(k.text);
                float room = w - k.dp(40) - (it.buttons.length > 0 ? box(1).width() : 0), y = h - k.dp(16) - p.descent();
                CharSequence s = TextUtils.ellipsize(it.title, p, room, TextUtils.TruncateAt.END);
                c.drawText(s, 0, s.length(), k.left && it.buttons.length > 0 ? box(1).right + k.dp(12) : k.dp(20), y, p);
                break;
            }
            case Item.HEAD: {
                TextPaint p = rows.pen(Look.HEAD);
                p.setColor(k.accent);
                CharSequence s = TextUtils.ellipsize(it.title, p, w - k.dp(40), TextUtils.TruncateAt.END);
                c.drawText(s, 0, s.length(), k.dp(20), h - k.dp(8) - p.descent(), p);
                break;
            }
            case Item.TEXT: lines(c, k.dp(20), k.dp(8), k.muted); break;
            case Item.EMPTY: empty(c); break;
            case Item.MORE: {
                float l = k.dp(20), t = k.dp(8);
                fill(c, l, t, w - l, h - t, 14, k.field);
                if (glow(0) != 0) fill(c, l, t, w - l, h - t, 14, glow(0));
                TextPaint p = rows.pen(Look.BUTTON);
                text(c, it.title, Look.BUTTON, k.text, (w - p.measureText(it.title)) / 2, h / 2);
                if (ring == 0) edge(c, l - k.dp(4), t - k.dp(4), w - l + k.dp(4), h - t + k.dp(4), 18, k.dp(2), k.text);
                break;
            }
            case Item.BAND: band(c); break;
            case Item.CARD: card(c); break;
            default: line(c); break;
        }
        for (int j = 0; j < it.buttons.length; j++) button(c, j);
    }

    private void lines(Canvas c, float x, float y, int color) {
        lines.getPaint().setColor(color);
        c.save();
        c.translate(x, y);
        lines.draw(c);
        c.restore();
    }

    private void button(Canvas c, int j) {
        Item.Button b = it.buttons[j];
        RectF r = box(j + 1);
        int press = glow(j + 1);
        if (b.text != null) {
            float y = k.dp(4);
            fill(c, r.left, r.top + y, r.right, r.bottom - y, 14, it.kind == Item.EMPTY ? k.accent : k.field);
            if (press != 0) fill(c, r.left, r.top + y, r.right, r.bottom - y, 14, it.kind == Item.EMPTY ? faint(k.text, .2f) : press);
            text(c, b.text, Look.BUTTON, it.kind == Item.EMPTY ? k.onAccent : b.color, r.centerX() - rows.pen(Look.BUTTON).measureText(b.text) / 2, r.centerY());
            if (ring == j + 1) edge(c, r.left - k.dp(4), r.top, r.right + k.dp(4), r.bottom, 18, k.dp(2), k.text);
            return;
        }
        float x = k.dp(32 + 48 * (it.buttons.length - 1 - j)), y = getHeight() / 2f, round = k.dp(20), half = k.dp(12);
        if (!k.left) x = getWidth() - x;
        if (press != 0) {
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(press);
            c.drawCircle(x, y, round, paint);
        }
        k.icon(c, b.icon, x - half, y - half, 2 * half, b.color);
        if (ring == j + 1) edge(c, x - round, y - round, x + round, y + round, 20, k.dp(2), k.text);
    }

    private void line(Canvas c) {
        float w = getWidth(), h = getHeight(), in = it.rail != 0 ? k.dp(10) : 0, edge = k.dp(8), gap = k.dp(2);
        float l = k.left ? edge : edge + in, r = k.left ? w - edge - in : w - edge;
        if (it.rail != 0 && !lifted) {
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(it.rail);
            c.drawRect(k.left ? w - k.dp(17) : k.dp(14), 0, k.left ? w - k.dp(14) : k.dp(17), h, paint);
        }
        if (lifted) {
            fill(c, edge, gap, w - edge, h - gap, 12, k.panel);
            if (into != 0) fill(c, k.left ? w - k.dp(17) : k.dp(14), k.dp(8), k.left ? w - k.dp(14) : k.dp(17), h - k.dp(8), 1.5f, into);
        } else if (it.picked || it.best) {
            fill(c, l, gap, r, h - gap, 12, k.soft);
        } else if (it.current) {
            fill(c, l, gap, r, h - gap, 12, k.panel);
        }
        if (glow(0) != 0) fill(c, l, gap, r, h - gap, 12, glow(0));
        if (it.current && !it.choosing && !lifted) edge(c, l, gap, r, h - gap, 12, Math.max(1, k.dp(1.5f)), k.accent);
        if (ring == 0) edge(c, l, 0, r, h, 14, k.dp(2), k.text);
        if (it.parted && !lifted) {
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(k.line);
            c.drawRect(k.dp(20), 0, w - k.dp(20), Math.max(1, k.dp(1)), paint);
        }
        float x = from, size = k.dp(tile(k)), middle = h / 2;
        if (it.choosing) {
            float cx = x + size / 2, big = k.dp(12);
            if (it.picked) {
                paint.setStyle(Paint.Style.FILL);
                paint.setColor(k.accent);
                c.drawCircle(cx, middle, big, paint);
                float tick = k.dp(18);
                k.icon(c, R.drawable.i_check, cx - tick / 2, middle - tick / 2, tick, k.onAccent);
            } else {
                paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(k.dp(2));
                paint.setColor(k.outline);
                c.drawCircle(cx, middle, big - k.dp(1), paint);
            }
        } else if (it.host != null) {
            k.tile(c, it.host, x, middle - size / 2, size);
        } else if (it.icon != 0) {
            float a = k.dp(24);
            k.icon(c, it.icon, x + (size - a) / 2, middle - a / 2, a, it.iconColor);
        }
        texts(c, it.choosing || it.host != null || it.icon != 0 ? x + size + k.dp(14) : x, k.text);
    }

    /** The title and what stands under it. */
    private void texts(Canvas c, float x, int color) {
        float row = rows.high(Look.ROW), small = rows.high(Look.SMALL), gap = k.dp(2);
        boolean under = second.length() > 0 || !it.word.isEmpty();
        if (note != null) small = note.getHeight();
        float high = (lines != null ? lines.getHeight() : row) + (under ? small + gap : 0) + (it.part >= 0 ? k.dp(8) : 0);
        float y = (getHeight() - high) / 2;
        if (lines != null) {
            lines(c, x, y, color);
            y += lines.getHeight();
        } else {
            text(c, title, it.strong ? Look.ROW_STRONG : Look.ROW, color, x, y + row / 2);
            y += row;
        }
        if (under) {
            y += gap + small / 2;
            float at = x;
            if (it.mark != 0) {
                k.icon(c, it.mark, at - k.dp(1), y - k.dp(8), k.dp(16), it.markColor);
                at += k.dp(18);
            } else if (it.loaded) {
                paint.setStyle(Paint.Style.FILL);
                paint.setColor(k.accent);
                c.drawCircle(at + k.dp(3), y, k.dp(3), paint);
                at += k.dp(11);
            }
            int ink = it.accent ? k.accent : k.muted;
            if (note != null) {
                note.getPaint().setColor(ink);
                c.save();
                c.translate(at, y - small / 2);
                note.draw(c);
                c.restore();
            } else {
                text(c, second, Look.SMALL, ink, at, y);
            }
            if (!it.word.isEmpty()) text(c, it.word, Look.SMALL, ink, at + rows.pen(Look.SMALL).measureText(second, 0, second.length()), y);
            y += small / 2;
        }
        if (it.part >= 0) {
            y += k.dp(4);
            fill(c, x, y, to, y + k.dp(4), 2, k.press);
            fill(c, x, y, x + (to - x) * Math.min(1, it.part), y + k.dp(4), 2, k.accent);
        }
    }

    private void band(Canvas c) {
        float w = getWidth(), h = getHeight(), edge = k.dp(8), gap = k.dp(4), y = h / 2;
        if (stuck) c.drawColor(k.page);
        fill(c, edge, gap, w - edge, h - gap, 12, lifted ? k.panel : it.tint);
        if (lifted || aimed) edge(c, edge, gap, w - edge, h - gap, 12, k.dp(aimed ? 2 : 1), it.solid);
        if (glow(0) != 0) fill(c, edge, gap, w - edge, h - gap, 12, glow(0));
        if (ring == 0) edge(c, edge, gap, w - edge, h - gap, 12, k.dp(2), k.text);
        float x = from, a = k.dp(12), name = x + k.dp(36), end = to - (k.left ? 0 : k.dp(2));
        k.icon(c, R.drawable.i_folder, x, y - a, 2 * a, it.solid);
        TextPaint p = rows.pen(Look.ROW_STRONG);
        String n = String.valueOf(it.number);
        end -= rows.pen(Look.SMALL).measureText(n);
        text(c, n, Look.SMALL, k.muted, end, y);
        end -= k.dp(12);
        // The pictures go before the name has to be cut.
        float five = k.dp(20) * it.hosts.length;
        if (five > 0 && end - five - k.dp(8) - name >= Math.min(p.measureText(brief(it.title)), k.dp(96))) {
            for (int i = 0; i < it.hosts.length; i++) k.tile(c, it.hosts[i], end - five + k.dp(20) * i + k.dp(4), y - k.dp(8), k.dp(16));
            end -= five + k.dp(8);
        }
        CharSequence s = TextUtils.ellipsize(brief(it.title), p, Math.max(0, end - name), TextUtils.TruncateAt.END);
        text(c, s, Look.ROW_STRONG, k.text, name, y);
    }

    /** A setting is a piece of the card that all the settings under one heading share. */
    private void card(Canvas c) {
        float w = getWidth(), h = getHeight(), edge = k.dp(12), round = k.dp(16), thin = Math.max(1, k.dp(1)), over = 2 * round;
        c.save();
        c.clipRect(0, 0, w, h);
        float t = it.first ? 0 : -over, b = it.last ? h : h + over;
        fill(c, edge, t, w - edge, b, 16, k.panel);
        if (glow(0) != 0) fill(c, edge, t, w - edge, b, 16, glow(0));
        edge(c, edge, t, w - edge, b, 16, thin, k.line);
        if (!it.first) {
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(k.line);
            c.drawRect(k.dp(28), 0, w - k.dp(28), thin, paint);
        }
        c.restore();
        if (ring == 0) edge(c, edge + k.dp(2), k.dp(2), w - edge - k.dp(2), h - k.dp(2), 14, k.dp(2), k.text);
        texts(c, k.left && it.toggle > 0 ? from + k.dp(60) : from, k.text);
        if (it.toggle > 0) toggle(c, k.left ? from : to - k.dp(48), (h - k.dp(28)) / 2, it.toggle == 2);
    }

    private void toggle(Canvas c, float x, float y, boolean on) {
        float w = k.dp(48), h = k.dp(28);
        if (on) fill(c, x, y, x + w, y + h, 14, k.accent);
        else edge(c, x, y, x + w, y + h, 13, k.dp(2), k.outline);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(on ? k.onAccent : k.outline);
        c.drawCircle(on ? x + w - h / 2 : x + h / 2, y + h / 2, k.dp(on ? 10 : 7), paint);
    }

    private void empty(Canvas c) {
        float x = getWidth() / 2f, y = blank(), a = k.dp(48);
        k.icon(c, it.icon, x - a / 2, y, a, k.muted);
        y += a + k.dp(16) + rows.high(Look.SHEET) / 2;
        CharSequence s = TextUtils.ellipsize(it.title, rows.pen(Look.SHEET), getWidth() - k.dp(40), TextUtils.TruncateAt.END);
        text(c, s, Look.SHEET, k.text, x - rows.pen(Look.SHEET).measureText(s, 0, s.length()) / 2, y);
        lines(c, x - lines.getWidth() / 2f, y + rows.high(Look.SHEET) / 2 + k.dp(12), k.muted);
    }

    // --------------------------------------------------------------- For a screen reader

    // Numbers for actions of one's own have to look like resources of the app.
    private static final int EXTRA = 0x7f7e0000;
    /** The button that the screen reader stands at, 0 for none. The row itself is known by Android. */
    private int heard, over;

    /** Also what a test finds the row by. */
    @Override public CharSequence getContentDescription() {
        String name = rows.owner.name(it), state = Build.VERSION.SDK_INT < 30 ? rows.owner.state(it) : null;
        return state == null ? name : name + ", " + state;
    }

    boolean isHeard() {
        return heard > 0 || isAccessibilityFocused();
    }

    int heard() {
        return heard;
    }

    /** Moves the screen reader here. */
    void listen(int part) {
        if (part > 0 && part <= it.buttons.length) nodes.performAction(part, AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null);
        else performAccessibilityAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null);
    }

    private void hear(int part) {
        if (part == heard) return;
        int was = heard;
        heard = part;
        if (was > 0) send(was, AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUS_CLEARED);
        if (part > 0) send(part, AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUSED);
        invalidate();
    }

    private void send(int part, int what) {
        if (!getContext().getSystemService(AccessibilityManager.class).isEnabled() || getParent() == null) return;
        AccessibilityEvent e = AccessibilityEvent.obtain(what);
        e.setPackageName(getContext().getPackageName());
        e.setClassName("android.widget.Button");
        e.setSource(this, part);
        if (part <= it.buttons.length) e.getText().add(it.buttons[part - 1].name);
        getParent().requestSendAccessibilityEvent(this, e);
    }

    @Override public boolean dispatchHoverEvent(MotionEvent e) {
        AccessibilityManager a = getContext().getSystemService(AccessibilityManager.class);
        if (!a.isTouchExplorationEnabled()) return super.dispatchHoverEvent(e);
        int part = e.getAction() == MotionEvent.ACTION_HOVER_EXIT ? 0 : part(e.getX(), e.getY());
        if (part != over) {
            int was = over;
            over = part;
            if (part > 0) send(part, AccessibilityEvent.TYPE_VIEW_HOVER_ENTER);
            if (was > 0) send(was, AccessibilityEvent.TYPE_VIEW_HOVER_EXIT);
        }
        return part > 0 || super.dispatchHoverEvent(e);
    }

    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo n) {
        super.onInitializeAccessibilityNodeInfo(n);
        int i = rows.index(this);
        boolean head = it.kind == Item.TITLE || it.kind == Item.HEAD || it.kind == Item.BAND;
        n.setClassName(it.toggle > 0 ? "android.widget.Switch" : it.choosing ? "android.widget.CheckBox" : it.taps ? "android.widget.Button" : "android.widget.TextView");
        if (it.toggle > 0 || it.choosing) {
            n.setCheckable(true);
            n.setChecked(it.toggle == 2 || it.picked);
        }
        n.setHeading(head);
        n.setSelected(it.current);
        if (Build.VERSION.SDK_INT >= 30) n.setStateDescription(rows.owner.state(it));
        n.setCollectionItemInfo(AccessibilityNodeInfo.CollectionItemInfo.obtain(Math.max(0, i), 1, 0, 1, head, it.picked));
        n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SHOW_ON_SCREEN);
        if (!it.taps) return;
        n.setClickable(true);
        n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_CLICK);
        int at = EXTRA;
        for (String s : rows.owner.extras(it).keySet()) n.addAction(new AccessibilityNodeInfo.AccessibilityAction(at++, s));
        if (it.swipes) {
            n.setDismissable(true);
            n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_DISMISS);
        }
    }

    @Override public boolean performAccessibilityAction(int action, Bundle more) {
        if (super.performAccessibilityAction(action, more)) return true;
        if (action == AccessibilityNodeInfo.AccessibilityAction.ACTION_SHOW_ON_SCREEN.getId()) {
            rows.reveal(rows.index(this));
            return true;
        }
        if (!it.taps) return false;
        if (action == AccessibilityNodeInfo.ACTION_CLICK) {
            rows.act(this, 0);
            return true;
        }
        if (action == AccessibilityNodeInfo.ACTION_DISMISS && it.swipes) {
            rows.delete(this);
            return true;
        }
        if (action < EXTRA) return false;
        List<Map.Entry<String, Runnable>> all = new ArrayList<>(rows.owner.extras(it).entrySet());
        if (action - EXTRA >= all.size()) return false;
        rows.near(it.id, all.get(action - EXTRA).getValue());
        return true;
    }

    @Override public AccessibilityNodeProvider getAccessibilityNodeProvider() {
        return nodes;
    }

    private final AccessibilityNodeProvider nodes = new AccessibilityNodeProvider() {
        @Override public AccessibilityNodeInfo createAccessibilityNodeInfo(int id) {
            if (id == HOST_VIEW_ID) {
                AccessibilityNodeInfo n = AccessibilityNodeInfo.obtain(Row.this);
                Row.this.onInitializeAccessibilityNodeInfo(n);
                for (int p = 1; p <= it.buttons.length; p++) n.addChild(Row.this, p);
                return n;
            }
            if (id < 1 || id > it.buttons.length) return null;
            AccessibilityNodeInfo n = AccessibilityNodeInfo.obtain(Row.this, id);
            n.setParent(Row.this);
            n.setPackageName(getContext().getPackageName());
            n.setClassName("android.widget.Button");
            n.setContentDescription(it.buttons[id - 1].name);
            n.setEnabled(true);
            n.setClickable(true);
            n.setFocusable(true);
            n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_CLICK);
            n.setAccessibilityFocused(heard == id);
            n.addAction(heard == id ? AccessibilityNodeInfo.AccessibilityAction.ACTION_CLEAR_ACCESSIBILITY_FOCUS : AccessibilityNodeInfo.AccessibilityAction.ACTION_ACCESSIBILITY_FOCUS);
            Rect r = new Rect(), seen = new Rect();
            box(id).roundOut(r);
            n.setBoundsInParent(r);
            n.setVisibleToUser(getWindowVisibility() == VISIBLE && isShown() && getLocalVisibleRect(seen) && Rect.intersects(seen, r));
            int[] at = new int[2];
            getLocationOnScreen(at);
            r.offset(at[0], at[1]);
            n.setBoundsInScreen(r);
            return n;
        }

        @Override public boolean performAction(int id, int action, Bundle more) {
            if (id == HOST_VIEW_ID) return performAccessibilityAction(action, more);
            if (id < 1 || id > it.buttons.length) return false;
            switch (action) {
                case AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS:
                    if (heard == id) return false;
                    hear(id);
                    return true;
                case AccessibilityNodeInfo.ACTION_CLEAR_ACCESSIBILITY_FOCUS:
                    if (heard != id) return false;
                    hear(0);
                    return true;
                case AccessibilityNodeInfo.ACTION_CLICK:
                    send(id, AccessibilityEvent.TYPE_VIEW_CLICKED);
                    rows.act(Row.this, id);
                    return true;
                default: return false;
            }
        }
    };
}
