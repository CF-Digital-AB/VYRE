package se.cfdigital.vyre;

import android.view.View;
import android.widget.LinearLayout;

/** Settings. From view `setup`. */
final class Setup extends Screen {
    private final LinearLayout box;

    Setup(Main m) {
        super(m);
        box = new LinearLayout(m);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(m.look.page);
        box.addView(m.look.label(Look.TITLE, m.look.text, name()));
    }

    @Override View view() {
        return box;
    }

    @Override String name() {
        return m.core.say("Inställningar");
    }

    @Override void dock(Dock d) {
        d.own(name(), null, 0, null, null);
    }
}
