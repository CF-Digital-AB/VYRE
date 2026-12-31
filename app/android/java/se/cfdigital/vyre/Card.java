package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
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
    }

    void set(String host, String title) {
        this.host = host;
        this.title = title;
        setBackgroundColor(m.look.page);
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float size = m.look.dp(48), x = getWidth() / 2f, y = getHeight() / 2f;
        m.look.tile(c, host, x - size / 2, y - size, size);
        TextPaint p = new TextPaint(m.look.pen(Look.ROW, m.look.text));
        p.setTextAlign(android.graphics.Paint.Align.CENTER);
        CharSequence cut = TextUtils.ellipsize(title, p, getWidth() - m.look.dp(48), TextUtils.TruncateAt.END);
        c.drawText(cut, 0, cut.length(), x, y + m.look.dp(28), p);
    }
}
