package se.cfdigital.vyre;

import android.view.Gravity;
import android.widget.TextView;

/** The sheet for the site on show: Shield, connection, permissions and what it has saved. */
final class Site {
    private Site() {}

    static void open(Main m) {
        boolean safe = "safe".equals(m.tab.get("state"));
        String url = m.tab.getOrDefault("url", ""), id = m.tab.getOrDefault("id", "0");
        // The core does not keep an address that is very long, but the site has a name all the same.
        if (url.isEmpty() && m.pages.front() != null && (safe || "plain".equals(m.tab.get("state")))) url = m.pages.front().address();
        String site = Names.server(url), host = Names.host(url);
        if (site.isEmpty()) return;
        // Whose it is comes first, whatever fits.
        Sheet s = new Sheet(m, site).title(site).read();
        if (safe) s.row(R.drawable.i_lock, m.core.say("Säker anslutning"), m.core.say("Bara %1 kan läsa det du skickar", site), null);
        else if ("plain".equals(m.tab.get("state"))) s.row(R.drawable.i_warn, m.core.say("Anslutningen är inte säker"), m.core.say("Andra på nätverket kan läsa det du skickar. Skriv inga lösenord här."), null);
        for (String[] p : m.core.rows("may", site)) {
            if (p.length < 3 || !p[0].equals("may")) continue;
            String kind = p[1];
            s.bare(row(m, Ask.icon(kind), name(m, kind), p[2].equals("1") ? m.core.say("Tillåtet") : m.core.say("Inte tillåtet"), m.core.say("Ta bort"), () -> {
                s.close();
                m.core.turn(Core.line("disallow", site, kind));
            }));
        }
        if (m.pages.canWipe()) s.bare(row(m, R.drawable.i_trash, m.core.say("Kakor och data för webbplatsen"), null, m.core.say("Rensa"), () -> {
            s.close();
            wipe(m, host);
        }));
        s.line();
        String shield = m.tab.getOrDefault("shield", "on"), count = m.tab.getOrDefault("blocked", "0");
        if (shield.equals("off")) {
            s.bare(row(m, R.drawable.i_shield_dash, m.core.say("Shield är avstängt i inställningarna"), null, m.core.say("Slå på"), () -> {
                s.close();
                m.core.turn(Core.line("set", "shield", "på"), Core.line("reload", id));
            }));
        } else {
            boolean on = shield.equals("on");
            s.toggle(on ? R.drawable.i_shield : R.drawable.i_shield_dash, on ? m.core.say("Shield är på") : m.core.say("Shield är pausad"),
                    !on ? m.core.say("Annonser och spårare stoppas inte här") : count.isEmpty() || count.equals("0") ? m.core.say("Inget att stoppa på sidan än") : m.core.say("%1 annonser och spårare stoppade på sidan", count), on, now -> {
                        s.close();
                        m.core.turn(Core.line("shield", host, now ? 1 : 0));
                    });
            if (on) s.text(m.core.say("Stäng av om sidan ser trasig ut. Sidan laddas om."));
        }
        s.show();
    }

    /** A row with a word at the end that says what touching it does. */
    private static Line row(Main m, int icon, String text, String second, String act, Runnable run) {
        TextView v = m.look.label(Look.BUTTON, m.look.accent, act);
        v.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        Line l = new Line(m, text, second).icon(icon, m.look.text).end(v, android.view.ViewGroup.LayoutParams.WRAP_CONTENT, 20).act(run);
        l.setContentDescription(act + ", " + text + (second == null ? "" : ", " + second));
        return l;
    }

    private static String name(Main m, String kind) {
        switch (kind) {
            case "camera": return m.core.say("Kamera");
            case "mic": return m.core.say("Mikrofon");
            case "place": return m.core.say("Plats");
            default: return m.core.say("Skyddad film");
        }
    }

    private static void wipe(Main m, String host) {
        String ask = m.core.say("Vill du radera det som %1 har sparat? Du loggas ut där.", host);
        new Sheet(m, ask).title(ask).ask(m.core.say("Avbryt"), m.core.say("Rensa"), true, yes -> {
            if (yes) m.core.turn(Core.line("wipe", host));
        }).show();
    }
}
