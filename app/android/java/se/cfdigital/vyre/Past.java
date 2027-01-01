package se.cfdigital.vyre;

import android.text.format.DateFormat;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Visited pages, the latest first. From view `past`. */
final class Past extends Own implements Typed {
    private static final int STEP = 200;
    private int most = STEP;
    private boolean searching;
    private String find = "";

    Past(Main m) {
        super(m);
        fill(false);
    }

    @Override String name() {
        return m.core.say("Historik");
    }

    @Override void dock(Dock d) {
        String hint = m.core.say("Sök i historiken");
        if (searching) d.field(find, hint, this);
        else d.own(hint, this::search, R.drawable.i_trash, m.core.say("Rensa historik"), this::clear);
    }

    @Override boolean narrow() {
        return searching;
    }

    @Override boolean news(String what) {
        return what.equals("past");
    }

    @Override List<Item> items() {
        Look k = m.look;
        List<Item> out = new ArrayList<>();
        java.text.DateFormat clock = DateFormat.getTimeFormat(m);
        for (String[] p : m.core.rows("past", find, most)) {
            if (p[0].equals("head") && p.length > 1) {
                out.add(new Item(Item.HEAD, -number(p[1]), p[1]));
            } else if (p[0].equals("visit") && p.length > 4) {
                Item i = new Item(Item.LINE, number(p[1] + p[4]), p[2].isEmpty() ? p[3] : p[2]);
                i.row = p;
                i.host = p[3];
                i.second = clock.format(new Date(seconds(p[1]) * 1000)) + " · " + p[3];
                i.swipes = true;
                i.buttons = new Item.Button[] {new Item.Button(R.drawable.i_close, k.muted, m.core.say("Ta bort från historiken"))};
                out.add(i);
            } else if (p[0].equals("more")) {
                out.add(new Item(Item.MORE, MORE, m.core.say("Visa fler")));
            } else if (p[0].equals("none") && p.length > 1) {
                out.add(new Item(Item.TEXT, NOTHING, p[1]));
            }
        }
        return out;
    }

    private static long seconds(String s) {
        try {
            return Long.parseLong(s);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    @Override public void tap(Item i, int button) {
        if (i.id == MORE) {
            most += STEP;
            fill(true);
        } else if (button == 1) {
            remove(i);
        } else {
            go(i.row[4]);
        }
    }

    private void remove(Item i) {
        m.core.turn(Core.line("unvisit", i.row[1], i.row[4]));
    }

    @Override public void swiped(Item i) {
        remove(i);
    }

    @Override public void hold(Item i) {
        if (i.kind != Item.LINE) return;
        String url = i.row[4];
        Sheet s = new Sheet(m, i.title).title(i.title);
        s.danger(R.drawable.i_close, m.core.say("Ta bort från historiken"), () -> remove(i));
        s.row(R.drawable.i_share, m.core.say("Dela länk"), null, () -> Clip.share(m, url));
        s.row(R.drawable.i_copy, m.core.say("Kopiera länk"), null, () -> Clip.copy(m, url, 1));
        m.lists.others(s, url);
        s.show();
    }

    @Override public Map<String, Runnable> extras(Item i) {
        Map<String, Runnable> out = new LinkedHashMap<>();
        if (i.kind != Item.LINE) return out;
        out.put(m.core.say("Alternativ för %1", i.title), () -> hold(i));
        return out;
    }

    // --------------------------------------------------------------- Search

    private void search() {
        searching = true;
        fill(false);
        rows.scrolled(0);
        dock(m.root.dock);
    }

    @Override public void typed(String text) {
        find = text;
        most = STEP;
        rows.later(() -> {
            fill(false);
            rows.scrolled(0);
        });
    }

    @Override public void go(String text) {
        m.root.keyboard(rows, false);
    }

    @Override boolean back() {
        if (!searching) return false;
        searching = false;
        find = "";
        m.root.keyboard(rows, false);
        fill(false);
        dock(m.root.dock);
        return true;
    }

    @Override void keyboardClosed() {
        if (searching && find.isEmpty() && m.root.sheet() == null) back();
    }

    @Override void closed() {
        if (searching) m.root.keyboard(rows, false);
    }

    // --------------------------------------------------------------- Clearing

    /** Nothing is chosen from the start, so that nobody clears more than they meant to. */
    private void clear() {
        List<String[]> spans = new ArrayList<>();
        for (String[] p : m.core.rows("spans")) if (p.length > 3) spans.add(p);
        if (spans.isEmpty()) return;
        int[] chosen = {0};
        Sheet s = new Sheet(m, m.core.say("Rensa historik")).title(m.core.say("Välj hur långt tillbaka"));
        TextView count = m.look.label(Look.HOST, m.look.muted, "");
        count.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        Runnable draw = () -> {
            for (int i = 0; i < spans.size(); i++) ((Choice) list.getChildAt(i)).set(i == chosen[0]);
            String n = spans.get(chosen[0])[3];
            boolean one = n.equals("1");
            count.setText(one ? m.core.say("Tar bort 1 besök") : m.core.say("Tar bort %1 besök", n));
        };
        for (int i = 0; i < spans.size(); i++) {
            int n = i;
            list.addView(new Choice(m, spans.get(i)[2], () -> {
                chosen[0] = n;
                draw.run();
            }));
        }
        draw.run();
        s.bare(list).add(count);
        s.ask(m.core.say("Avbryt"), m.core.say("Rensa"), true, yes -> {
            if (yes) m.core.turn(Core.line("forget", spans.get(chosen[0])[1]));
        }).show();
    }
}
