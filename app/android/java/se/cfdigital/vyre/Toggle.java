package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** A switch to look at. The row it stands in is what is touched and what is read aloud. */
@SuppressLint("ViewConstructor")
final class Toggle extends View {
    private final Main m;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private boolean on;

    Toggle(Main m, boolean on) {
        super(m);
        this.m = m;
        this.on = on;
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }

    boolean on() {
        return on;
    }

    void set(boolean on) {
        this.on = on;
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float w = m.look.dp(48), h = m.look.dp(28), x = (getWidth() - w) / 2, y = (getHeight() - h) / 2;
        paint.setStyle(on ? Paint.Style.FILL : Paint.Style.STROKE);
        paint.setStrokeWidth(m.look.dp(2));
        paint.setColor(on ? m.look.accent : m.look.outline);
        c.drawRoundRect(x + 2, y + 2, x + w - 2, y + h - 2, h / 2, h / 2, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(on ? m.look.onAccent : m.look.outline);
        c.drawCircle(on ? x + w - h / 2 : x + h / 2, y + h / 2, m.look.dp(on ? 10 : 7), paint);
    }
}
