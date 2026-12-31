package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Stands in the place of a page that did not open and says why. From view `wrong`. */
@SuppressLint("ViewConstructor")
final class Wrong extends LinearLayout {
    private final Main m;

    Wrong(Main m) {
        super(m);
        this.m = m;
        setOrientation(VERTICAL);
        setGravity(Gravity.CENTER);
    }

    /** The whole window when Android has no WebView that VYRE can use. Only look and core exist then. */
    static View noEngine(Main m) {
        TextView v = m.look.label(Look.SHEET, m.look.text, m.core.say("Android System WebView saknas eller är för gammal"));
        v.setBackgroundColor(m.look.page);
        v.setGravity(Gravity.CENTER);
        return v;
    }

    void draw() {
        removeAllViews();
        setBackgroundColor(m.look.page);
        addView(m.look.label(Look.SHEET, m.look.text, m.core.say("Sidan kunde inte öppnas")));
    }
}
