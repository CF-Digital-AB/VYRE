package se.cfdigital.vyre;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.TextPaint;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

/** The sheet of the menu button, that of a held address, and the card of a held tabs button. */
final class Menu {
    private final Main m;
    private final Sheet sheet;

    private Menu(Main m) {
        this.m = m;
        sheet = new Sheet(m, m.core.say("Meny"));
    }

    /** The menu of the page, or the one of the screen that is open. */
    static void open(Main m) {
        Menu u = new Menu(m);
        if (m.root.screen() == null || !m.root.screen().menu(u.sheet)) u.page();
        u.sheet.show();
    }

    /** Hold on the tabs button. `held`: the finger is still down and may slide to a row. */
    static void quick(Main m, boolean held) {
        if (m.root.sheet() != null) return;
        m.look.feel(m.root, Look.HELD);
        m.root.quick(new Quick(m, held));
    }

    /** Hold on the address. */
    static void address(Main m) {
        String url = m.tab.getOrDefault("url", ""), id = m.tab.get("id");
        boolean link = Clip.hasLink(m);
        if (url.isEmpty() && !link) return;
        Sheet s = new Sheet(m, m.core.say("Adress"));
        if (!url.isEmpty()) s.text(url.length() > 1000 ? Names.cut(url, 1000) + "…" : url);
        if (link) s.row(R.drawable.i_paste, m.core.say("Öppna länken du kopierade"), null, () -> m.core.turn(Core.line("go", id, Clip.text(m))));
        if (!url.isEmpty()) {
            s.row(R.drawable.i_share, m.core.say("Dela"), null, () -> Clip.share(m, url));
            s.row(R.drawable.i_copy, m.core.say("Kopiera adress"), null, () -> Clip.copy(m, url, 1));
        }
        s.show();
    }

    // --------------------------------------------------------------- The page's

    private void page() {
        Map<String, String> t = m.tab;
        String id = t.get("id"), state = t.getOrDefault("state", "start"), url = t.getOrDefault("url", "");
        boolean site = !url.isEmpty(), page = m.pages.front() != null && (state.equals("safe") || state.equals("plain"));
        boolean marked = Main.is(t, "marked");
        sheet.wide(480, 640);
        memory(t);
        sheet.line();

        Cells grid = new Cells();
        grid.add(cell(R.drawable.i_settings, m.core.say("Inställningar"), true, null, () -> m.lists.open("setup")));
        grid.add(cell(R.drawable.i_download, m.core.say("Nedladdningar"), true, null, () -> m.lists.open("loads")));
        grid.add(cell(R.drawable.i_history, m.core.say("Historik"), true, null, () -> m.lists.open("past")));
        grid.add(cell(R.drawable.i_star, m.core.say("Favoriter"), true, null, () -> m.lists.open("marks")));
        grid.add(cell(R.drawable.i_print, m.core.say("Skriv ut"), page, null, () -> m.pages.print()));
        grid.add(cell(R.drawable.i_game, m.core.say("Spelläge"), page, Main.is(t, "game"), () -> m.core.turn(Core.line("game", id, 1))));
        boolean desktop = Main.is(t, "desktop");
        grid.add(cell(R.drawable.i_desktop, m.core.say("Datorversion av sidan"), site || page, desktop, () -> m.core.turn(Core.line("desktop", id, desktop ? 0 : 1))));
        Line secret = cell(R.drawable.i_private, m.core.say("Ny privat flik"), true, null, () -> m.lists.newTab(true));
        // It says why when it is touched, so it is not dead, only faint.
        if (!m.pages.canBePrivate()) secret.setAlpha(.38f);
        grid.add(secret);
        sheet.bare(grid);

        List<View> tiles = new ArrayList<>();
        tiles.add(new Tile(R.drawable.i_forward, m.core.say("Framåt"), Main.is(t, "forward"), () -> m.core.turn(Core.line("forward", id))));
        tiles.add(new Tile(R.drawable.i_find, m.core.say("Hitta"), page, () -> m.root.screen(new Find(m))));
        Tile save = new Tile(marked ? R.drawable.i_star_on : R.drawable.i_star, m.core.say(marked ? "Sparad" : "Spara"), site, () -> m.core.turn(Core.line("mark", id)));
        if (marked) save.color = m.look.star;
        tiles.add(save);
        tiles.add(new Tile(R.drawable.i_share, m.core.say("Dela"), site, () -> Clip.share(m, url)));
        tiles.add(new Tile(R.drawable.i_reload, m.core.say("Ladda om"), site || page, () -> m.core.turn(Core.line("reload", id))));
        if (m.look.left) Collections.reverse(tiles);
        LinearLayout row = new LinearLayout(m);
        row.setBackground(m.look.shape(m.look.field, 14));
        for (View v : tiles) row.addView(v, new LinearLayout.LayoutParams(0, m.look.dp(m.look.step > 0 ? 80 : 72), 1));
        LinearLayout holder = new LinearLayout(m);
        holder.setPadding(m.look.dp(12), m.look.dp(8), m.look.dp(12), 0);
        holder.addView(row, new LinearLayout.LayoutParams(-1, -2));
        sheet.bare(holder);
    }

