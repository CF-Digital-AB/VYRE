package se.cfdigital.vyre;

import android.text.InputType;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Favourites in the order that the user has given them. From view `marks`. */
final class Marks extends Own {
    private static final long SHOWN = -10;
    /** How many the start page has room for. */
    private static final int START = 8;
    private boolean editing;
    private List<Item> now = List.of();

    Marks(Main m) {
        super(m);
        fill(false);
    }

    @Override String name() {
        return m.core.say("Favoriter");
    }

    @Override void dock(Dock d) {
        boolean some = now.size() > 2;
        d.own(name(), null, editing ? R.drawable.i_check : R.drawable.i_edit, m.core.say(editing ? "Klar" : "Redigera"), some ? this::turn : null);
    }

    private void turn() {
        editing = !editing;
        fill(false);
        dock(m.root.dock);
    }

    @Override boolean back() {
        if (!editing) return false;
        turn();
        return true;
    }

    @Override boolean news(String what) {
        return what.equals("marks");
    }

    @Override void draw(String what) {
        super.draw(what);
        if (news(what)) dock(m.root.dock);
    }

    @Override List<Item> items() {
        Look k = m.look;
        List<Item> out = new ArrayList<>();
        List<String[]> marks = new ArrayList<>();
        for (String[] p : m.core.rows("marks")) if (p[0].equals("mark") && p.length > 4) marks.add(p);
        if (marks.isEmpty()) {
            editing = false;
            out.add(new Item(Item.TEXT, SHOWN - 1, m.core.say("Inga favoriter än")));
            out.add(new Item(Item.TEXT, NOTHING, m.core.say("Öppna menyn på en sida och välj Spara.")));
        } else {
            out.add(new Item(Item.HEAD, SHOWN, m.core.say("Syns på startsidan")));
        }
        for (int n = 0; n < marks.size(); n++) {
            String[] p = marks.get(n);
            Item i = new Item(Item.LINE, number(p[4]), p[2]);
            i.row = p;
            i.host = i.second = p[3];
            i.lifts = true;
            // The rest has no heading of its own, only a line above it.
            i.parted = n == START;
            if (editing) i.buttons = new Item.Button[] {
                    new Item.Button(R.drawable.i_up, n == 0 ? k.outline : k.muted, m.core.say("Flytta upp") + ", " + p[2]),
                    new Item.Button(R.drawable.i_down, n == marks.size() - 1 ? k.outline : k.muted, m.core.say("Flytta ned") + ", " + p[2]),
                    new Item.Button(R.drawable.i_close, k.muted, m.core.say("Ta bort %1", p[2]))};
            out.add(i);
        }
        now = out;
        return out;
    }

    @Override public void tap(Item i, int button) {
        int n = Main.number(i.row[1]);
        switch (button) {
            case 0:
                if (editing) edit(m, n, i.row[2], i.row[4]);
                else go(i.row[4]);
                break;
            case 1: move(i, n - 1); break;
            case 2: move(i, n + 1); break;
            default: m.core.turn(Core.line("unmark", i.row[4])); break;
        }
    }

    private void move(Item i, int to) {
        int n = Main.number(i.row[1]), count = 0;
        for (Item j : now) if (j.kind == Item.LINE) count++;
        if (to >= 0 && to < count && to != n) m.core.turn(Core.line("markmove", n, to));
    }

    @Override public void hold(Item i) {
        if (i.kind != Item.LINE) return;
        Sheet s = new Sheet(m, i.title).title(i.title);
        s.danger(R.drawable.i_close, m.core.say("Ta bort"), () -> m.core.turn(Core.line("unmark", i.row[4])));
        s.row(R.drawable.i_edit, m.core.say("Redigera"), null, () -> edit(m, Main.number(i.row[1]), i.row[2], i.row[4]));
        m.lists.others(s, i.row[4]);
        s.show();
    }

    @Override public Map<String, Runnable> extras(Item i) {
        Map<String, Runnable> out = new LinkedHashMap<>();
        if (i.kind != Item.LINE) return out;
        int n = Main.number(i.row[1]);
        out.put(m.core.say("Redigera"), () -> edit(m, n, i.row[2], i.row[4]));
        out.put(m.core.say("Flytta upp"), () -> move(i, n - 1));
        out.put(m.core.say("Flytta ned"), () -> move(i, n + 1));
        out.put(m.core.say("Ta bort"), () -> m.core.turn(Core.line("unmark", i.row[4])));
        return out;
    }

    /** Below the title and the heading. */
    @Override public boolean fits(Item i, int below) {
        return below >= 2;
    }

    @Override public void dropped(Item i, int above, int below, boolean low, Item onto) {
        int from = Main.number(i.row[1]), to = below - 2;
        move(i, to > from ? to - 1 : to);
    }

    /** The sheet for one of them, `n` from 0. */
    static void edit(Main m, int n, String name, String url) {
        Sheet s = new Sheet(m, m.core.say("Redigera favorit")).title(m.core.say("Redigera favorit"));
        EditText a = field(m, s, m.core.say("Namn"), name, InputType.TYPE_TEXT_FLAG_CAP_SENTENCES, EditorInfo.IME_ACTION_NEXT);
        EditText b = field(m, s, m.core.say("Adress"), url, InputType.TYPE_TEXT_VARIATION_URI, EditorInfo.IME_ACTION_DONE);
        s.closed(() -> m.root.keyboard(a, false));
        s.ask(m.core.say("Avbryt"), m.core.say("Spara"), false, yes -> {
            if (yes) m.core.turn(Core.line("markedit", n, a.getText().toString().trim(), b.getText().toString().trim()));
        }).show();
    }

    private static EditText field(Main m, Sheet s, String name, String text, int type, int key) {
        TextView head = m.look.label(Look.SMALL, m.look.muted, name);
        EditText v = m.look.field(name, text);
        v.setInputType(InputType.TYPE_CLASS_TEXT | type);
        v.setImeOptions(v.getImeOptions() | key | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
        v.setId(android.view.View.generateViewId());
        head.setLabelFor(v.getId());
        s.add(head).add(v);
        return v;
    }
}
