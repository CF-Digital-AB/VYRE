package se.cfdigital.vyre;

import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.LinearLayout;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The overview of all tabs, newest lowest, or of all private tabs. From view `tabs`. */
final class Tabs extends Screen implements Owner, Strip.Taps, Typed {
    // Rows that are not tabs. A folder's number can be the same as a tab's, so its row counts from further up.
    private static final long HEADING = -1, NOTHING = -2, SEARCH = -3, FOLDER = 1L << 40;

    private final Rows rows;
    private boolean secret;
    /** What the core sent, with the tabs of folded folders too. */
    private List<String[]> all = List.of();
    private List<Item> items = List.of();
    // The same rows again, for what a gap between two of them means.
    private long[] folder = {};
    private boolean[] band = {}, shut = {};

    private final LinkedHashSet<Long> picked = new LinkedHashSet<>();
    private boolean choosing, searching;
    private String find = "";
    /** The folder that is on its way to another place. */
    private long carried;
    private long at;

    /** Where the list stood when it was closed. */
    static final class Place {
        private long when, tab;
        private int scroll;
    }

    Tabs(Main m) {
        super(m);
        secret = Main.is(m.tab, "private");
        rows = new Rows(m, this, true);
        rows.watch(this::watch);
        rows.keys();
        m.core.turn(Core.line("!list", 1));
        build(false);
        int i = current();
        if (i >= 0) rows.focus(items.get(i).id);
        Place p = m.lists.place;
        if (p.tab == number(m.tab.get("id")) && android.os.SystemClock.elapsedRealtime() - p.when < 30_000) rows.scrolled(p.scroll);
        else if (i >= 0) rows.hold(i, .62f);
    }

    @Override View view() {
        return rows;
    }

    @Override String name() {
        // The list's own number. The one in Main.tab is for the kind of tab that is on show.
        String n = all.isEmpty() ? "0" : all.get(0)[1];
        if (!secret) return m.core.say("Flikar, %1 öppna", n);
        return n.equals("0") ? m.core.say("Inga privata flikar") : n.equals("1") ? m.core.say("1 privat flik") : m.core.say("%1 privata flikar", n);
    }

    @Override boolean strip() {
        // Private tabs have no folders to be moved to.
        return choosing ? !secret : !searching;
    }

    @Override boolean secret() {
        return secret;
    }

    @Override void dock(Dock d) {
        if (choosing) {
            int n = picked.size();
            d.chosen(m.core.say("%1 valda", n), m.core.say("Stäng %1", n), this::unpick, () -> { if (n > 0) Clip.share(m, links(picks())); }, () -> close(picks()), this::more);
        } else if (searching) {
            d.field(find, hint(), this);
        } else {
            d.tabs(hint(), this::search);
        }
        m.root.strip.show(this, secret, choosing);
        m.root.strip.at(at);
    }

    private String hint() {
        String n = all.isEmpty() ? "0" : all.get(0)[1];
        return n.equals("1") || n.equals("0") ? m.core.say("Sök bland flikar") : m.core.say("Sök bland %1 flikar", n);
    }

    private void dock() {
        dock(m.root.dock);
    }

    @Override void draw(String what) {
        if (what.equals("app")) rows.colours();
        if (what.equals("tabs") || what.equals("app")) build(what.equals("tabs"));
        // The numbers in the toolbar.
        if (what.equals("bar") || what.equals("tabs")) dock();
        if (what.equals("faces")) rows.again();
    }

    @Override boolean back() {
        if (choosing) {
            unpick();
            return true;
        }
        if (!searching) return false;
        searching = false;
        find = "";
        m.root.keyboard(rows, false);
        build(false);
        int i = current();
        if (i >= 0) rows.hold(i, .62f);
        dock();
        return true;
    }

    @Override void closed() {
        m.lists.place.when = android.os.SystemClock.elapsedRealtime();
        m.lists.place.tab = searching ? 0 : number(m.tab.get("id"));
        m.lists.place.scroll = rows.scrolled();
        if (searching) m.root.keyboard(rows, false);
        m.core.turn(Core.line("!list", 0));
    }