    /** How many tabs are loaded, and a button that frees the others. */
    private void memory(Map<String, String> t) {
        LinearLayout row = new LinearLayout(m);
        row.setGravity(Gravity.CENTER_VERTICAL);
        boolean large = m.look.step > 0;
        row.setOrientation(large ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        row.setPadding(m.look.dp(20), 0, m.look.dp(12), 0);
        row.setMinimumHeight(m.look.dp(60));
        TextView text = m.look.label(Look.ROW, m.look.text, t.containsKey("loaded") ? m.core.say("%1 av %2 flikar är laddade", t.get("loaded"), t.getOrDefault("count", "")) : "");
        TextView free = m.look.button(m.core.say("Frigör minne nu"), m.look.field, m.look.text);
        free.setMinHeight(m.look.dp(48));
        free.setOnClickListener(v -> {
            sheet.close();
            m.core.turn("free");
        });
        View[] both = m.look.left && !large ? new View[] {free, text} : new View[] {text, free};
        for (View v : both) {
            LinearLayout.LayoutParams p = v == text && !large ? new LinearLayout.LayoutParams(0, -2, 1) : new LinearLayout.LayoutParams(-2, -2);
            if (large) p.setMargins(0, m.look.dp(4), 0, m.look.dp(4));
            else if (v == text) p.setMargins(m.look.dp(m.look.left ? 16 : 0), 0, m.look.dp(m.look.left ? 0 : 12), 0);
            row.addView(v, p);
        }
        if (m.look.left && !large) row.setPadding(m.look.dp(12), 0, m.look.dp(20), 0);
        sheet.bare(row);
    }

    /** `on` is null for what is not a switch. */
    private Line cell(int icon, String name, boolean able, Boolean on, Runnable run) {
        Line v = new Line(m, name, null).icon(icon, m.look.text).begin(12, 46);
        v.setPadding(v.getPaddingLeft(), v.getPaddingTop(), m.look.dp(4), v.getPaddingBottom());
        if (on != null && on) v.end(sheet.new Mark(R.drawable.i_check, m.look.accent), m.look.dp(24), 8);
        v.act(() -> {
            sheet.close();
            run.run();
        });
        v.setBackground(m.look.touch(0, 12, 0, 2));
        if (on != null) Spoken.as(v, "android.widget.Switch").checked(on);
        v.setEnabled(able);
        v.setAlpha(able ? 1 : .38f);
        return v;
    }

    /**
     * The grid between the two: four beside each other in a window that is low and wide, otherwise two,
     * and half as many with large text. Never so many that a word has to be broken.
     */
    @android.annotation.SuppressLint("ViewConstructor")
    private final class Cells extends ViewGroup {
        private int columns;

        Cells() {
            super(Menu.this.m);
            setPadding(m.look.dp(8), 0, m.look.dp(8), 0);
        }

        void add(Line v) {
            addView(v);
        }

        private float longest() {
            float most = 0;
            for (int i = 0; i < getChildCount(); i++) {
                Line v = (Line) getChildAt(i);
                // A mark after the words.
                float beside = v.getPaddingLeft() + v.getPaddingRight() + (v.getChildCount() > 1 ? v.getChildAt(1).getLayoutParams().width : 0);
                // Not by spaces: Chinese has none, and may be broken anywhere.
                String s = v.text.getText().toString();
                BreakIterator parts = BreakIterator.getLineInstance();
                parts.setText(s);
                for (int from = 0, to = parts.next(); to >= 0; from = to, to = parts.next())
                    most = Math.max(most, beside + (float) Math.ceil(v.text.getPaint().measureText(s.substring(from, to).trim())));
            }
            return most;
        }

        @Override protected void onMeasure(int ws, int hs) {
            int w = MeasureSpec.getSize(ws), inside = w - getPaddingLeft() - getPaddingRight(), all = 0;
            columns = m.root.at.low && inside >= m.look.dp(540) ? 4 : 2;
            if (m.look.step > 0) columns /= 2;
            while (columns > 1 && longest() > inside / columns) columns /= 2;
            for (int i = 0; i < getChildCount(); i += columns) {
                int high = 0, wide = MeasureSpec.makeMeasureSpec(inside / columns, MeasureSpec.EXACTLY);
                for (int j = i; j < Math.min(i + columns, getChildCount()); j++) {
                    getChildAt(j).measure(wide, MeasureSpec.UNSPECIFIED);
                    high = Math.max(high, getChildAt(j).getMeasuredHeight());
                }
                for (int j = i; j < Math.min(i + columns, getChildCount()); j++) getChildAt(j).measure(wide, MeasureSpec.makeMeasureSpec(high, MeasureSpec.EXACTLY));
                all += high;
            }
            setMeasuredDimension(w, all);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int y = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                int n = i % columns, x = getPaddingLeft() + (m.look.left ? columns - 1 - n : n) * v.getMeasuredWidth();
                v.layout(x, y, x + v.getMeasuredWidth(), y + v.getMeasuredHeight());
                if (n == columns - 1) y += v.getMeasuredHeight();
            }
        }
    }

