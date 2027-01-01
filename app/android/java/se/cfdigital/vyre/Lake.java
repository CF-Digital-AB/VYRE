package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.View;

/** The landscape of the start page. Android keeps what has been drawn, so this only runs when something has changed. */
@SuppressLint("ViewConstructor")
final class Lake extends View {
    private static final float[] FAR = {0, 1, .111f, .72f, .167f, .79f, .333f, .53f, .42f, .63f, .55f, .41f, .71f, .64f, .76f, .58f, .92f, .87f, 1, .78f, 1, .3f, 0, .3f};
    private static final float[] NEAR = {0, .70f, .077f, .76f, .167f, .59f, .2f, .60f, .33f, .43f, .57f, .26f, .71f, .35f, .79f, .53f, .82f, .51f, 1, .89f, 1, .2f, 0, .2f};
    private static final float[] LEFT = {0, .63f, .111f, .44f, .2f, .36f, .23f, .37f, .42f, .20f, 0, .20f};
    private static final float[] RIGHT = {1, .53f, .93f, .43f, .84f, .34f, .77f, .30f, .63f, .28f, 1, .28f};
    private static final float[] GROUND = {0, .39f, .1f, .15f, .2f, .09f, .333f, 0, 0, 0};
    private static final float[] BANK = {1, .35f, .89f, .13f, .78f, 0, 1, 0};
    private static final float[] HEAD = {1, .02f, .78f, 0, .86f, -.05f, 1, -.10f};

    private final Main m;
    private final boolean sun;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private Shore s = new Shore();

    /** `sun`: also the sun, or the moon at night. */
    Lake(Main m, boolean sun) {
        super(m);
        this.m = m;
        this.sun = sun;
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }

    void set(Shore s) {
        this.s = s;
        invalidate();
    }

    private int ink(int rgb) {
        if (!m.look.dark) return 0xff000000 | rgb;
        return 0xff000000 | (rgb >> 16 & 255) * 34 / 100 << 16 | (rgb >> 8 & 255) * 36 / 100 << 8 | (rgb & 255) * 38 / 100;
    }

    private void shape(Canvas c, float[] points, int rgb) {
        path.rewind();
        for (int i = 0; i < points.length; i += 2) {
            float x = points[i] * s.wide + s.aside, y = s.base - points[i + 1] * s.high;
            if (i == 0) path.moveTo(x, y);
            else path.lineTo(x, y);
        }
        path.close();
        paint.setColor(ink(rgb));
        c.drawPath(path, paint);
    }

    @Override protected void onDraw(Canvas c) {
        float d = s.high, w = s.wide, x = s.aside, h = s.base;
        // On a narrow window only slivers of the left side would be seen.
        boolean whole = s.aside == 0;
        float light = w * .77f + x;
        if (sun) {
            paint.setColor(m.look.dark ? 0xffd8d3bf : 0xfff6b78a);
            c.drawCircle(light, h - d * .77f, d / 5, paint);
        }
        shape(c, FAR, 0xd0ded7);
        shape(c, NEAR, 0x8db6b0);
        paint.setColor(ink(0xa9cdc3));
        c.drawRect(0, h - d * .32f, getWidth(), getHeight(), paint);
        if (sun) {
            paint.setColor(m.look.dark ? 0xff8f9384 : 0xfff7ddaf);
            for (int n = 0; n < 10; n++) {
                float from = light - d / 7 + (n * 31 % 49) * d / 300, y = h - d * .31f + n * d / 31;
                c.drawRect(from, y, from + d / 10 + n * d / 90, y + Math.max(m.look.dp(1), d / 150), paint);
            }
        }
        if (whole) shape(c, LEFT, 0x427b79);
        shape(c, RIGHT, 0x336663);
        paint.setColor(ink(0x1f4949));
        path.rewind();
        for (int n = 0; n < 48; n++) {
            boolean left = n % 2 == 0;
            if (left && !whole) continue;
            float a = (left ? n * w / 175 : w - n * w / 270) + x, b = left ? h - d * .22f + n * d / 225 : h - d * .19f + n * d / 270;
            float t = (95 - n) * (9 + n * 41 % 29) * (d / 8) / 738;
            path.moveTo(a - t / 5, b);
            path.lineTo(a, b - t);
            path.lineTo(a + t / 5, b);
            path.close();
        }
        c.drawPath(path, paint);
        if (whole) shape(c, GROUND, 0x1f4949);
        shape(c, BANK, 0x1f4949);
        shape(c, HEAD, 0x1f4949);
    }
}
