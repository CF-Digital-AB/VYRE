package se.cfdigital.vyre;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.TextView;
import java.util.Map;

/**
 * The toolbar at the bottom. It has one shape at a time: page is the ordinary one, the others
 * are asked for by the screen that is open.
 */
final class Dock extends ViewGroup {
    private final Main m;
    private final Paint line = new Paint();
    private final Pill pill;
    private final Key plus, more, reload, act, done, send;
    private final Key tabs;
    private final EditText field;
    private final TextView title;
    private Typed to;
    private boolean quiet;
    private String count = "";
    private Runnable doAct = () -> {}, doDone = () -> {}, doPill = () -> {}, doShare = () -> {}, doMore = () -> {};

    Dock(Main m) {
        super(m);
        this.m = m;
        setWillNotDraw(false);
        pill = new Pill();
        reload = new Key(m, R.drawable.i_reload, () -> m.core.turn(Core.line(Main.is(m.tab, "loading") ? "stop" : "reload", m.tab.get("id"))));
        plus = new Key(m, R.drawable.i_plus, () -> m.lists.newTab(Main.is(m.tab, "private")));
        tabs = new Key(m, R.drawable.i_tabs, () -> m.lists.toggleTabs()) {
            @Override protected void onDraw(Canvas c) {
                super.onDraw(c);
                Paint p = m.look.pen(Look.LABEL, color);
                p.setTextSize(m.look.dp(11));
                p.setFakeBoldText(true);
                p.setTextAlign(Paint.Align.CENTER);
                c.drawText(count, getWidth() / 2f, getHeight() / 2f - (p.ascent() + p.descent()) / 2, p);
            }
        };
        more = new Key(m, R.drawable.i_more, () -> doMore.run());
        send = new Key(m, R.drawable.i_share, () -> doShare.run());
        act = new Key(m, R.drawable.i_close, () -> doAct.run());
        done = new Key(m, R.drawable.i_back, () -> doDone.run());
        title = m.look.label(Look.ROW_STRONG, m.look.text, "");
        title.setGravity(android.view.Gravity.CENTER_VERTICAL);
        field = new EditText(m);
        field.setBackground(null);
        field.setSingleLine();
        field.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        field.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int n, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int n) {}
            @Override public void afterTextChanged(Editable s) {
                if (!quiet && to != null) to.typed(s.toString());
            }
        });
        field.setOnEditorActionListener((v, id, e) -> {
            if (to != null && (e == null || e.getAction() == android.view.KeyEvent.ACTION_DOWN)) to.go(field.getText().toString());
            return true;
        });
        for (View v : new View[] {pill, reload, plus, tabs, more, act, done, send, title, field}) addView(v);
        shape(pill, reload, plus, tabs, more);
    }

    // --------------------------------------------------------------- Shapes

    /** The ordinary one, from Main.tab. */
    void page() {
        Map<String, String> t = m.tab;
        doPill = () -> m.lists.edit(m.tab.getOrDefault("url", ""));
        doMore = () -> Menu.open(m);
        pill.show(t);
        count = t.getOrDefault("count", "");
        boolean loading = Main.is(t, "loading");
        reload.set(loading ? R.drawable.i_close : R.drawable.i_reload, m.look.text);
        reload.named(m.core.say(loading ? "Stoppa" : "Ladda om"));
        plus.set(R.drawable.i_plus, m.look.text);
        plus.named(m.core.say("Ny flik"));
        tabs.set(R.drawable.i_tabs, m.look.text);
        tabs.named(m.core.say("Flikar, %1 öppna", count));
        more.set(R.drawable.i_more, m.look.text);
        more.named(m.core.say("Meny"));
        shape(pill, "start".equals(t.get("state")) ? null : reload, plus, tabs, more);
    }

    /** The overview: the pill is its search, and the tabs button leads back. */
    void tabs(String hint, Runnable search) {
        page();
        doPill = search;
        pill.hint(hint);
        tabs.set(R.drawable.i_tabs, m.look.accent);
        tabs.named(m.core.say("Tillbaka till sidan"));
        shape(pill, plus, tabs, more);
    }

    /** A field on the keyboard with everything in it chosen. */
    void field(String text, String hint, Typed to) {
        this.to = to;
        quiet = true;
        field.setText(text);
        quiet = false;
        field.setHint(hint);
        field.setImeOptions(EditorInfo.IME_ACTION_GO | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN
                | (m.look.secret ? EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING : 0));
        doAct = () -> field.setText("");
        act.set(R.drawable.i_close, m.look.muted);
        act.named(m.core.say("Rensa fältet"));
        shape(field, act);
        field.selectAll();
        m.root.keyboard(field, true);
    }

    /** Puts a suggestion in the field without going there. */
    void fill(String text) {
        field.setText(text);
        field.setSelection(field.length());
    }

    /** Beside the field of find: how many there are, and the way between them. Both are null when nothing was found. */
    void found(String text, Runnable up, Runnable down) {
        title.setText(text);
        doDone = up;
        doAct = down;
        done.set(R.drawable.i_up, m.look.text);
        done.named(m.core.say("Föregående träff"));
        act.set(R.drawable.i_down, m.look.text);
        act.named(m.core.say("Nästa träff"));
        shape(field, title, done, act);
    }

    /** History, settings and the like: Back, a title or a search, and one button. `search` and `run` may be null. */
    void own(String name, Runnable search, int icon, String label, Runnable run) {
        doDone = () -> m.back();
        done.set(R.drawable.i_back, m.look.text);
        done.named(m.core.say("Tillbaka"));
        doAct = run == null ? () -> {} : run;
        act.set(run == null ? R.drawable.i_more : icon, m.look.text);
        act.named(label);
        title.setText(name);
        doPill = search == null ? () -> {} : search;
        if (search != null) pill.hint(name);
        shape(done, search == null ? title : pill, run == null ? null : act);
    }

    /** The large title of an own page has scrolled away, or is back: the toolbar shows the name while it is gone. */
    void named(boolean show) {}

    /** Tabs are chosen: `text` says how many and `close` is what the button that closes them says. */
    void chosen(String text, String close, Runnable clear, Runnable share, Runnable shut, Runnable options) {
        title.setText(text);
        doDone = clear;
        done.set(R.drawable.i_close, m.look.text);
        done.named(m.core.say("Avmarkera alla"));
        doAct = shut;
        act.set(R.drawable.i_trash, m.look.danger);
        act.named(close);
        doShare = share;
        send.set(R.drawable.i_share, m.look.text);
        send.named(m.core.say("Dela länkar"));
        doMore = options;
        shape(done, title, send, act, more);
    }

    void colours() {
        setBackgroundColor(m.look.bar);
        line.setColor(m.look.line);
        title.setTextColor(m.look.text);
        field.setTextColor(m.look.text);
        field.setHintTextColor(m.look.muted);
        invalidate();
    }

    // --------------------------------------------------------------- Places

    private View[] row = {};

    private void shape(View... wanted) {
        row = wanted;
        for (int i = 0; i < getChildCount(); i++) getChildAt(i).setVisibility(GONE);
        for (View v : wanted) if (v != null) v.setVisibility(VISIBLE);
        requestLayout();
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    /** Keys are 48 wide and the first thing that is not a key takes the rest. The left hand has them the other way round. */
    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int height = m.look.dp(52), key = m.look.dp(48), edge = m.look.dp(8);
        int from = getPaddingLeft() + edge, to = r - l - getPaddingRight() - edge / 2, keys = 0;
        for (View v : row) if (v instanceof Key) keys++;
        int wide = to - from - keys * key, others = 0;
        for (View v : row) if (v != null && !(v instanceof Key)) others++;
        int x = m.look.left ? to : from;
        for (View v : row) {
            if (v == null) continue;
            int size = v instanceof Key ? key : wide / Math.max(1, others);
            if (m.look.left) x -= size;
            v.measure(MeasureSpec.makeMeasureSpec(size, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY));
            v.layout(x, 0, x + size, height);
            if (!m.look.left) x += size;
        }
    }

    @Override protected void onDraw(Canvas c) {
        c.drawRect(0, 0, getWidth(), m.look.dp(1), line);
    }

    /** Shield, the site's name and where the address is edited. */
    private final class Pill extends View {
        private String text = "";
        private int icon = R.drawable.i_search;
        private boolean faint;

        Pill() {
            super(Dock.this.m);
            setOnClickListener(v -> doPill.run());
            setDefaultFocusHighlightEnabled(false);
        }

        void show(Map<String, String> t) {
            String state = t.getOrDefault("state", "start");
            if (state.equals("start")) {
                hint(m.core.say("Sök med %1", t.getOrDefault("engine", "")));
                return;
            }
            faint = false;
            text = t.getOrDefault("host", "");
            icon = state.equals("safe") ? R.drawable.i_shield : R.drawable.i_warn;
            setContentDescription(m.core.say("Adress, %1", text));
            invalidate();
        }

        void hint(String s) {
            text = s;
            faint = true;
            icon = R.drawable.i_search;
            setContentDescription(s);
            invalidate();
        }

        @Override public CharSequence getAccessibilityClassName() {
            return "android.widget.Button";
        }

        @Override protected void onDraw(Canvas c) {
            Look k = m.look;
            android.graphics.drawable.GradientDrawable g = k.shape(isPressed() ? k.press : k.field, 20);
            g.setBounds(0, k.dp(6), getWidth(), k.dp(46));
            g.draw(c);
            float size = k.dp(24), y = k.dp(26);
            k.icon(c, icon, k.dp(12), y - size / 2, size, faint ? k.muted : icon == R.drawable.i_warn ? k.warn : k.accent);
            if (icon == R.drawable.i_shield) k.icon(c, R.drawable.i_shield_tick, k.dp(12), y - size / 2, size, k.bar);
            android.text.TextPaint p = new android.text.TextPaint(k.pen(Look.HOST, faint ? k.muted : k.text));
            CharSequence cut = TextUtils.ellipsize(text, p, getWidth() - k.dp(60), faint ? TextUtils.TruncateAt.END : TextUtils.TruncateAt.START);
            c.drawText(cut, 0, cut.length(), k.dp(44), y - (p.ascent() + p.descent()) / 2, p);
        }
    }
}
