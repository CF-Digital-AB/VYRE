package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.View;
import android.view.ViewGroup;
import java.util.List;

/** Favourites as pictures with a name under each. The first ones stand lowest, so that none moves when one more is added. */
@SuppressLint("ViewConstructor")
final class Grid extends ViewGroup {
    /** Opens an address in the tab on show. */
    interface Go {
        void to(String url);
    }

    private final Main m;
    private final Go go;
    private List<String[]> marks = List.of();
    private int color, columns = 4, most = 8;

    Grid(Main m, Go go) {
        super(m);
        this.m = m;
        this.go = go;
    }

    /** How many fit beside each other, which large text makes fewer. On its side a phone only has room for one row, and half a window is not as wide. */
    static int columns(Look k, boolean one, int width) {
        int few = 4 - k.step, each = k.dp(k.step == 0 ? 76 : k.step == 1 ? 100 : 150);
        return one ? Math.max(few, Math.min(2 * few, width / each)) : few;
    }

    /** The height of a row in pixels. */
    static int row(Look k) {
        Paint.FontMetrics f = k.pen(Look.LABEL, 0).getFontMetrics();
        return k.dp(74) + Math.round(f.descent - f.ascent);
    }

    /** The lines `mark` of a view. `rows` is how many there is room for. */
    void show(List<String[]> marks, int color, int columns, int rows) {
        if (marks == this.marks && color == this.color && columns == this.columns && columns * rows == most) return;
        this.color = color;
        this.columns = columns;
        most = columns * rows;
        this.marks = marks;
        removeAllViews();
        int n = Math.min(marks.size(), most);
        for (int i = 0; i < n; i++) addView(new Cell(marks.size() > most && i == n - 1 ? null : marks.get(i)));
        setVisibility(n == 0 ? GONE : VISIBLE);
    }

    int rows() {
        return (getChildCount() + columns - 1) / columns;
    }

    @Override protected void onMeasure(int ws, int hs) {
        setMeasuredDimension(MeasureSpec.getSize(ws), rows() * row(m.look));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int wide = (r - l) / columns, high = row(m.look), n = getChildCount();
        // A single row that is not full stands in the middle only where there is no thumb to remember its places.
        int x = m.root.at.low ? (r - l - Math.min(n, columns) * wide) / 2 : 0;
        for (int i = 0; i < n; i++) {
            int y = b - t - (i / columns + 1) * high, at = x + i % columns * wide;
            getChildAt(i).layout(at, y, at + wide, y + high);
        }
    }

    /** One favourite, or the way to the rest when `p` is null. */
    private final class Cell extends View {
        private final String[] p;
        private final TextPaint pen = new TextPaint(m.look.pen(Look.LABEL, color));
        private CharSequence name = "";

        Cell(String[] p) {
            super(Grid.this.m);
            this.p = p;
            pen.setTextAlign(Paint.Align.CENTER);
            setBackground(m.look.touch(0, 14, 2, 0));
            setDefaultFocusHighlightEnabled(false);
            setContentDescription(p == null ? m.core.say("Alla") : m.core.say("%1, favorit", p[2]));
            setOnClickListener(v -> {
                if (p == null) m.lists.open("marks");
                else go.to(p[4]);
            });
            Spoken s = Spoken.as(this, "android.widget.Button");
            if (p == null) return;
            setOnLongClickListener(v -> {
                options();
                return true;
            });
            s.action(m.core.say("Redigera"), this::edit).action(m.core.say("Ta bort"), this::remove).action(m.core.say("Öppna i ny flik"), () -> m.core.turn(Core.line("open", p[4], "front", m.tab.get("id"))));
        }

        private void edit() {
            Marks.edit(m, Main.number(p[1]), p[2], p[4]);
        }

        private void remove() {
            m.core.turn(Core.line("unmark", p[4]));
        }

        private void options() {
            Sheet s = new Sheet(m, p[2]).title(p[2]);
            s.danger(R.drawable.i_close, m.core.say("Ta bort"), this::remove);
            s.row(R.drawable.i_edit, m.core.say("Redigera"), null, this::edit);
            m.lists.others(s, p[4]);
            s.show();
        }

        @Override protected void onSizeChanged(int w, int h, int was, int high) {
            name = TextUtils.ellipsize(p == null ? m.core.say("Alla") : p[2], pen, w - m.look.dp(8), TextUtils.TruncateAt.END);
        }

        @Override protected void onDraw(Canvas c) {
            float size = m.look.dp(52), x = getWidth() / 2f, y = m.look.dp(4);
            if (p != null) {
                m.look.tile(c, p[3], x - size / 2, y, size);
            } else {
                Paint q = new Paint(Paint.ANTI_ALIAS_FLAG);
                q.setColor(m.look.panel);
                c.drawRoundRect(x - size / 2, y, x + size / 2, y + size, size / 4, size / 4, q);
                float a = m.look.dp(24);
                m.look.icon(c, R.drawable.i_star, x - a / 2, y + (size - a) / 2, a, m.look.muted);
            }
            c.drawText(name, 0, name.length(), x, y + size + m.look.dp(11) - pen.ascent(), pen);
        }
    }
}
