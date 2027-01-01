package se.cfdigital.vyre;

import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

/** Editing the address and searching. What the core suggests has the best one nearest the field. */
final class Typing extends Screen implements Typed, Owner {
    private final String text, tab;
    private final FrameLayout all;
    private final Rows rows;
    private final ScrollView quiet;
    private final TextView count;
    private Grid grid;
    private boolean used;
    private String now;

    Typing(Main m, String text) {
        super(m);
        this.text = now = text;
        tab = m.tab.get("id");
        rows = new Rows(m, this, true);
        rows.reverse();
        rows.outside(() -> m.root.screen(null));
        rows.setVisibility(View.GONE);
        quiet = new ScrollView(m);
        quiet.setFillViewport(true);
        quiet.setVerticalScrollBarEnabled(false);
        // Only heard: how many suggestions there are.
        count = new TextView(m);
        count.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        count.setTextSize(1);
        count.setAlpha(0);
        all = new FrameLayout(m);
        all.addView(quiet);
        all.addView(rows);
        all.addView(count, new FrameLayout.LayoutParams(m.look.dp(1), m.look.dp(1)));
        calm();
    }

    @Override View view() {
        return all;
    }

    @Override String name() {
        return m.core.say("Sök med %1 eller skriv en adress", m.tab.getOrDefault("engine", ""));
    }

    @Override void dock(Dock d) {
        d.field(text, name(), this);
    }

    /** What is there before anything has been written: the favourites, a copied link, and what can be done with the address. */
    private void calm() {
        Look k = m.look;
        all.setBackgroundColor(k.page);
        LinearLayout list = new LinearLayout(m);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setGravity(Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        list.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        list.setOnClickListener(v -> m.root.screen(null));
        list.setSoundEffectsEnabled(false);
        list.setFocusable(false);
        int wide = Math.min(m.root.at.screen.w(), k.dp(640));
        List<String[]> marks = new ArrayList<>();
        for (String[] p : m.core.rows("start")) if (p[0].equals("mark") && p.length > 4) marks.add(p);
        grid = new Grid(m, this::leave);
        boolean low = m.root.at.low;
        grid.show(marks, k.text, Grid.columns(k, low), low ? 1 : 2);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(Math.min(m.root.at.screen.w() - k.dp(32), k.dp(low ? 720 : 480)), -2);
        p.setMargins(0, k.dp(8), 0, k.dp(8));
        list.addView(grid, p);
        if (Clip.hasLink(m)) {
            Line copied = new Line(m, m.core.say("Öppna länken du kopierade"), null).icon(R.drawable.i_paste, k.muted).act(() -> leave(Clip.text(m)));
            list.addView(copied, new LinearLayout.LayoutParams(wide, -2));
        }
        if (!text.isEmpty()) {
            LinearLayout row = new LinearLayout(m);
            boolean over = k.step > 0;
            row.setOrientation(over ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
            row.setPadding(k.dp(12), 0, k.dp(12), 0);
            quiet(row, m.core.say("Kopiera adress"), () -> Clip.copy(m, text, 1));
            quiet(row, m.core.say("Dela"), () -> Clip.share(m, text));
            quiet(row, m.core.say("Rensa fältet"), () -> m.root.dock.fill(""));
            list.addView(row, new LinearLayout.LayoutParams(wide, -2));
        }
        quiet.removeAllViews();
        quiet.addView(list, new ViewGroup.LayoutParams(-1, -2));
    }

    private void quiet(LinearLayout row, String text, Runnable act) {
        TextView v = m.look.button(text, m.look.field, m.look.text);
        v.setMinHeight(m.look.dp(48));
        v.setPadding(m.look.dp(12), m.look.dp(4), m.look.dp(12), m.look.dp(4));
        v.setOnClickListener(w -> act.run());
        boolean over = row.getOrientation() == LinearLayout.VERTICAL;
        LinearLayout.LayoutParams p = over ? new LinearLayout.LayoutParams(-1, -2) : new LinearLayout.LayoutParams(0, -1, row.getChildCount() == 2 ? 1.1f : 1.15f);
        p.setMargins(m.look.dp(4), m.look.dp(4), m.look.dp(4), m.look.dp(4));
        row.addView(v, p);
    }

    /** What is under a finger does not change. */
    @Override public void typed(String s) {
        now = s;
        rows.later(this::fill);
    }

    private void fill() {
        boolean calm = now.trim().isEmpty() || now.equals(text);
        quiet.setVisibility(calm ? View.VISIBLE : View.GONE);
        rows.setVisibility(calm ? View.GONE : View.VISIBLE);
        if (calm) {
            count.setText("");
            return;
        }
        Look k = m.look;
        List<Item> items = new ArrayList<>();
        List<String[]> hints = m.core.rows("hint", now);
        for (int n = hints.size() - 1; n >= 0; n--) {
            String[] p = hints.get(n);
            if (p.length < 6) continue;
            Item i = new Item(Item.LINE, n + 1, p[1]);
            i.row = p;
            i.second = p[2];
            i.best = n == 0;
            i.iconColor = k.muted;
            switch (p[0]) {
                case "search": i.icon = R.drawable.i_search; break;
                case "open": i.icon = R.drawable.i_outside; break;
                case "mark": i.icon = R.drawable.i_star; break;
                case "tab":
                    i.host = p[2];
                    i.second = m.core.say("Byt till fliken");
                    i.accent = true;
                    i.word = folder(p[5]);
                    break;
                default: i.icon = R.drawable.i_history; break;
            }
            if (!p[0].equals("tab") && n > 0) i.buttons = new Item.Button[] {new Item.Button(R.drawable.i_fill, k.muted, m.core.say("Använd som text"))};
            items.add(i);
        }
        rows.show(items, false);
        rows.hold(items.size() - 1, 1);
        count.setText(items.isEmpty() ? "" : m.core.say("%1 förslag", items.size()));
    }

    /** What comes after “Switch to tab”: the folder that the tab is in. */
    private String folder(String id) {
        if (id.equals("0") || id.isEmpty()) return "";
        for (String[] p : m.core.rows("tabs", 0, "")) if (p[0].equals("folder") && p[1].equals(id)) return " · " + p[2];
        return "";
    }

    @Override public void tap(Item i, int button) {
        String[] p = i.row;
        if (button == 1) {
            m.root.dock.fill(p[0].equals("search") ? p[1] : p[3]);
        } else if (p[0].equals("tab")) {
            m.core.turn(Core.line("show", p[4]));
            m.root.screen(null);
        } else {
            leave(p[3]);
        }
    }

    @Override public void go(String s) {
        leave(s);
    }

    private void leave(String address) {
        if (address.trim().isEmpty()) return;
        used = true;
        m.root.screen(null);
        m.core.turn(Core.line("go", tab, address));
    }

    @Override void draw(String what) {
        if (what.equals("app")) {
            rows.colours();
            calm();
            fill();
        }
        if (what.equals("marks")) calm();
        if (what.equals("faces")) {
            rows.again();
            for (int i = 0; i < grid.getChildCount(); i++) grid.getChildAt(i).invalidate();
        }
    }

    /** Not when something else has the keyboard, as a sheet over this. */
    @Override void keyboardClosed() {
        if (m.root.sheet() == null) m.root.screen(null);
    }

    /** A new tab that was opened for this and never used goes again. */
    @Override void closed() {
        m.root.keyboard(all, false);
        if (!used && "start".equals(m.core.card("tab", tab).get("state"))) m.core.turn(Core.line("unused", tab));
    }
}
