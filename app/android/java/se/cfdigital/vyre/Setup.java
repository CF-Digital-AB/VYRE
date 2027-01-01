package se.cfdigital.vyre;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.util.TypedValue;
import android.webkit.WebView;
import java.util.ArrayList;
import java.util.List;

/** Settings. From view `setup`, which has both the texts and what is chosen. */
final class Setup extends Own {
    private static final String RELEASES = "https://github.com/CF-Digital-AB/VYRE/releases";
    /** What the core sent, for the choices of each row. */
    private List<String[]> all = List.of();

    Setup(Main m) {
        super(m);
        fill(false);
    }

    @Override String name() {
        return m.core.say("Inställningar");
    }

    @Override void dock(Dock d) {
        d.own(name(), null, 0, null, null);
    }

    @Override boolean news(String what) {
        return what.equals("setup");
    }

    @Override List<Item> items() {
        all = m.core.rows("setup");
        List<Item> out = new ArrayList<>();
        boolean first = true;
        for (String[] p : all) {
            if (p[0].equals("option") || p.length < 2) continue;
            if (p[0].equals("head")) {
                if (out.size() > 0) out.get(out.size() - 1).last = true;
                Item head = new Item(Item.HEAD, -number(p[1]), p[1]);
                // More air than between a heading and its own rows.
                if (out.size() > 0) head.tall = m.look.dp(52);
                out.add(head);
                first = true;
                continue;
            }
            if (p.length < 4) continue;
            Item i = new Item(Item.CARD, number(p[0] + p[1]), p[2]);
            i.row = p;
            i.second = p[3];
            i.first = first;
            first = false;
            if (p[0].equals("switch")) i.toggle = p.length > 4 && p[4].equals("1") ? 2 : 1;
            i.taps = !p[1].equals("version");
            out.add(i);
        }
        if (out.size() > 0) out.get(out.size() - 1).last = true;
        return out;
    }

    @Override public void tap(Item i, int button) {
        String key = i.row[1];
        switch (i.row[0]) {
            case "switch":
                m.look.feel(rows, i.toggle == 2 ? Look.OFF : Look.ON);
                m.core.turn(Core.line("set", key, i.toggle == 2 ? "av" : "på"));
                break;
            case "choice": choose(i); break;
            default: open(key); break;
        }
    }

    private void choose(Item i) {
        String key = i.row[1];
        Sheet s = new Sheet(m, i.title).title(i.title);
        // Before Android 13 the choice does not reach the pages, which is what the line about languages promises.
        if (i.row.length > 4 && !i.row[4].isEmpty() && !(key.equals("språk") && Build.VERSION.SDK_INT < 33)) s.text(i.row[4]);
        for (String[] p : all) {
            if (!p[0].equals("option") || p.length < 5 || !p[1].equals(key)) continue;
            boolean chosen = p[4].equals("1");
            Line v = new Line(m, p[3], p.length > 5 && !p[5].isEmpty() ? p[5] : null);
            // Each size is written in itself, so that it can be seen before it is chosen.
            if (key.equals("textstorlek")) v.text.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16 * Main.number(p[2]) / 100f);
            if (chosen) v.end(s.new Mark(R.drawable.i_check, m.look.accent), m.look.dp(24), 20);
            v.act(() -> {
                s.close();
                m.core.turn(Core.line("set", key, p[2]));
            });
            Spoken.as(v, "android.widget.RadioButton").checked(chosen);
            s.bare(v);
        }
        s.show();
    }

    private void open(String name) {
        switch (name) {
            case "role": Role.ask(m); break;
            case "past": m.lists.open("past"); break;
            case "paused": paused(); break;
            case "wipe": wipe(); break;
            case "engine": engine(); break;
            case "releases": leave(Core.line("open", RELEASES, "front", m.tab.get("id"))); break;
            case "licences": m.root.screen(new Fine(m)); break;
            default: break;
        }
    }

    private void wipe() {
        String text = m.core.say("Vill du radera alla kakor, inloggningar och cachen? Du loggas ut överallt. Det går inte att ångra.");
        new Sheet(m, text).title(text).ask(m.core.say("Avbryt"), m.core.say("Rensa"), true, yes -> {
            if (yes) m.core.turn("wipe\t*");
        }).show();
    }

    /** Android's own page about the app that draws the web pages. */
    private void engine() {
        PackageInfo p = WebView.getCurrentWebViewPackage();
        if (p == null) return;
        try {
            m.startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", p.packageName, null)));
        } catch (ActivityNotFoundException e) {
            android.util.Log.w("VYRE", "No page about WebView");
        }
    }

    /** Shield can be turned on again for one site after another. */
    private void paused() {
        List<String> sites = new ArrayList<>();
        for (String[] p : m.core.rows("paused")) if (p[0].equals("site") && p.length > 1) sites.add(p[1]);
        String name = m.core.say("Webbplatser där Shield är pausad");
        Sheet s = new Sheet(m, name).title(name);
        if (sites.isEmpty()) s.text(m.core.say("Inga webbplatser här än"));
        for (String host : sites) {
            s.bare(new Line(m, host, m.core.say("Slå på")).tile(host).act(() -> {
                s.close();
                m.core.turn(Core.line("shield", host, 1));
                if (sites.size() > 1) paused();
            }));
        }
        s.show();
    }
}
