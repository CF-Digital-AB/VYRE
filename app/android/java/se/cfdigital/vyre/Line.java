package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

/** A row to touch: a picture, one or two texts and perhaps something at the end. For sheets, not for long lists. */
@SuppressLint("ViewConstructor")
final class Line extends LinearLayout {
    final TextView text;
    private final Main m;
    private int icon, color;
    private float at = 20;
    private String host;

    /** `second` may be null. */
    Line(Main m, String title, String second) {
        super(m);
        this.m = m;
        setWillNotDraw(false);
        setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout texts = new LinearLayout(m);
        texts.setOrientation(VERTICAL);
        text = m.look.label(Look.ROW, m.look.text, title);
        texts.addView(text);
        if (second != null) texts.addView(m.look.label(Look.SMALL, m.look.muted, second));
        addView(texts, new LayoutParams(0, -2, 1));
        setPadding(m.look.dp(20), m.look.dp(6), m.look.dp(20), m.look.dp(6));
        setMinimumHeight(m.look.dp(second == null ? 52 : 56));
        setContentDescription(second == null ? title : title + ", " + second);
    }

    /** R.drawable.i_shield and i_shield_dash are drawn as the whole sign of Shield, on and paused. */
    Line icon(int icon, int color) {
        this.icon = icon;
        this.color = color;
        return begin(at, at + 40);
    }

    /** The picture of a site, 28 x 28. */
    Line tile(String host) {
        this.host = host;
        return begin(at, at + 42);
    }

    /** Where the picture and the text begin, in dp from the left. */
    Line begin(float picture, float text) {
        at = picture;
        setPadding(m.look.dp(text), getPaddingTop(), getPaddingRight(), getPaddingBottom());
        return this;
    }

    /** One line of each text, cut at the end. */
    Line cut() {
        LinearLayout texts = (LinearLayout) getChildAt(0);
        for (int i = 0; i < texts.getChildCount(); i++) {
            TextView v = (TextView) texts.getChildAt(i);
            v.setSingleLine();
            v.setEllipsize(TextUtils.TruncateAt.END);
        }
        return this;
    }

    /** `right` is what is left of the row after it, in dp. */
    Line end(View v, int width, int right) {
        setPadding(getPaddingLeft(), getPaddingTop(), m.look.dp(right), getPaddingBottom());
        addView(v, new LayoutParams(width, m.look.dp(48)));
        return this;
    }

    /** What touching it does. The ground is 8 from the sides. */
    Line act(Runnable act) {
        setBackground(m.look.touch(0, 12, 8, 1));
        setDefaultFocusHighlightEnabled(false);
        setOnClickListener(v -> act.run());
        Spoken.as(this, "android.widget.Button");
        return this;
    }

    @Override protected void onDraw(Canvas c) {
        float y = getHeight() / 2f, x = m.look.dp(at), size = m.look.dp(host == null ? 24 : 28);
        if (host != null) m.look.tile(c, host, x, y - size / 2, size);
        else if (icon == R.drawable.i_shield || icon == R.drawable.i_shield_dash) m.look.shield(c, icon == R.drawable.i_shield, x, y - size / 2, size);
        else if (icon != 0) m.look.icon(c, icon, x, y - size / 2, size, color);
    }
}
