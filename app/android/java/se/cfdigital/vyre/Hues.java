package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;
import android.view.ViewGroup;
import java.util.function.IntConsumer;

/** The eight colours that a folder can have. */
@SuppressLint("ViewConstructor")
final class Hues extends ViewGroup {
    private static final String[] NAMES = {"Blå", "Turkos", "Grön", "Gul", "Röd", "Rosa", "Lila", "Grå"};
    private final Look k;
    private int chosen;

    Hues(Main m, int chosen, IntConsumer act) {
        super(m);
        k = m.look;
        this.chosen = chosen & 7;
        for (int i = 0; i < 8; i++) {
            int n = i;
            View v = new View(m) {
                private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

                @Override protected void onDraw(Canvas c) {
                    float x = getWidth() / 2f, y = getHeight() / 2f, a = k.dp(12);
                    paint.setStyle(Paint.Style.FILL);
                    paint.setColor(k.folder(n, false));
                    c.drawCircle(x, y, k.dp(18), paint);
                    if (n == Hues.this.chosen) k.icon(c, R.drawable.i_check, x - a, y - a, 2 * a, k.dark ? k.page : 0xffffffff);
                    if (!isFocused()) return;
                    paint.setStyle(Paint.Style.STROKE);
                    paint.setStrokeWidth(k.dp(2));
                    paint.setColor(k.text);
                    c.drawCircle(x, y, k.dp(21), paint);
                }
            };
            v.setContentDescription(m.core.say(NAMES[i]));
            v.setFocusable(true);
            v.setDefaultFocusHighlightEnabled(false);
            Spoken.as(v, "android.widget.RadioButton").checked(n == this.chosen);
            v.setOnClickListener(w -> {
                if (n == this.chosen) return;
                int was = this.chosen;
                this.chosen = n;
                for (int j : new int[] {was, n}) {
                    Spoken.as(getChildAt(j), "android.widget.RadioButton").checked(j == n);
                    getChildAt(j).invalidate();
                }
                k.feel(w, Look.TICK);
                act.accept(n);
            });
            addView(v);
        }
    }

    private int columns(int w) {
        return w < 8 * k.dp(48) - k.dp(12) ? 4 : 8;
    }

    @Override protected void onMeasure(int ws, int hs) {
        int w = MeasureSpec.getSize(ws);
        setMeasuredDimension(w, k.dp(48) * (8 / columns(w)));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        // The circles are smaller than what can be touched, so the outer ones reach past the margin to stand in line with the text.
        int n = columns(r - l), over = k.dp(6), wide = (r - l + 2 * over) / n, high = k.dp(48);
        for (int i = 0; i < 8; i++) {
            int x = i % n * wide - over, y = i / n * high;
            getChildAt(i).layout(x, y, x + wide, y + high);
        }
    }
}
