package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** The landscape of the start page. */
@SuppressLint("ViewConstructor")
final class Lake extends View {
    private final Main m;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

    Lake(Main m) {
        super(m);
        this.m = m;
    }

    @Override protected void onDraw(Canvas c) {
        paint.setColor(m.look.dark ? 0xff394949 : 0xffa9cdc3);
        c.drawRect(0, getHeight() * .56f, getWidth(), getHeight(), paint);
    }
}
