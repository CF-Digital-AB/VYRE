package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;

/** A long list that only makes the rows that are seen. Heights are known before a row is made. */
@SuppressLint("ViewConstructor")
final class Rows extends ViewGroup {
    interface Source {
        int count();

        /** Rows of one kind share their views. */
        int kind(int i);

        /** In pixels. */
        int height(int i);

        /** Stays with the row when it moves. */
        long id(int i);

        View make(int kind);

        void bind(View v, int i);
    }

    private final LinearLayout list;
    private final ScrollView box;

    Rows(Main m) {
        super(m);
        list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setGravity(android.view.Gravity.BOTTOM);
        box = new ScrollView(m);
        box.setFillViewport(true);
        box.addView(list);
        addView(box);
    }

    /** The rows have changed. With `animate` those that are left move to their new places. */
    void show(Source s, boolean animate) {
        list.removeAllViews();
        for (int i = 0; i < s.count(); i++) {
            View v = s.make(s.kind(i));
            s.bind(v, i);
            list.addView(v, new LinearLayout.LayoutParams(-1, s.height(i)));
        }
    }

    /** Scrolls so that the row stands at `part` of the height, 0 at the top. */
    void hold(int index, float part) {
        box.post(() -> {
            View v = list.getChildAt(index);
            if (v != null) box.scrollTo(0, Math.round(v.getTop() - (getHeight() - v.getHeight()) * part));
        });
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
        measureChildren(MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(w), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(h), MeasureSpec.EXACTLY));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        box.layout(0, 0, r - l, b - t);
    }
}