    /** One of the five that are used most: an icon over a word. */
    @android.annotation.SuppressLint("ViewConstructor")
    private final class Tile extends View {
        int color = m.look.text;
        private final int icon;
        private final String name;

        Tile(int icon, String name, boolean able, Runnable run) {
            super(Menu.this.m);
            this.icon = icon;
            this.name = name;
            setContentDescription(name);
            setBackground(m.look.touch(0, 14, 0, 0));
            setDefaultFocusHighlightEnabled(false);
            setOnClickListener(v -> {
                sheet.close();
                run.run();
            });
            Spoken.as(this, "android.widget.Button");
            setEnabled(able);
            setAlpha(able ? 1 : .38f);
        }

        @Override protected void onDraw(Canvas c) {
            TextPaint p = new TextPaint(m.look.pen(Look.LABEL, m.look.muted));
            p.setTextSize(m.look.barSp(12));
            // A long word in large text gets as large as there is room for.
            float room = getWidth() - m.look.dp(4), wide = p.measureText(name);
            if (wide > room) p.setTextSize(p.getTextSize() * room / wide);
            p.setTextAlign(Paint.Align.CENTER);
            float size = m.look.dp(24), high = size + m.look.dp(6) + p.descent() - p.ascent(), y = (getHeight() - high) / 2;
            m.look.icon(c, icon, (getWidth() - size) / 2, y, size, color);
            c.drawText(name, getWidth() / 2f, y + size + m.look.dp(6) - p.ascent(), p);
        }
    }
}
