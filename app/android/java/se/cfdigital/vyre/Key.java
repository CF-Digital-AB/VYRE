package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.view.View;

/** A button with one icon, at least 48 x 48. */
@SuppressLint("ViewConstructor")
class Key extends View {
    final Main m;
    int icon, color;
    /** How far the icon stands from the middle, in dp. */
    float aside;
    private int ground = -1;

    Key(Main m, int icon, Runnable act) {
        super(m);
        this.m = m;
        this.icon = icon;
        color = m.look.text;
        setOnClickListener(v -> act.run());
        setDefaultFocusHighlightEnabled(false);
        Spoken.as(this, "android.widget.Button");
    }

    Key named(String name) {
        setContentDescription(name);
        return this;
    }

    void set(int icon, int color) {
        this.icon = icon;
        this.color = color;
        if (ground != m.look.press) {
            ground = m.look.press;
            setBackground(m.look.touch(0, 20, 4, 6));
        }
        invalidate();
    }

    /** What cannot be done stays in its place, but faint. */
    void able(boolean on) {
        setEnabled(on);
        setAlpha(on ? 1 : .38f);
    }

    @Override protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight(), size = m.look.dp(24);
        m.look.icon(c, icon, (w - size) / 2 + m.look.dp(aside), (h - size) / 2, size, color);
    }
}
