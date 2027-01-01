package se.cfdigital.vyre;

import android.content.Context;
import android.widget.ScrollView;

/** When not everything fits, this is where it starts: at the lower end, with what is used most and is nearest the thumb. */
final class Foot extends ScrollView {
    /** A question, what is read aloud and what begins with whose it is start at their beginning all the same. */
    boolean top;
    private int over;

    Foot(Context c) {
        super(c);
        setVerticalScrollBarEnabled(false);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        super.onLayout(changed, l, t, r, b);
        int all = getChildAt(0).getHeight(), now = all - getHeight();
        if (now == over) return;
        over = now;
        // A field that is written in, or where a keyboard stands, has been scrolled to already.
        if (!top && findFocus() == null) scrollTo(0, all);
    }

    /** Says that there is more above. Below there is always the room for Android's own line. */
    @Override protected float getBottomFadingEdgeStrength() {
        return 0;
    }
}
