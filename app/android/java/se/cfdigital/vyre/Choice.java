package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

/** One of several in a question, where nothing happens before the question is answered. */
@SuppressLint("ViewConstructor")
final class Choice extends LinearLayout {
    private final Look k;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private boolean on;

    Choice(Main m, String text, Runnable act) {
        super(m);
        k = m.look;
        setWillNotDraw(false);
        setGravity(Gravity.CENTER_VERTICAL);
        setMinimumHeight(k.dp(48));
        setPadding(k.dp(60), k.dp(8), k.dp(20), k.dp(8));
        TextView v = k.label(Look.ROW, k.text, text);
        addView(v);
        setContentDescription(text);
        setBackground(k.touch(0, 12, 8, 1));
        setDefaultFocusHighlightEnabled(false);
        setOnClickListener(w -> act.run());
    }

    void set(boolean on) {
        this.on = on;
        Spoken.as(this, "android.widget.RadioButton").checked(on);
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float x = k.dp(32), y = getHeight() / 2f;
        paint.setColor(on ? k.accent : k.outline);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(k.dp(2));
        c.drawCircle(x, y, k.dp(10), paint);
        paint.setStyle(Paint.Style.FILL);
        if (on) c.drawCircle(x, y, k.dp(5), paint);
    }
}
