package se.cfdigital.vyre;

import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.List;

/** Editing the address, with suggestions and the best one nearest the field. */
final class Typing extends Screen implements Typed {
    private final LinearLayout list;
    private final String text;
    private boolean used;

    Typing(Main m, String text) {
        super(m);
        this.text = text;
        list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setGravity(Gravity.BOTTOM);
        list.setBackgroundColor(m.look.page);
        list.setOnClickListener(v -> m.root.screen(null));
    }

    @Override View view() {
        return list;
    }

    @Override String name() {
        return m.core.say("Sök med %1 eller skriv en adress", m.tab.getOrDefault("engine", ""));
    }

    @Override void dock(Dock d) {
        d.field(text, name(), this);
    }

    @Override public void typed(String s) {
        list.removeAllViews();
        List<String[]> rows = m.core.rows("hint", s);
        for (int i = rows.size() - 1; i >= 0; i--) {
            String[] p = rows.get(i);
            TextView v = m.look.label(Look.ROW, m.look.text, p[1] + "\n" + p[2]);
            v.setGravity(Gravity.CENTER_VERTICAL);
            v.setPadding(m.look.dp(20), 0, m.look.dp(20), 0);
            v.setMinHeight(m.look.dp(56));
            if (i == 0) v.setBackgroundColor(m.look.soft);
            v.setOnClickListener(w -> choose(p));
            list.addView(v, new LinearLayout.LayoutParams(-1, -2));
        }
    }

    private void choose(String[] p) {
        if (p[0].equals("tab")) leave(Core.line("show", p[4]));
        else leave(Core.line("go", m.tab.get("id"), p[3]));
    }

    @Override public void go(String s) {
        if (!s.trim().isEmpty()) leave(Core.line("go", m.tab.get("id"), s));
    }

    private void leave(String command) {
        used = true;
        m.root.screen(null);
        m.core.turn(command);
    }

    @Override void keyboardClosed() {
        m.root.screen(null);
    }

    /** A new tab that was opened for this and never used goes again. */
    @Override void closed() {
        m.root.keyboard(list, false);
        if (!used) m.core.turn(Core.line("unused", m.tab.get("id")));
    }
}
