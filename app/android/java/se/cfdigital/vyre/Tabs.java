package se.cfdigital.vyre;

import android.view.Gravity;
import android.view.View;
import android.widget.TextView;
import java.util.List;

/** The overview of all tabs, newest lowest. */
final class Tabs extends Screen implements Rows.Source, Strip.Taps {
    private final Rows rows;
    private boolean secret;
    private List<String[]> all = List.of();

    Tabs(Main m) {
        super(m);
        secret = Main.is(m.tab, "private");
        rows = new Rows(m);
        rows.setBackgroundColor(m.look.page);
        m.core.turn(Core.line("!list", 1));
        read(false);
        for (int i = 0; i < all.size(); i++) if (all.get(i)[0].equals("tab") && all.get(i)[5].contains("c")) rows.hold(i, .62f);
    }

    private void read(boolean animate) {
        all = m.core.rows("tabs", secret ? 1 : 0, "");
        rows.show(this, animate);
    }

    @Override View view() {
        return rows;
    }

    @Override String name() {
        return m.core.say("Flikar, %1 öppna", m.tab.getOrDefault("count", ""));
    }

    @Override boolean strip() {
        return true;
    }

    @Override void dock(Dock d) {
        String n = all.isEmpty() ? "0" : all.get(0)[1];
        d.tabs(n.equals("1") ? m.core.say("Sök bland flikar") : m.core.say("Sök bland %1 flikar", n), () -> {});
        m.root.strip.show(this, secret, false);
    }

    @Override boolean secret() {
        return secret;
    }

    @Override void draw(String what) {
        if (what.equals("tabs") || what.equals("app")) read(true);
    }

    @Override void closed() {
        m.core.turn(Core.line("!list", 0));
    }

    @Override public int count() {
        return all.size();
    }

    @Override public int kind(int i) {
        return all.get(i)[0].equals("tab") ? 1 : 0;
    }

    @Override public int height(int i) {
        return m.look.dp(all.get(i)[0].equals("head") ? 72 : all.get(i)[0].equals("folder") ? 48 : 56);
    }

    @Override public long id(int i) {
        return all.get(i)[0].equals("head") ? 0 : Long.parseLong(all.get(i)[1]);
    }

    @Override public View make(int kind) {
        TextView v = m.look.label(Look.ROW, m.look.text, "");
        v.setGravity(Gravity.CENTER_VERTICAL);
        v.setPadding(m.look.dp(20), 0, m.look.dp(20), 0);
        return v;
    }

    @Override public void bind(View v, int i) {
        String[] p = all.get(i);
        TextView t = (TextView) v;
        if (p[0].equals("head")) t.setText(p[1].equals("1") ? m.core.say("1 flik") : m.core.say("%1 flikar", p[1]));
        else t.setText(p[2]);
        if (!p[0].equals("tab")) return;
        t.setOnClickListener(w -> {
            m.core.turn(Core.line("show", p[1]));
            m.root.screen(null);
        });
        if (p[5].contains("c")) t.setBackground(m.look.shape(m.look.panel, 12));
    }

    @Override public void folder(long id) {}

    @Override public void options(long id) {
        options(m, id);
    }

    @Override public void side() {
        secret = !secret;
        read(false);
        m.draw("bar");
        dock(m.root.dock);
    }

    @Override public void newFolder() {
        m.core.turn("folder\tnew");
    }

    @Override public void moveTo(long id) {}

    /** The sheet of a folder. */
    static void options(Main m, long id) {}
}
