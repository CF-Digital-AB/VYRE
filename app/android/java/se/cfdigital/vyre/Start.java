package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.View;
import android.view.ViewGroup;

/** The start page: clock, landscape, favourites and one card at a time. */
@SuppressLint("ViewConstructor")
final class Start extends ViewGroup {
    private final Main m;
    private final Lake lake;

    Start(Main m) {
        super(m);
        this.m = m;
        lake = new Lake(m);
        addView(lake);
    }

    /** From view `start`. */
    void draw() {
        setBackgroundColor(m.look.page);
        lake.setVisibility(m.look.secret ? View.GONE : View.VISIBLE);
        lake.invalidate();
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
        lake.measure(w, h);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        lake.layout(0, 0, r - l, b - t);
    }
}
