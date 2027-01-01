package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Typeface;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextClock;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

/** The start page: clock, landscape, favourites and one card at a time. In private only a few words. */
@SuppressLint("ViewConstructor")
final class Start extends ViewGroup {
    private final Main m;
    private final Lake lake;
    private final TextClock clock;
    private final TextView date, none, words;
    private final Grid grid;
    private final Shore at = new Shore();
    private final Key sign;
    private LinearLayout card, answers;
    private String asked = "";
    private List<String[]> marks = List.of();
    private boolean shows, favours;

    Start(Main m) {
        super(m);
        this.m = m;
        setClipChildren(false);
        lake = new Lake(m, true);
        clock = new TextClock(m);
        clock.setFormat12Hour("h:mm");
        clock.setFormat24Hour("HH:mm");
        clock.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        clock.setIncludeFontPadding(false);
        // It knows when a minute has gone, and so when it has become another day.
        clock.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int n, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int n) {}
            @Override public void afterTextChanged(Editable e) {
                if (isShown()) date();
            }
        });
        date = m.look.label(Look.ROW, m.look.muted, "");
        none = m.look.label(Look.HOST, m.look.muted, "");
        none.setGravity(Gravity.CENTER);
        words = m.look.label(Look.ROW, m.look.muted, "");
        words.setGravity(Gravity.CENTER);
        sign = new Key(m, R.drawable.i_private, () -> {}) {
            @Override protected void onDraw(android.graphics.Canvas c) {
                this.m.look.icon(c, R.drawable.i_private, 0, 0, getWidth(), this.m.look.muted);
            }
        };
        sign.setClickable(false);
        sign.setFocusable(false);
        sign.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        grid = new Grid(m, url -> m.core.turn(Core.line("go", m.tab.get("id"), url)));
        for (View v : new View[] {lake, clock, date, grid, none, words, sign}) addView(v);
    }

    private static String value(List<String[]> rows, String name) {
        for (String[] p : rows) if (p[0].equals(name) && p.length > 1) return p[1];
        return "";
    }

    private void date() {
        String s = value(m.core.rows("start"), "date");
        if (!s.contentEquals(date.getText())) date.setText(s);
    }

    void faces() {
        for (int i = 0; i < grid.getChildCount(); i++) grid.getChildAt(i).invalidate();
    }

    /** From view `start`. */
    void draw() {
        Look k = m.look;
        setBackgroundColor(k.page);
        List<String[]> rows = m.core.rows("start");
        shows = value(rows, "clock").equals("1");
        favours = !rows.isEmpty() && !value(rows, "marks").equals("0");
        marks = new ArrayList<>();
        for (String[] p : rows) if (p[0].equals("mark") && p.length > 4) marks.add(p);
        String card = k.secret ? "" : value(rows, "card");
        if (this.card != null) removeView(this.card);
        this.card = card.equals("thumb") ? thumb() : card.equals("role") ? role() : null;
        if (this.card != null) {
            addView(this.card);
            if (!card.equals(asked) && !k.still()) {
                this.card.setAlpha(0);
                this.card.animate().alpha(1).setDuration(200).setInterpolator(Look.EASE);
            }
        }
        asked = card;
        clock.setTextColor(k.text);
        date.setText(value(rows, "date"));
        for (TextView v : new TextView[] {date, words}) {
            v.setTextColor(k.muted);
            v.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        }
        none.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        none.setText(m.core.say("Spara en sida som favorit så visas den här."));
        words.setText(k.secret ? m.core.say("Sidor, kakor och historik från de här flikarna raderas när du stänger dem. Ditt nätverk och webbplatserna kan fortfarande se dig.") : "");
        requestLayout();
    }

    private LinearLayout thumb() {
        return card(m.core.say("Vilken tumme använder du?"), m.core.say("VYRE lägger knapparna där den tummen når. Du kan ändra det i inställningarna."),
                m.core.say("Vänster"), () -> m.core.turn(Core.line("set", "tumme", "vänster")), m.core.say("Höger"), () -> m.core.turn(Core.line("set", "tumme", "höger")));
    }

    private LinearLayout role() {
        return card(m.core.say("Använda VYRE som standardwebbläsare?"), m.core.say("Länkar från andra appar öppnas då här, med Shield på."),
                m.core.say("Inte nu"), () -> m.core.turn("role\tno"), m.core.say("Gör till standard"), () -> Role.ask(m));
    }

    /** The second answer is the one that is put forward. */
    private LinearLayout card(String title, String text, String no, Runnable a, String yes, Runnable b) {
        Look k = m.look;
        LinearLayout v = new LinearLayout(m);
        v.setOrientation(LinearLayout.VERTICAL);
        v.setBackground(k.shape(k.panel, 20));
        v.setPadding(k.dp(20), k.dp(20), k.dp(20), k.dp(20));
        // The rest of the page under it is not touched through it.
        v.setOnTouchListener((w, e) -> true);
        TextView head = k.label(Look.SHEET, k.text, title), more = k.label(Look.HEAD, k.muted, text);
        head.setAccessibilityHeading(true);
        more.setTypeface(Typeface.DEFAULT);
        LinearLayout said = new LinearLayout(m);
        said.setOrientation(LinearLayout.VERTICAL);
        said.addView(head);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = k.dp(4);
        said.addView(more, p);
        // In a low window with large text the words scroll, and the answers stay.
        ScrollView box = new ScrollView(m);
        box.setFocusable(false);
        box.addView(said);
        v.addView(box, new LinearLayout.LayoutParams(-1, -2, 1));
        answers = new LinearLayout(m);
        TextView first = k.button(no, k.field, k.text), second = k.button(yes, k.accent, k.onAccent);
        first.setOnClickListener(w -> a.run());
        second.setOnClickListener(w -> b.run());
        answers.addView(first);
        answers.addView(second);
        answers.setOrientation(LinearLayout.VERTICAL);
        beside(true);
        p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = k.dp(16);
        v.addView(answers, p);
        return v;
    }

    /** The two answers beside each other, or one over the other. */
    private void beside(boolean yes) {
        int way = yes ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL;
        if (answers.getOrientation() == way) return;
        answers.setOrientation(way);
        for (int i = 0; i < 2; i++) {
            LinearLayout.LayoutParams p = yes ? new LinearLayout.LayoutParams(0, -1, 1) : new LinearLayout.LayoutParams(-1, -2);
            if (i == 1 && yes) p.leftMargin = m.look.dp(12);
            else if (i == 1) p.topMargin = m.look.dp(8);
            answers.getChildAt(i).setLayoutParams(p);
        }
    }

    // --------------------------------------------------------------- Places

    private static int exactly(int v) {
        return MeasureSpec.makeMeasureSpec(Math.max(0, v), MeasureSpec.EXACTLY);
    }

    private static int most(int v) {
        return MeasureSpec.makeMeasureSpec(Math.max(0, v), MeasureSpec.AT_MOST);
    }

    private void seen(View v, boolean on) {
        v.setVisibility(on ? VISIBLE : GONE);
    }

    @Override protected void onMeasure(int ws, int hs) {
        Look k = m.look;
        int w = MeasureSpec.getSize(ws), h = MeasureSpec.getSize(hs);
        setMeasuredDimension(w, h);
        boolean secret = k.secret;
        at.low = m.root.at.low;
        int cardWide = Math.min(w - k.dp(24), k.dp(480));
        if (card != null) {
            beside(k.step == 0 || cardWide >= k.dp(440));
            card.measure(exactly(cardWide), most(h - m.root.at.top - k.dp(20)));
        }
        int inside = Math.min(w - k.dp(32), k.dp(at.low ? 720 : 480)), columns = Grid.columns(k, at.low, inside);
        at.dp = getResources().getDisplayMetrics().density;
        int whole = w + m.root.at.left + m.root.at.right;
        at.w = whole;
        at.h = h;
        at.status = m.root.at.top;
        at.text = k.sp(16) / at.dp / 16;
        at.clock = shows;
        at.card = at.low || card == null ? 0 : card.getMeasuredHeight();
        at.row = Grid.row(k);
        // With a card there is one row, and the card is what is to be read.
        at.rows = Math.min(at.low || card != null ? 1 : 2, (marks.size() + columns - 1) / columns);
        at.work();
        grid.show(secret ? List.of() : marks, ink(), columns, Math.max(1, at.shown));
        seen(lake, !secret);
        seen(clock, !secret && at.big > 0);
        seen(date, !secret && at.big > 0);
        seen(none, !secret && favours && marks.isEmpty() && (card == null || !at.low));
        seen(words, secret);
        seen(sign, secret);
        lake.measure(exactly(whole), exactly(h));
        lake.set(at);
        clock.setTextSize(TypedValue.COMPLEX_UNIT_PX, at.big * at.dp);
        none.setTextColor(at.low ? k.muted : ink());
        grid.measure(exactly(inside), MeasureSpec.UNSPECIFIED);
        for (View v : new View[] {clock, date}) v.measure(most(w - k.dp(16)), MeasureSpec.UNSPECIFIED);
        none.measure(most(Math.min(w - k.dp(40), k.dp(480))), MeasureSpec.UNSPECIFIED);
        words.measure(most(Math.min(w - k.dp(40), k.dp(320))), MeasureSpec.UNSPECIFIED);
        sign.measure(exactly(k.dp(48)), exactly(k.dp(48)));
    }

    /** What is written on the water. */
    private int ink() {
        return at.low ? m.look.text : m.look.dark ? 0xffdbe5e1 : 0xff173c3c;
    }

    private void middle(View v, float y) {
        int x = (getWidth() - v.getMeasuredWidth()) / 2, t = Math.round(y);
        v.layout(x, t, x + v.getMeasuredWidth(), t + v.getMeasuredHeight());
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        Look k = m.look;
        int w = r - l, h = b - t;
        lake.layout(-m.root.at.left, 0, lake.getMeasuredWidth() - m.root.at.left, h);
        middle(clock, at.clockAt - clock.getBaseline());
        middle(date, at.dateAt - date.getBaseline());
        middle(grid, at.top);
        middle(none, at.top);
        float y = Math.min(h * .30f, Math.max(at.status + k.dp(16), h - words.getMeasuredHeight() - k.dp(88)));
        middle(sign, y);
        middle(words, y + k.dp(72));
        if (card == null) return;
        int x = at.low ? k.left ? k.dp(12) : w - k.dp(12) - card.getMeasuredWidth() : (w - card.getMeasuredWidth()) / 2, foot = h - k.dp(12);
        card.layout(x, foot - card.getMeasuredHeight(), x + card.getMeasuredWidth(), foot);
    }
}
