package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.View;

/** Stands in for a page that is not ready: the site's picture and the title. */
@SuppressLint("ViewConstructor")
final class Card extends View {
    private final Main m;
    private String host = "", title = "";

    Card(Main m) {
        super(m);
        this.m = m;
        setVisibility(GONE);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        // The page under it must not be touched before it is seen.
        setClickable(true);
        setFocusable(false);
    }

    void set(String host, String title) {
        this.host = host;
        this.title = title;
        setBackgroundColor(m.look.page);
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float size = m.look.dp(48), x = getWidth() / 2f, y = getHeight() / 2f;
        if (host.isEmpty()) m.look.icon(c, R.drawable.i_search, x - size / 2, y - size, size, m.look.muted);
        else m.look.tile(c, host, x - size / 2, y - size, size);
        TextPaint p = new TextPaint(m.look.pen(Look.ROW, m.look.text));
        CharSequence cut = TextUtils.ellipsize(title, p, getWidth() - m.look.dp(48), TextUtils.TruncateAt.END);
        p.setTextAlign(Paint.Align.CENTER);
        c.drawText(cut, 0, cut.length(), x, y + m.look.dp(12) - p.ascent(), p);
    }
}
