package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.view.View;

/** A button with one icon, at least 48 x 48. */
@SuppressLint("ViewConstructor")
class Key extends View {
    final Main m;
    int icon, color;

    Key(Main m, int icon, Runnable act) {
        super(m);
        this.m = m;
        this.icon = icon;
        color = m.look.text;
        setOnClickListener(v -> act.run());
        setDefaultFocusHighlightEnabled(false);
    }

    Key named(String name) {
        setContentDescription(name);
        setTooltipText(null);
        return this;
    }

    void set(int icon, int color) {
        this.icon = icon;
        this.color = color;
        invalidate();
    }

    @Override protected void drawableStateChanged() {
        super.drawableStateChanged();
        invalidate();
    }

    @Override public CharSequence getAccessibilityClassName() {
        return "android.widget.Button";
    }

    @Override protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight(), size = m.look.dp(24);
        if (isPressed()) m.look.shape(m.look.press, 20).draw(c);
        m.look.icon(c, icon, (w - size) / 2, (h - size) / 2, size, color);
    }
}