    private static long number(String s) {
        try {
            return s == null || s.isEmpty() ? 0 : Long.parseLong(s);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    // --------------------------------------------------------------- The rows

    private void build(boolean animate) {
        all = m.core.rows("tabs", secret ? 1 : 0, searching ? find : "");
        if (!picked.isEmpty()) {
            LinkedHashSet<Long> left = new LinkedHashSet<>();
            for (String[] p : searching ? m.core.rows("tabs", secret ? 1 : 0, "") : all) if (p[0].equals("tab")) left.add(number(p[1]));
            picked.retainAll(left);
        }
        List<Item> now = new ArrayList<>();
        Item title = new Item(Item.TITLE, HEADING);
        now.add(title);
        Item under = null;
        int count = 0, rail = 0;
        for (String[] p : all) {
            if (p[0].equals("folder") && p.length > 5) {
                under = folder(p);
                rail = under.solid;
                now.add(under);
            } else if (p[0].equals("tab") && p.length > 5) {
                count++;
                long in = number(p[4]);
                boolean shown = p[5].contains("c");
                if (in == 0) under = null;
                if (in != 0 && in == carried || under != null && under.hosts.length > 0 && !shown) continue;
                now.add(tab(p, shown, under, in == 0 ? 0 : rail));
            }
        }
        boolean none = count == 0;
        title.title = secret ? count == 1 ? m.core.say("1 privat flik") : m.core.say("%1 privata flikar", count) : count == 1 ? m.core.say("1 flik") : m.core.say("%1 flikar", count);
        title.tall = m.look.dp(m.getResources().getConfiguration().screenHeightDp < 480 ? 48 : 72);
        if (searching && !none && !find.isEmpty()) title.buttons = new Item.Button[] {new Item.Button(0, m.look.text, m.core.say("Välj alla"), m.core.say("Välj alla"))};
        if (none && searching) {
            now.add(new Item(Item.TEXT, NOTHING, m.core.say("Inget hittades")));
            Item web = new Item(Item.LINE, SEARCH, m.core.say("Sök med %1", m.tab.getOrDefault("engine", "")));
            web.second = find;
            web.icon = R.drawable.i_search;
            web.iconColor = m.look.muted;
            now.add(web);
        } else if (none && secret) {
            now.clear();
            now.add(empty());
        }
        items = now;
        folder = new long[now.size()];
        band = new boolean[now.size()];
        shut = new boolean[now.size()];
        for (int i = 0; i < now.size(); i++) {
            Item it = now.get(i);
            if (it.kind == Item.BAND) folder[i] = it.id - FOLDER;
            else if (it.id > 0 && it.row.length > 4) folder[i] = number(it.row[4]);
            band[i] = it.kind == Item.BAND;
            shut[i] = it.kind == Item.BAND && it.row[4].equals("1");
        }
        rows.show(now, animate);
        if (!searching) come(animate && !choosing && !rows.touched());
    }

    private Set<Long> known = Set.of();

    /** Tabs that have come back are shown when none of them is on the screen. One in a folded folder is where its band is. */
    private void come(boolean show) {
        Set<Long> old = known;
        known = new HashSet<>(shownTabs());
        if (!show || old.isEmpty()) return;
        int first = -1;
        for (String[] p : all) {
            if (!p[0].equals("tab") || old.contains(number(p[1]))) continue;
            int i = place(number(p[1]));
            if (i < 0) i = place(FOLDER + number(p[4]));
            if (rows.sees(i)) return;
            if (first < 0) first = i;
        }
        if (first >= 0) rows.hold(first, .5f);
    }

    private Item empty() {
        Item i = new Item(Item.EMPTY, NOTHING, m.core.say("Inga privata flikar"));
        i.second = m.core.say("Sidor, kakor och historik från de här flikarna raderas när du stänger dem. Ditt nätverk och webbplatserna kan fortfarande se dig.");
        i.icon = R.drawable.i_private;
        i.tall = Item.REST;
        i.buttons = new Item.Button[] {new Item.Button(0, 0, m.core.say("Ny privat flik"), m.core.say("Ny privat flik"))};
        return i;
    }

    private Item folder(String[] p) {
        Look k = m.look;
        long id = number(p[1]);
        Item i = new Item(Item.BAND, FOLDER + id, p[2]);
        i.row = p.clone();
        boolean folded = p[4].equals("1") && !searching || id == carried;
        i.row[4] = folded ? "1" : "0";
        int color = Main.number(p[3]);
        i.solid = k.folder(color, false);
        i.tint = k.folder(color, true);
        i.number = Main.number(p[5]);
        i.lifts = !searching;
        Item.Button turn = new Item.Button(folded ? R.drawable.i_right : R.drawable.i_down, k.muted, m.core.say(folded ? "Fäll ut" : "Fäll ihop"));
        if (folded) {
            i.hosts = p.length > 6 ? List.of(p).subList(6, Math.min(11, p.length)).toArray(new String[0]) : new String[] {""};
            i.buttons = new Item.Button[] {turn};
        } else {
            Item.Button more = new Item.Button(R.drawable.i_more, k.muted, m.core.say("Alternativ för %1", p[2]));
            i.buttons = searching ? new Item.Button[0] : choosing ? new Item.Button[] {turn} : new Item.Button[] {more, turn};
        }
        return i;
    }

    private Item tab(String[] p, boolean shown, Item under, int rail) {
        Look k = m.look;
        Item i = new Item(Item.LINE, number(p[1]), p[2]);
        String signs = p[5];
        i.row = p;
        i.second = p[3];
        if (p[3].isEmpty()) {
            i.icon = R.drawable.i_plus;
            i.iconColor = k.muted;
        } else {
            i.host = p[3];
        }
        i.current = i.strong = shown;
        i.rail = rail;
        i.band = under == null ? 0 : under.id;
        i.choosing = choosing;
        i.picked = choosing && picked.contains(i.id);
        i.swipes = !choosing;
        i.lifts = !searching;
        i.loaded = signs.contains("l");
        String word = signs.contains("d") ? m.core.say("Laddar ned") : signs.contains("u") ? m.core.say("Osparad text") : signs.contains("e") ? m.core.say("Öppnades inte") : "";
        if (!word.isEmpty()) i.word = p[3].isEmpty() ? word : " · " + word;
        if (!signs.contains("d") && signs.contains("u")) {
            i.mark = R.drawable.i_edit;
            i.markColor = k.accent;
        } else if (!signs.contains("d") && signs.contains("e")) {
            i.mark = R.drawable.i_warn;
            i.markColor = k.warn;
        }
        if (choosing) return i;
        Item.Button close = new Item.Button(R.drawable.i_close, k.muted, m.core.say("Stäng %1", p[2]));
        boolean quiet = signs.contains("m");
        i.buttons = !quiet && !signs.contains("s") ? new Item.Button[] {close} : new Item.Button[] {
                new Item.Button(quiet ? R.drawable.i_muted : R.drawable.i_sound, k.accent, m.core.say(quiet ? "Slå på ljudet" : "Stäng av ljudet")), close};
        return i;
    }

    private int current() {
        for (int i = 0; i < items.size(); i++) if (items.get(i).current) return i;
        return -1;
    }

    private int place(long id) {
        for (int i = 0; i < items.size(); i++) if (items.get(i).id == id) return i;
        return -1;
    }

    /** The folder at the upper edge has an outline in the row of folders. */
    private void watch() {
        Item i = rows.first();
        long now = i == null ? 0 : i.kind == Item.BAND ? i.id - FOLDER : i.band == 0 ? 0 : i.band - FOLDER;
        if (now == at) return;
        at = now;
        m.root.strip.at(at);
    }

    // --------------------------------------------------------------- Taps

    @Override public void tap(Item i, int button) {
        if (i.id == HEADING) {
            pick(shownTabs());
        } else if (i.id == NOTHING) {
            m.lists.newTab(true);
        } else if (i.id == SEARCH) {
            web(find);
        } else if (i.kind == Item.BAND) {
            long id = i.id - FOLDER;
            if (button == 1 && i.buttons.length == 2) options(m, id);
            else if (button == 0 && choosing) toggle(inside(id));
            else if (!searching) fold(id, i.row[4].equals("0"));
        } else if (button == 0) {
            if (choosing) toggle(List.of(i.id));
            else open(i.id);
        } else if (button == i.buttons.length) {
            close(List.of(i.id));
        } else {
            m.core.turn(Core.line("mute", i.id, i.row[5].contains("m") ? 0 : 1));
        }
    }

    @Override public void hold(Item i) {
        if (i.kind == Item.BAND) {
            if (!choosing) options(m, i.id - FOLDER);
        } else if (i.kind == Item.LINE && i.id > 0) {
            if (choosing) toggle(List.of(i.id));
            else pick(List.of(i.id));
        }
    }

    @Override public void swiped(Item i) {
        if (i.id > 0) close(List.of(i.id));
    }

    /** The order `show` comes first: while the list is open no page is loaded, so only the right one is. */
    private void open(long id) {
        m.core.turn(Core.line("show", id));
        m.root.screen(null);
    }

    private void fold(long id, boolean on) {
        m.core.turn(Core.line("folder", "fold", id, on ? 1 : 0));
    }

    private void close(List<Long> ids) {
        if (ids.isEmpty()) return;
        if (!secret || ids.size() == 1) {
            shut(ids);
            return;
        }
        String text = m.core.say("Vill du stänga %1 privata flikar? De går inte att öppna igen.", ids.size());
        new Sheet(m, text).title(text).ask(m.core.say("Avbryt"), m.core.say("Stäng"), true, yes -> {
            if (yes) shut(ids);
        }).show();
    }

    private void shut(List<Long> ids) {
        boolean last = !secret && ids.size() >= number(m.tab.get("count")) && !Main.is(m.tab, "private");
        m.core.turn(Core.line("close", list(ids)));
        if (choosing) {
            picked.removeAll(ids);
            if (picked.isEmpty()) unpick();
            else dock();
        }
        if (last) m.root.screen(null);
    }

    private static String list(List<Long> ids) {
        StringBuilder out = new StringBuilder();
        for (long id : ids) out.append(out.length() == 0 ? "" : " ").append(id);
        return out.toString();
    }

    private String links(List<Long> ids) {
        return m.core.text("links", list(ids));
    }

    // --------------------------------------------------------------- Several at once

    /** All tabs that match, in their order, also those in folded folders. */
    private List<Long> shownTabs() {
        List<Long> out = new ArrayList<>();
        for (String[] p : all) if (p[0].equals("tab")) out.add(number(p[1]));
        return out;
    }

    private List<Long> inside(long folder) {
        List<Long> out = new ArrayList<>();
        for (String[] p : all) if (p[0].equals("tab") && number(p[4]) == folder) out.add(number(p[1]));
        return out;
    }

    /** The chosen ones in the order of the list and not in the order they were tapped. */
    private List<Long> picks() {
        List<Long> out = new ArrayList<>();
        for (String[] p : m.core.rows("tabs", secret ? 1 : 0, "")) if (p[0].equals("tab") && picked.contains(number(p[1]))) out.add(number(p[1]));
        return out;
    }

    void pick(List<Long> ids) {
        if (searching) m.root.keyboard(rows, false);
        choosing = true;
        picked.addAll(ids);
        chosen();
    }

    private void toggle(List<Long> ids) {
        if (picked.containsAll(ids)) picked.removeAll(ids);
        else picked.addAll(ids);
        if (picked.isEmpty()) unpick();
        else chosen();
    }

    private void chosen() {
        build(true);
        dock();
    }

    private void unpick() {
        choosing = false;
        picked.clear();
        chosen();
    }

    private void more() {
        List<Long> ids = picks();
        int n = ids.size();
        Sheet s = new Sheet(m, m.core.say("%1 valda", n)).title(m.core.say("%1 valda", n));
        if (n > 0 && m.look.step == 2) {
            // The toolbar has no room for these when the text is this large.
            s.danger(R.drawable.i_close, m.core.say("Stäng %1", n), () -> close(ids));
            s.row(R.drawable.i_share, m.core.say("Dela länkar"), null, () -> Clip.share(m, links(ids)));
        }
        if (n == 1) one(s, ids.get(0));
        if (n > 1) {
            s.row(R.drawable.i_copy, m.core.say("Kopiera länkar"), null, () -> done(() -> Clip.copy(m, links(ids), n)));
            s.row(R.drawable.i_free, m.core.say("Frigör minnet"), null, () -> done(() -> m.core.turn(Core.line("free", list(ids)))));
            s.row(R.drawable.i_star, m.core.say("Spara som favoriter"), null, () -> done(() -> m.core.turn(Core.line("mark", list(ids)))));
        }
        s.line();
        if (n > 1) s.row(R.drawable.i_check, m.core.say("Välj alla däremellan"), null, () -> pick(between()));
        s.row(R.drawable.i_check, m.core.say("Välj alla"), null, () -> pick(shownTabs()));
        s.show();
    }

    /** Does something with the chosen ones and is finished with them. */
    private void done(Runnable r) {
        unpick();
        r.run();
    }

    private void one(Sheet s, long id) {
        Map<String, String> t = m.core.card("tab", id);
        boolean quiet = Main.is(t, "muted");
        List<Long> others = shownTabs();
        others.remove(id);
        if (!others.isEmpty() && !searching) s.danger(R.drawable.i_close, m.core.say("Stäng alla andra"), () -> done(() -> close(others)));
        s.row(R.drawable.i_copy, m.core.say("Duplicera"), null, () -> done(() -> m.core.turn(Core.line("duplicate", id))));
        if (!t.getOrDefault("url", "").isEmpty()) s.row(R.drawable.i_copy, m.core.say("Kopiera länk"), null, () -> done(() -> Clip.copy(m, t.get("url"), 1)));
        s.row(quiet ? R.drawable.i_sound : R.drawable.i_muted, m.core.say(quiet ? "Slå på ljudet" : "Stäng av ljudet"), null, () -> done(() -> m.core.turn(Core.line("mute", id, quiet ? 0 : 1))));
        s.toggle(R.drawable.i_keep, m.core.say("Håll alltid laddad"), null, Main.is(t, "keep"), on -> m.core.turn(Core.line("keep", id, on ? 1 : 0)));
        s.row(R.drawable.i_free, m.core.say("Frigör minnet"), null, () -> done(() -> m.core.turn(Core.line("free", id))));
        long in = number(t.get("folder"));
        if (in != 0) s.row(R.drawable.i_outside, m.core.say("Ta ut ur mappen"), null, () -> done(() -> m.core.turn(Core.line("move", id, behind(in), 0))));
        s.row(R.drawable.i_up, m.core.say("Flytta upp"), null, () -> nudge(id, -1));
        s.row(R.drawable.i_down, m.core.say("Flytta ned"), null, () -> nudge(id, 1));
        if (!t.getOrDefault("url", "").isEmpty()) s.row(R.drawable.i_star, m.core.say("Spara som favoriter"), null, () -> done(() -> m.core.turn(Core.line("mark", id))));
    }

    /** It stays chosen, so that it can be moved further. */
    private void nudge(long id, int by) {
        m.core.turn(Core.line("nudge", id, by));
        rows.reveal(place(id));
    }

    private List<Long> between() {
        List<Long> tabs = shownTabs();
        int from = tabs.size(), to = -1;
        for (int i = 0; i < tabs.size(); i++) if (picked.contains(tabs.get(i))) {
            from = Math.min(from, i);
            to = i;
        }
        return to < 0 ? List.of() : tabs.subList(from, to + 1);
    }

    /** The first tab after a folder, 0 when it is the last. */
    private long behind(long folder) {
        boolean past = false;
        for (String[] p : m.core.rows("tabs", secret ? 1 : 0, "")) {
            if (!p[0].equals("tab")) continue;
            if (number(p[4]) == folder) past = true;
            else if (past) return number(p[1]);
        }
        return 0;
    }

    // --------------------------------------------------------------- Search

    private void search() {
        searching = true;
        find = "";
        dock();
    }

    @Override public void typed(String text) {
        find = text;
        rows.later(() -> {
            build(false);
            rows.hold(items.size() - 1, 1);
        });
    }

    /** The match nearest the field, or the web when there is none. */
    @Override public void go(String text) {
        find = text;
        build(false);
        List<Long> tabs = shownTabs();
        if (text.trim().isEmpty()) back();
        else if (tabs.isEmpty()) web(text);
        else if (tabs.size() == 1) open(tabs.get(0));
        else m.root.keyboard(rows, false);
    }

    private void web(String text) {
        if (secret && !Main.is(m.tab, "private")) {
            m.core.turn(Core.line("new", 1));
            m.core.turn(Core.line("go", m.tab.get("id"), text));
        } else {
            m.core.turn(Core.line("open", text, "front", m.tab.get("id")));
        }
        m.root.screen(null);
    }

    /** With something in the field the matches are still to be read. */
    @Override void keyboardClosed() {
        if (searching && !choosing && find.isEmpty()) back();
    }

    // --------------------------------------------------------------- Dragging

    @Override public void lifted(Item i) {
        if (i.kind != Item.BAND) return;
        carried = i.id - FOLDER;
        build(true);
    }

    @Override public void landed(Item i) {
        if (i.kind != Item.BAND) return;
        carried = 0;
        build(true);
    }

    @Override public boolean fits(Item i, int below) {
        return below > 0 && (i.kind != Item.BAND || Lay.loose(folder, band, below));
    }

    @Override public boolean takes(Item i, Item onto) {
        return i.kind == Item.LINE && onto.kind == Item.BAND && onto.row[4].equals("1") && number(i.row[4]) != onto.id - FOLDER;
    }

    @Override public void waits(Item i, Item onto) {
        fold(onto.id - FOLDER, false);
    }

    @Override public int into(Item i, int above, int below, boolean low) {
        long f = i.kind == Item.BAND ? 0 : Lay.folder(folder, band, shut, above, below, low);
        if (f == 0) return 0;
        int b = place(FOLDER + f);
        return b < 0 ? 0 : items.get(b).solid;
    }

    @Override public void dropped(Item i, int above, int below, boolean low, Item onto) {
        List<Long> ids = choosing && picked.contains(i.id) ? picks() : List.of(i.id);
        if (i.kind == Item.BAND) {
            m.core.turn(Core.line("folder", "move", i.id - FOLDER, from(below, List.of())));
        } else if (onto != null) {
            m.core.turn(Core.line("move", list(ids), 0, onto.id - FOLDER));
        } else {
            long f = Lay.folder(folder, band, shut, above, below, low);
            boolean same = below < items.size() && !band[below] && folder[below] == f;
            m.core.turn(Core.line("move", list(ids), f == 0 || same ? from(below, ids) : 0, f));
        }
    }

    /** The first tab from this row on that is not one of those that move, 0 for the end. */
    private long from(int row, List<Long> moving) {
        if (row >= items.size()) return 0;
        Item i = items.get(row);
        boolean past = false;
        for (String[] p : all) {
            past |= i.kind == Item.BAND ? p[0].equals("folder") && number(p[1]) == i.id - FOLDER : p[0].equals("tab") && number(p[1]) == i.id;
            if (past && p[0].equals("tab") && !moving.contains(number(p[1]))) return number(p[1]);
        }
        return 0;
    }

    // --------------------------------------------------------------- For a screen reader

    @Override public String name(Item i) {
        if (i.kind == Item.BAND) return i.title + ", " + (i.number == 1 ? m.core.say("Mapp, 1 flik") : m.core.say("Mapp, %1 flikar", i.number));
        if (i.kind != Item.LINE || i.id <= 0) return Owner.super.name(i);
        String name = i.second.isEmpty() ? i.title : i.title + ", " + i.second;
        int b = i.rail == 0 ? -1 : place(FOLDER + number(i.row[4]));
        return b < 0 ? name : name + ", " + m.core.say("I mappen %1", items.get(b).title);
    }

    @Override public String state(Item i) {
        if (i.kind == Item.BAND) {
            boolean folded = i.row[4].equals("1");
            return m.core.say(folded ? "Ihopfälld" : "Utfälld");
        }
        if (i.kind != Item.LINE || i.id <= 0) return null;
        String signs = i.row[5];
        List<String> out = new ArrayList<>();
        if (signs.contains("c")) out.add(m.core.say("Visas nu"));
        if (signs.contains("l")) out.add(m.core.say("I minnet"));
        if (signs.contains("m")) out.add(m.core.say("Ljudet är av"));
        else if (signs.contains("s")) out.add(m.core.say("Spelar ljud"));
        if (signs.contains("d")) out.add(m.core.say("Laddar ned"));
        if (signs.contains("u")) out.add(m.core.say("Osparad text"));
        if (signs.contains("e")) out.add(m.core.say("Öppnades inte"));
        return out.isEmpty() ? null : String.join(", ", out);
    }

    @Override public Map<String, Runnable> extras(Item i) {
        Map<String, Runnable> out = new LinkedHashMap<>();
        if (i.kind == Item.BAND) {
            long id = i.id - FOLDER;
            boolean folded = i.row[4].equals("1");
            if (!searching) out.put(m.core.say(folded ? "Fäll ut" : "Fäll ihop"), () -> fold(id, !folded));
            out.put(m.core.say("Alternativ för %1", i.title), () -> options(m, id));
            if (!searching) {
                out.put(m.core.say("Flytta upp"), () -> step(id, -1));
                out.put(m.core.say("Flytta ned"), () -> step(id, 1));
            }
        } else if (i.kind == Item.LINE && i.id > 0) {
            String signs = i.row[5];
            boolean quiet = signs.contains("m");
            out.put(m.core.say("Stäng"), () -> close(List.of(i.id)));
            if (!choosing) out.put(m.core.say("Välj"), () -> pick(List.of(i.id)));
            if (!searching) {
                out.put(m.core.say("Flytta upp"), () -> nudge(i.id, -1));
                out.put(m.core.say("Flytta ned"), () -> nudge(i.id, 1));
            }
            if (!secret) out.put(m.core.say("Flytta till mapp"), () -> folders(i.id));
            if (quiet || signs.contains("s")) out.put(m.core.say(quiet ? "Slå på ljudet" : "Stäng av ljudet"), () -> m.core.turn(Core.line("mute", i.id, quiet ? 0 : 1)));
        }
        return out;
    }

    /** Moves a folder past what stands before or after it. */
    private void step(long id, int by) {
        // A loose tab is a place of its own, and a folder is one with all its tabs.
        List<long[]> places = new ArrayList<>();
        for (String[] p : all) if (p[0].equals("tab")) {
            long f = number(p[4]);
            if (f == 0 || places.isEmpty() || places.get(places.size() - 1)[0] != f) places.add(new long[] {f, number(p[1])});
        }
        for (int i = 0; i < places.size(); i++) if (places.get(i)[0] == id) {
            int before = by < 0 ? i - 1 : i + 2;
            if (before < 0 || by > 0 && i + 1 == places.size()) return;
            m.core.turn(Core.line("folder", "move", id, before < places.size() ? places.get(before)[1] : 0));
            rows.reveal(place(FOLDER + id));
            return;
        }
    }

    private void folders(long tab) {
        Sheet s = new Sheet(m, m.core.say("Flytta till mapp")).title(m.core.say("Flytta till mapp"));
        s.row(R.drawable.i_folder_new, m.core.say("Ny mapp"), null, () -> m.core.turn(Core.line("folder", "new", tab)));
        long in = number(m.core.card("tab", tab).get("folder"));
        if (in != 0) s.row(R.drawable.i_outside, m.core.say("Ingen mapp"), null, () -> m.core.turn(Core.line("move", tab, behind(in), 0)));
        for (String[] p : m.core.rows("tabs", 0, "")) if (p[0].equals("folder") && number(p[1]) != in)
            s.row(R.drawable.i_folder, p[2], null, () -> m.core.turn(Core.line("move", tab, 0, p[1])));
        s.show();
    }

    // --------------------------------------------------------------- The row of folders

    @Override public void folder(long id) {
        fold(id, false);
        rows.hold(place(FOLDER + id), 0);
    }

    @Override public void options(long id) {
        options(m, id);
    }

    @Override public void side() {
        choosing = searching = false;
        picked.clear();
        secret = !secret;
        build(false);
        rows.setAccessibilityPaneTitle(name());
        int i = current();
        rows.hold(i < 0 ? items.size() - 1 : i, i < 0 ? 1 : .62f);
        m.draw("bar");
    }

    @Override public void newFolder() {
        m.core.turn(Core.line("folder", "new"));
    }

    @Override public boolean filed() {
        for (String[] p : all) if (p[0].equals("tab") && !p[4].equals("0") && picked.contains(number(p[1]))) return true;
        return false;
    }

    @Override public void moveTo(long id) {
        List<Long> ids = picks();
        if (ids.isEmpty()) return;
        done(() -> {
            if (id == -1) m.core.turn(Core.line("folder", "new", list(ids)));
            else m.core.turn(Core.line("move", list(ids), id == 0 ? after(ids) : 0, id));
        });
    }

    /** Out of a folder means to the place right after it. */
    private long after(List<Long> ids) {
        long in = number(m.core.card("tab", ids.get(ids.size() - 1)).get("folder"));
        return in == 0 ? 0 : behind(in);
    }

    /** The folder that a new tab goes into: that of the tab on show, when it is not folded. */
    long unfolded() {
        int i = current();
        return i < 0 || items.get(i).band == 0 || shut[place(items.get(i).band)] ? 0 : items.get(i).band - FOLDER;
    }

    // --------------------------------------------------------------- Menu

    @Override boolean menu(Sheet s) {
        List<Long> tabs = shownTabs();
        if (secret) {
            if (!tabs.isEmpty()) {
                s.danger(R.drawable.i_close, m.core.say("Stäng alla privata flikar"), () -> close(tabs));
                s.row(R.drawable.i_check, m.core.say("Välj flikar"), null, () -> pick(List.of()));
            }
            s.row(R.drawable.i_plus, m.core.say("Ny privat flik"), null, () -> m.lists.newTab(true));
            return true;
        }
        boolean open = false, any = false;
        for (String[] p : all) if (p[0].equals("folder")) {
            any = true;
            open |= p[4].equals("0");
        }
        boolean unfolded = open;
        int closed = Main.number(m.tab.get("closed"));
        s.danger(R.drawable.i_close, m.core.say("Stäng alla flikar"), () -> close(tabs));
        s.row(R.drawable.i_free, m.core.say("Frigör minne nu"), null, () -> m.core.turn("free"));
        if (any) s.row(open ? R.drawable.i_right : R.drawable.i_down, m.core.say(open ? "Fäll ihop alla mappar" : "Fäll ut alla mappar"), null,
                () -> m.core.turn(Core.line("folder", "fold", "all", unfolded ? 1 : 0)));
        s.row(R.drawable.i_folder_new, m.core.say("Ny mapp"), null, this::newFolder);
        s.row(R.drawable.i_check, m.core.say("Välj flikar"), null, () -> pick(List.of()));
        if (closed > 0) s.row(R.drawable.i_undo, closed == 1 ? m.core.say("Öppna stängd flik igen") : m.core.say("Öppna %1 stängda flikar igen", closed), null, () -> m.core.turn("reopen"));
        return true;
    }

    /** The sheet of a folder. */
    static void options(Main m, long id) {
        options(m, id, false);
    }

    /** `fresh`: it has just been made, so its name is chosen and the keyboard is up. */
    static void options(Main m, long id, boolean fresh) {
        String[] f = null;
        List<Long> tabs = new ArrayList<>();
        for (String[] p : m.core.rows("tabs", 0, "")) {
            if (p[0].equals("folder") && number(p[1]) == id) f = p;
            if (p[0].equals("tab") && number(p[4]) == id) tabs.add(number(p[1]));
        }
        if (f == null) return;
        int n = tabs.size();
        Sheet s = new Sheet(m, m.core.say("Alternativ för %1", f[2]));
        s.danger(R.drawable.i_close, m.core.say("Stäng alla flikar i mappen"), () -> m.core.turn(Core.line("folder", "close", id)));
        s.row(R.drawable.i_outside, m.core.say("Lös upp mappen"), null, () -> m.core.turn(Core.line("folder", "dissolve", id)));
        s.row(R.drawable.i_free, m.core.say("Frigör minnet"), null, () -> m.core.turn(Core.line("folder", "free", id)));
        if (m.root.screen() instanceof Tabs t && n > 1) s.row(R.drawable.i_check, m.core.say("Välj alla %1 flikar", n), null, () -> t.pick(tabs));
        s.row(R.drawable.i_plus, m.core.say("Ny flik i mappen"), null, () -> m.lists.newTab(false, id));
        s.add(new Hues(m, Main.number(f[3]), c -> m.core.turn(Core.line("folder", "color", id, c))));
        EditText name = m.look.field(m.core.say("Mappens namn"), f[2]);
        name.setImeOptions(EditorInfo.IME_ACTION_DONE | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
        name.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        name.setText(f[2]);
        name.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int n, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int n) {}
            @Override public void afterTextChanged(Editable e) {
                m.core.turn(Core.line("folder", "name", id, e));
            }
        });
        name.setOnEditorActionListener((v, action, e) -> {
            s.close();
            return true;
        });
        LinearLayout box = new LinearLayout(m);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        box.addView(name, p);
        s.add(box);
        s.closed(() -> m.root.keyboard(name, false));
        s.show();
        if (!fresh) return;
        name.selectAll();
        m.root.keyboard(name, true);
    }
}
