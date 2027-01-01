package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.text.Editable;
import android.text.InputType;
import android.text.TextPaint;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.TextView;
import java.util.Map;

/**
 * The toolbar at the bottom. It has one shape at a time: the page's is the ordinary one, and the
 * others are asked for by the screen that is open. Folded it is only a line with the site's name.
 */
final class Dock extends ViewGroup {
    private static final int PAGE = 0, TABS = 1, FIELD = 2, FOUND = 3, OWN = 4, CHOSEN = 5;

    private final Main m;
    private final Row row;
    private final Slim slim;
    private final Edge edge;
    private final Paint line = new Paint();
    private int shape = PAGE;

    Dock(Main m) {
        super(m);
        this.m = m;
        setWillNotDraw(false);
        row = new Row();
        slim = new Slim();
        edge = new Edge();
        addView(row);
        addView(slim);
        addView(edge);
    }

    // --------------------------------------------------------------- Shapes

    /** The ordinary one, from Main.tab. */
    void page() {
        row.page(false);
        row.change(PAGE);
    }

    /** The overview: the pill is its search, and the tabs button leads back. */
    void tabs(String hint, Runnable search) {
        row.page(true);
        row.pill.search(hint);
        row.doPill = search;
        row.change(TABS);
    }

    /**
     * A field on the keyboard with everything in it chosen. Asked for again by the same one, it keeps what
     * is written. After a selection it also comes back without the keyboard, as the matches are being read.
     */
    void field(String text, String hint, Typed to) {
        boolean same = row.to == to && (writing() || choosing());
        row.field(text, hint, to, same);
        boolean find = m.root.screen() != null && m.root.screen().view() == null;
        if (find && !same) found("", null, null);
        else if (!find) row.change(FIELD);
        if (same) return;
        row.field.selectAll();
        write();
    }

    /** The keyboard comes up for the field. */
    void write() {
        m.root.keyboard(row.field, true);
    }

    /** Puts a suggestion in the field without going there. */
    void fill(String text) {
        row.field.setText(text);
        row.field.setSelection(row.field.length());
    }

    /** In find: how many there are, and the way between them. Both are null when nothing was found. */
    void found(String text, Runnable up, Runnable down) {
        row.found(text, up, down);
        row.change(FOUND);
    }

    /** History, settings and the like: Back, a title or a search, and one button. `search` and `run` may be null. */
    void own(String name, Runnable search, int icon, String label, Runnable run) {
        boolean same = shape == OWN;
        row.own(name, search, icon, label, run);
        row.change(OWN);
        if (!same) row.title.setAlpha(0);
    }

    /** The large title of an own page has scrolled away, or is back: the toolbar shows the name while it is gone. */
    void named(boolean show) {
        if (shape == OWN) row.title.animate().alpha(show ? 1 : 0).setDuration(m.look.still() ? 0 : 120).setInterpolator(Look.EASE);
    }

    /** Tabs are chosen: `text` says how many and `close` is what the button that closes them says. */
    void chosen(String text, String close, Runnable clear, Runnable share, Runnable shut, Runnable options) {
        row.chosen(text, close, clear, share, shut, options);
        row.change(CHOSEN);
    }

    /** Something is being written in the field. */
    boolean writing() {
        return shape == FIELD || shape == FOUND;
    }

    /** Tabs are being chosen. */
    boolean choosing() {
        return shape == CHOSEN;
    }

    /** What the toolbar needs above its row, in pixels: with large text find says there how many there are. */
    int extra() {
        return shape == FOUND && m.look.step > 0 ? m.look.dp(36) : 0;
    }

    void colours() {
        setBackgroundColor(m.look.bar);
        line.setColor(m.look.line);
        row.colours();
        slim.invalidate();
        edge.invalidate();
        invalidate();
    }

    /** 0 is the whole toolbar and 1 only the line. Root moves it. */
    void fold(float part) {
        row.setAlpha(Math.max(0, 1 - 2 * part));
        slim.setAlpha(Math.max(0, 2 * part - 1));
        row.setVisibility(part < .5f ? VISIBLE : INVISIBLE);
        slim.setVisibility(part < .5f ? INVISIBLE : VISIBLE);
    }

    /** How far the page on show has loaded, 0 to 100. -1 takes the line away at once. */
    void progress(int percent) {
        edge.to(percent);
        row.pill.loaded(percent);
    }

    /** Keyboard: to the first thing in the toolbar. */
    void enter() {
        (shape == OWN || shape == CHOSEN ? row.done : row.pill).requestFocus();
    }

    // --------------------------------------------------------------- Places

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        Places at = m.root.at;
        row.measure(MeasureSpec.makeMeasureSpec(at.row.w(), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(at.row.h(), MeasureSpec.EXACTLY));
        row.layout(at.row.l, 0, at.row.r, at.row.h());
        // With gestures the line is low, so what is under it also belongs to it. Android's three buttons do not.
        slim.layout(0, 0, r - l, at.slimHigh + (at.bottom > at.px(40) ? 0 : at.bottom));
        edge.layout(0, 0, r - l, m.look.dp(2));
    }

    @Override protected void onDraw(Canvas c) {
        c.drawRect(0, 0, getWidth(), m.look.dp(1), line);
    }

    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info) {
        super.onInitializeAccessibilityNodeInfo(info);
        if (Build.VERSION.SDK_INT >= 34) info.setContainerTitle(m.core.say("Verktygsfält"));
    }

    // --------------------------------------------------------------- The row

    /** All that is there when the toolbar is whole. */
    private final class Row extends ViewGroup {
        final Pill pill = new Pill();
        final Key plus, more, reload, act, done, send, clear, guard, back, forward;
        final Frame tabs;
        final EditText field;
        final TextView title, shut;
        Typed to;
        private boolean quiet;
        private Runnable doAct = () -> {}, doDone = () -> {}, doPill = () -> {}, doShare = () -> {}, doMore = () -> {}, doShut = () -> {}, doClear = () -> {};

        // A finger along the address.
        private float fromX, fromY;
        private boolean swipes, sliding;
        private VelocityTracker speed;

        Row() {
            super(Dock.this.m);
            setWillNotDraw(false);
            reload = new Key(m, R.drawable.i_reload, () -> tell(Main.is(m.tab, "loading") ? "stop" : "reload"));
            guard = new Key(m, 0, () -> Site.open(m)) {
                @Override protected void onDraw(Canvas c) {}
            };
            back = new Key(m, R.drawable.i_back, () -> m.back());
            forward = new Key(m, R.drawable.i_forward, () -> tell("forward"));
            plus = new Key(m, R.drawable.i_plus, () -> m.lists.newTab(m.look.secret));
            plus.setOnLongClickListener(v -> {
                m.lists.newTab(true);
                return true;
            });
            tabs = new Frame();
            more = new Key(m, R.drawable.i_more, () -> doMore.run());
            send = new Key(m, R.drawable.i_share, () -> doShare.run());
            act = new Key(m, R.drawable.i_close, () -> doAct.run());
            done = new Key(m, R.drawable.i_back, () -> doDone.run());
            clear = new Key(m, R.drawable.i_close, () -> doClear.run());
            title = m.look.label(Look.ROW_STRONG, m.look.text, "");
            title.setGravity(Gravity.CENTER_VERTICAL);
            title.setSingleLine();
            title.setEllipsize(TextUtils.TruncateAt.END);
            shut = m.look.button("", m.look.field, m.look.danger);
            shut.setMinHeight(0);
            shut.setSingleLine();
            shut.setOnClickListener(v -> doShut.run());
            field = Look.whole(new EditText(m));
            field.setBackground(null);
            field.setPadding(0, 0, 0, 0);
            field.setSingleLine();
            field.addTextChangedListener(new TextWatcher() {
                @Override public void beforeTextChanged(CharSequence s, int start, int n, int after) {}
                @Override public void onTextChanged(CharSequence s, int start, int before, int n) {}
                @Override public void afterTextChanged(Editable s) {
                    if (shape == FIELD) clear.setVisibility(s.length() > 0 ? VISIBLE : GONE);
                    if (!quiet && to != null) to.typed(s.toString());
                }
            });
            field.setOnEditorActionListener((v, id, e) -> {
                if (to != null && (e == null || e.getAction() == KeyEvent.ACTION_DOWN)) to.go(field.getText().toString());
                return true;
            });
            for (View v : new View[] {back, forward, pill, guard, reload, plus, tabs, more, done, title, field, send, shut, act, clear}) addView(v);
        }

        private void tell(String verb) {
            m.core.turn(Core.line(verb, m.tab.get("id")));
        }

        void page(boolean over) {
            Map<String, String> t = m.tab;
            doPill = () -> m.lists.edit(m.tab.getOrDefault("url", ""));
            doMore = () -> Menu.open(m);
            pill.show(t);
            boolean loading = Main.is(t, "loading");
            reload.set(loading ? R.drawable.i_close : R.drawable.i_reload, loading ? m.look.text : m.look.muted);
            reload.aside = 4;
            reload.named(m.core.say(loading ? "Stoppa" : "Ladda om"));
            guard.set(0, 0);
            guard.named(guardName(t));
            back.set(R.drawable.i_back, m.look.text);
            back.named(m.core.say("Tillbaka"));
            back.able(over || !"root".equals(t.get("back")));
            forward.set(R.drawable.i_forward, m.look.text);
            forward.named(m.core.say("Framåt"));
            forward.able(!over && Main.is(t, "forward"));
            plus.set(R.drawable.i_plus, m.look.text);
            plus.named(m.core.say(m.look.secret ? "Ny privat flik" : "Ny flik"));
            Spoken s = Spoken.as(plus, "android.widget.Button");
            if (!m.look.secret) s.action(m.core.say("Ny privat flik"), () -> m.lists.newTab(true));
            tabs.show(t, over);
            more.set(R.drawable.i_more, m.look.text);
            more.named(m.core.say("Meny"));
        }

        private String guardName(Map<String, String> t) {
            if (!"safe".equals(t.get("state"))) return m.core.say("Inte säker");
            if (!"on".equals(t.get("shield"))) return m.core.say("Shield är pausad");
            return m.core.say("Shield är på. %1 stoppade på sidan.", t.getOrDefault("blocked", "0"));
        }

        void field(String text, String hint, Typed to, boolean same) {
            this.to = to;
            boolean address = m.root.screen() instanceof Typing, find = m.root.screen() != null && m.root.screen().view() == null;
            if (!same) {
                field.setInputType(InputType.TYPE_CLASS_TEXT | (address ? InputType.TYPE_TEXT_VARIATION_URI : 0));
                field.setImeOptions((find ? EditorInfo.IME_ACTION_SEARCH : EditorInfo.IME_ACTION_GO) | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
                quiet = true;
                field.setText(text);
                quiet = false;
            }
            field.setHint(hint);
            m.look.written(field);
            doClear = () -> field.setText("");
            clear.set(R.drawable.i_close, m.look.muted);
            clear.named(m.core.say("Rensa fältet"));
        }

        void found(String text, Runnable up, Runnable down) {
            title.setText(text);
            title.setTextColor(up == null ? m.look.danger : m.look.muted);
            title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
            doDone = up == null ? () -> {} : up;
            doAct = down == null ? () -> {} : down;
            done.set(R.drawable.i_up, m.look.text);
            done.named(m.core.say("Föregående träff"));
            done.able(up != null);
            act.set(R.drawable.i_down, m.look.text);
            act.named(m.core.say("Nästa träff"));
            act.able(down != null);
            doClear = () -> m.root.screen(null);
            clear.set(R.drawable.i_close, m.look.text);
            clear.named(m.core.say("Stäng sökningen"));
        }

        void own(String name, Runnable search, int icon, String label, Runnable run) {
            doDone = () -> m.back();
            done.set(R.drawable.i_back, m.look.text);
            done.named(m.core.say("Tillbaka"));
            done.able(true);
            doAct = run;
            if (run != null) {
                act.set(icon, m.look.text);
                act.named(label);
                act.able(true);
            }
            title.setText(name);
            title.setTextColor(m.look.text);
            title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_NONE);
            doPill = search;
            if (search != null) pill.search(name);
        }

        void chosen(String text, String close, Runnable away, Runnable share, Runnable shutThem, Runnable options) {
            title.setText(text);
            title.setAlpha(1);
            title.setTextColor(m.look.text);
            title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
            doDone = away;
            done.set(R.drawable.i_close, m.look.text);
            done.named(m.core.say("Avmarkera alla"));
            done.able(true);
            shut.setText(close);
            shut.setTextColor(m.look.danger);
            shut.setBackground(m.look.touch(m.look.field, 14, 0, 0));
            doShut = shutThem;
            doShare = share;
            send.set(R.drawable.i_share, m.look.text);
            send.named(m.core.say("Dela länkar"));
            doMore = options;
            more.set(R.drawable.i_more, m.look.text);
            more.named(m.core.say("Meny"));
        }

        void colours() {
            title.setTextSize(TypedValue.COMPLEX_UNIT_PX, m.look.barSp(16));
            shut.setTextSize(TypedValue.COMPLEX_UNIT_PX, m.look.barSp(15));
            field.setTextSize(TypedValue.COMPLEX_UNIT_PX, m.look.barSp(16));
            field.setTextColor(m.look.text);
            field.setHintTextColor(m.look.muted);
            // The thumb or the size of the text may be another.
            requestLayout();
            invalidate();
        }

        /** Only what belongs to the shape is there. */
        void change(int to) {
            boolean page = to == PAGE, tabbed = page || to == TABS, wide = tabbed && (m.root.at.low || m.root.at.wide);
            String state = m.tab.getOrDefault("state", "start");
            boolean site = page && !state.equals("start") && !state.equals("blank") && !m.tab.getOrDefault("host", "").isEmpty();
            boolean may = Main.is(m.tab, "loading") || m.look.step == 0 && m.root.at.w >= m.look.dp(392);
            boolean few = m.look.step == 2;
            // Android keeps the keyboard up for a field that is gone, as when a shortcut or a link closed it.
            if (writing() && to != FIELD && to != FOUND) m.root.keyboard(this, false);
            shape = to;
            boolean moved = false;
            moved |= see(back, wide) | see(forward, wide);
            moved |= see(pill, tabbed || to == OWN && doPill != null) | see(guard, site);
            moved |= see(reload, page && !state.equals("start") && may);
            moved |= see(plus, tabbed) | see(tabs, tabbed) | see(more, tabbed || to == CHOSEN);
            moved |= see(done, to >= FOUND) | see(act, to == FOUND || to == OWN && doAct != null);
            moved |= see(title, to == FOUND || to == CHOSEN || to == OWN && doPill == null);
            moved |= see(field, to == FIELD || to == FOUND) | see(clear, to == FOUND || to == FIELD && field.length() > 0);
            moved |= see(send, to == CHOSEN && !few) | see(shut, to == CHOSEN && !few);
            if (to == FOUND) title.setAlpha(1);
            if (moved || to == FOUND || to == CHOSEN) requestLayout();
            if (moved) inOrder(tabbed ? new View[] {back, forward, pill, guard, reload, plus, tabs, more}
                    : to == FOUND || to == FIELD ? new View[] {field, title, done, act, clear} : new View[] {done, title, pill, act, send, shut, more});
            pill.invalidate();
            invalidate();
            m.root.arrange();
        }

        /** A screen reader goes the same way through the toolbar for both hands. */
        private void inOrder(View[] all) {
            View last = null;
            for (View v : all) {
                if (v.getId() == NO_ID) v.setId(generateViewId());
                if (v.getVisibility() != VISIBLE) continue;
                v.setAccessibilityTraversalAfter(last == null ? NO_ID : last.getId());
                last = v;
            }
        }

        private boolean see(View v, boolean on) {
            if (v.getVisibility() == VISIBLE == on) return false;
            v.setVisibility(on ? VISIBLE : GONE);
            return true;
        }

        @Override protected void onMeasure(int w, int h) {
            setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
        }

        /** Between two places counted from the far side, which is the left one for the right thumb. */
        private void put(View v, int from, int to, boolean turned) {
            int w = getWidth(), top = m.root.at.extra, h = getHeight() - top;
            if (turned && m.look.left) {
                int x = w - to;
                to = w - from;
                from = x;
            }
            int inset = v == shut ? (h - m.look.dp(40)) / 2 : 0;
            v.measure(MeasureSpec.makeMeasureSpec(Math.max(0, to - from), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h - 2 * inset, MeasureSpec.EXACTLY));
            v.layout(from, top + inset, Math.max(from, to), top + h - inset);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int w = r - l, key = m.look.dp(48), edge = m.look.dp(4), side = m.look.dp(8);
            if (shape == PAGE || shape == TABS) {
                int x = 0;
                if (back.getVisibility() == VISIBLE) {
                    // The arrows point away from each other for both hands.
                    int first = m.look.left ? edge + key : edge, second = m.look.left ? edge : edge + key;
                    put(back, first, first + key, true);
                    put(forward, second, second + key, true);
                    x = 2 * key;
                }
                int end = w - 2 * edge - 3 * key;
                put(pill, x + side, end, true);
                put(plus, end + edge, end + edge + key, true);
                put(tabs, end + edge + key, end + edge + 2 * key, true);
                put(more, end + edge + 2 * key, end + edge + 3 * key, true);
                // What is inside the pill stands the same way for both hands.
                put(guard, pill.getLeft(), pill.getLeft() + key, false);
                put(reload, pill.getRight() - key, pill.getRight(), false);
            } else if (shape == FIELD) {
                put(field, m.look.dp(50), w - side - (clear.getVisibility() == VISIBLE ? key : m.look.dp(12)), false);
                put(clear, w - side - key, w - side, false);
            } else if (shape == FOUND) {
                int x = w - side - key;
                put(clear, x, x + key, false);
                put(act, x - key, x, false);
                put(done, x - 2 * key, x - key, false);
                x -= 2 * key;
                title.measure(MeasureSpec.UNSPECIFIED, MeasureSpec.UNSPECIFIED);
                int words = title.getMeasuredWidth();
                if (m.root.at.extra > 0) {
                    title.measure(MeasureSpec.makeMeasureSpec(w - 2 * m.look.dp(20), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(m.root.at.extra, MeasureSpec.EXACTLY));
                    title.layout(m.look.dp(20), m.look.dp(2), w - m.look.dp(20), m.look.dp(2) + m.root.at.extra);
                } else {
                    put(title, x - words, x, false);
                    x -= words;
                }
                put(field, m.look.dp(24), x - side, false);
            } else {
                put(done, edge, edge + key, true);
                int end = w - edge;
                if (shape == CHOSEN) {
                    put(more, end - key, end, true);
                    end -= key + side;
                    if (shut.getVisibility() == VISIBLE) {
                        shut.measure(MeasureSpec.UNSPECIFIED, MeasureSpec.UNSPECIFIED);
                        int wide = Math.max(m.look.dp(104), shut.getMeasuredWidth());
                        put(shut, end - wide, end, true);
                        end -= wide + side;
                        put(send, end - key, end, true);
                        end -= key;
                    }
                } else if (act.getVisibility() == VISIBLE) {
                    put(act, end - key, end, true);
                    end -= key;
                }
                put(title, edge + key + edge, end, true);
                title.setGravity(Gravity.CENTER_VERTICAL | (m.look.left ? Gravity.RIGHT : Gravity.LEFT));
                put(pill, edge + key + edge, end - edge, true);
            }
        }

        /** The field's own shape, with an edge that says where the keyboard writes. */
        @Override protected void onDraw(Canvas c) {
            if (!writing()) return;
            int side = m.look.dp(8), high = m.look.dp(42), y = m.root.at.extra + (getHeight() - m.root.at.extra - high) / 2;
            GradientDrawable g = m.look.shape(m.look.field, 21);
            g.setStroke(m.look.dp(2), m.look.accent);
            g.setBounds(side, y, getWidth() - side, y + high);
            g.draw(c);
            if (shape == FIELD) m.look.icon(c, R.drawable.i_search, m.look.dp(18), y + (high - m.look.dp(24)) / 2f, m.look.dp(24), m.look.muted);
        }

        // ----------------------------------------------------------- A finger along the address

        @Override public boolean onInterceptTouchEvent(MotionEvent e) {
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                fromX = e.getX();
                fromY = e.getY();
                sliding = false;
                // The outermost 32 dp belong to Android's own gesture for Back.
                float edge = m.look.dp(32), x = e.getRawX();
                swipes = shape == PAGE && x > edge && x < m.root.getWidth() - edge && fromX > pill.getLeft() && fromX < pill.getRight();
            } else if (e.getActionMasked() == MotionEvent.ACTION_MOVE && swipes) {
                float dx = e.getX() - fromX;
                if (Math.abs(dx) > ViewConfiguration.get(m).getScaledTouchSlop() && Math.abs(dx) > 1.2f * Math.abs(e.getY() - fromY)) {
                    sliding = m.root.slides();
                    fromX = e.getX();
                    speed = VelocityTracker.obtain();
                    return sliding;
                }
            }
            return false;
        }

        @SuppressLint("ClickableViewAccessibility")
        @Override public boolean onTouchEvent(MotionEvent e) {
            if (!sliding) return true;
            speed.addMovement(e);
            if (e.getActionMasked() == MotionEvent.ACTION_MOVE) m.root.slide(e.getX() - fromX);
            else if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                speed.computeCurrentVelocity(1000);
                m.root.slid(e.getX() - fromX, e.getActionMasked() == MotionEvent.ACTION_UP ? speed.getXVelocity() : 0);
                speed.recycle();
                sliding = false;
            }
            return true;
        }
    }

    // --------------------------------------------------------------- Parts

    /** Shield, the site's name and where the address is edited. */
    private final class Pill extends View {
        private String text = "", state = "start", said = "";
        private boolean faint, loading, secret, on;
        private int blocked, percent;

        Pill() {
            super(Dock.this.m);
            setOnClickListener(v -> row.doPill.run());
            setOnLongClickListener(v -> {
                if (shape != PAGE) return false;
                m.look.feel(v, Look.HELD);
                Menu.address(m);
                return true;
            });
            setDefaultFocusHighlightEnabled(false);
        }

        void show(Map<String, String> t) {
            state = t.getOrDefault("state", "start");
            String host = t.getOrDefault("host", "");
            Spoken s = Spoken.as(this, "android.widget.Button");
            if (!t.getOrDefault("next", "").isEmpty()) s.action(m.core.say("Nästa flik"), () -> m.core.turn(Core.line("show", m.tab.get("next"))));
            if (!t.getOrDefault("prev", "").isEmpty()) s.action(m.core.say("Föregående flik"), () -> m.core.turn(Core.line("show", m.tab.get("prev"))));
            if (state.equals("start")) {
                hint(m.core.say("Sök med %1", t.getOrDefault("engine", "")));
                return;
            }
            String url = t.getOrDefault("url", "");
            if (!url.isEmpty()) s.action(m.core.say("Kopiera adress"), () -> Clip.copy(m, url, 1)).action(m.core.say("Dela"), () -> Clip.share(m, url));
            // Until WebView has shown a page there is no name: what stands there may still be another site's work.
            faint = state.equals("blank") || host.isEmpty();
            text = !faint ? host : Main.is(t, "loading") ? m.core.say("Sidan laddas") : "about:blank";
            loading = Main.is(t, "loading");
            secret = Main.is(t, "private");
            on = "on".equals(t.get("shield"));
            // The number comes once, when the page has loaded, so the name moves at most once.
            blocked = loading || !on || m.look.step > 0 ? 0 : Math.min(999, Main.number(t.get("blocked")));
            if (!loading) percent = 0;
            said = faint ? text : m.core.say("Adress, %1", text);
            speak();
            invalidate();
        }

        /** A search in a list. What belongs to the page does not belong to it. */
        void search(String s) {
            Spoken.as(this, "android.widget.Button");
            hint(s);
        }

        void hint(String s) {
            text = said = s;
            state = "start";
            faint = true;
            loading = secret = false;
            Spoken.state(this, s, null);
            invalidate();
        }

        void loaded(int percent) {
            // A screen reader that is told every step says nothing else.
            if (percent / 25 == this.percent / 25) return;
            this.percent = percent;
            if (loading) speak();
        }

        private void speak() {
            Spoken.state(this, said, loading ? m.core.say("Laddar, %1 %", percent) : state.equals("plain") ? m.core.say("Inte säker") : null);
        }

        @Override protected void drawableStateChanged() {
            super.drawableStateChanged();
            invalidate();
        }

        @Override protected void onDraw(Canvas c) {
            Look k = m.look;
            float mid = getHeight() / 2f, half = k.dp(20), size = k.dp(24), w = getWidth(), end = w - k.dp(14);
            GradientDrawable g = k.shape(isPressed() ? k.press : k.field, 20);
            if (isFocused()) g.setStroke(k.dp(2), k.text);
            g.setBounds(0, Math.round(mid - half), getWidth(), Math.round(mid + half));
            g.draw(c);
            if (row.reload.getVisibility() == VISIBLE && shape == PAGE) end = w - k.dp(44);
            float x;
            if (state.equals("start")) {
                k.icon(c, R.drawable.i_search, k.dp(10), mid - size / 2, size, k.muted);
                x = k.dp(42);
            } else if (faint) {
                // And no sign that it is safe, or that it is not.
                x = k.dp(16);
            } else {
                x = k.dp(35);
                if (state.equals("safe")) k.shield(c, on, k.dp(8), mid - size / 2, size);
                else k.icon(c, R.drawable.i_warn, k.dp(8), mid - size / 2, size, state.equals("plain") ? k.warn : k.muted);
                if (state.equals("safe") && blocked > 0) {
                    TextPaint p = pen(12, k.accent, true);
                    String n = String.valueOf(blocked);
                    c.drawText(n, x, mid - (p.ascent() + p.descent()) / 2, p);
                    x += p.measureText(n) + k.dp(7);
                } else {
                    x = k.dp(40);
                }
                if (state.equals("plain")) {
                    TextPaint p = pen(15, k.warn, false);
                    String s = m.core.say("Inte säker");
                    // The name of the site is worth more than the words, and the sign stands there all the same.
                    if (x + p.measureText(s) + k.dp(secret ? 34 : 8) + Math.min(p.measureText(text), k.dp(88)) <= end) {
                        c.drawText(s, x, mid - (p.ascent() + p.descent()) / 2, p);
                        x += p.measureText(s) + k.dp(8);
                    }
                }
                if (secret) {
                    k.icon(c, R.drawable.i_private, x, mid - k.dp(10), k.dp(20), k.muted);
                    x += k.dp(26);
                }
            }
            TextPaint p = pen(15, faint ? k.muted : k.text, false);
            CharSequence cut = TextUtils.ellipsize(text, p, Math.max(0, end - x), faint ? TextUtils.TruncateAt.END : TextUtils.TruncateAt.START);
            c.drawText(cut, 0, cut.length(), x, mid - (p.ascent() + p.descent()) / 2, p);
        }
    }

    private TextPaint pen(float size, int color, boolean strong) {
        TextPaint p = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        p.setTextSize(m.look.barSp(size));
        p.setTypeface(m.look.font(strong ? "sans-serif-medium" : "sans-serif"));
        p.setColor(color);
        return p;
    }

    /** The tabs button: a frame with their number, and the colour of the folder that the tab is in. */
    private final class Frame extends Key {
        private String count = "";
        private int dot;
        private float downX, downY;
        private final Runnable held = () -> Menu.quick(m, true);

        Frame() {
            super(Dock.this.m, 0, () -> Dock.this.m.lists.toggleTabs());
            // For a screen reader. A finger gets there sooner, see onTouchEvent.
            setOnLongClickListener(v -> {
                Menu.quick(m, false);
                return true;
            });
        }

        void show(Map<String, String> t, boolean over) {
            count = t.getOrDefault("count", "");
            boolean secret = m.root.screen() != null ? m.root.screen().secret() : Main.is(t, "private");
            if (over && secret != Main.is(t, "private")) for (String[] p : m.core.rows("tabs", secret ? 1 : 0, "")) if (p[0].equals("head")) count = p[1];
            String color = t.getOrDefault("color", "");
            dot = color.isEmpty() || over ? 0 : m.look.folder(Main.number(color), false);
            set(0, over ? m.look.accent : m.look.text);
            named(over ? m.core.say("Tillbaka till sidan") : m.core.say("Flikar, %1 öppna", count));
            Spoken.as(this, "android.widget.Button").action(m.core.say("Senaste flikar"), () -> Menu.quick(m, false));
        }

        @SuppressLint("ClickableViewAccessibility")
        @Override public boolean onTouchEvent(MotionEvent e) {
            int what = e.getActionMasked();
            if (what == MotionEvent.ACTION_DOWN) {
                downX = e.getX();
                downY = e.getY();
                postDelayed(held, 250);
            } else if (what != MotionEvent.ACTION_MOVE || Math.hypot(e.getX() - downX, e.getY() - downY) > ViewConfiguration.get(m).getScaledTouchSlop()) {
                removeCallbacks(held);
            }
            return super.onTouchEvent(e);
        }

        @Override protected void onDraw(Canvas c) {
            Look k = m.look;
            float x = getWidth() / 2f, y = getHeight() / 2f, high = k.dp(k.step > 0 ? 24 : 20) / 2f;
            float grow = high / k.dp(10), wide = Math.max(high, k.dp(6.4f * count.length() + 9) / 2f * grow);
            Paint p = pen(11, color, false);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(k.dp(1) * 1.8f);
            c.drawRoundRect(x - wide, y - high, x + wide, y + high, k.dp(6), k.dp(6), p);
            p.setStyle(Paint.Style.FILL);
            p.setTypeface(Typeface.DEFAULT_BOLD);
            p.setTextSize(k.dp(11) * grow);
            p.setTextAlign(Paint.Align.CENTER);
            c.drawText(count, x, y - (p.ascent() + p.descent()) / 2, p);
            if (dot == 0) return;
            float at = m.look.left ? x + wide : x - wide, up = y - high;
            p.setColor(k.bar);
            c.drawCircle(at, up, k.dp(6), p);
            p.setColor(dot);
            c.drawCircle(at, up, k.dp(4), p);
        }
    }

    /** What is left of the toolbar when it is folded: one button with the site's name. */
    private final class Slim extends View {
        Slim() {
            super(Dock.this.m);
            setVisibility(INVISIBLE);
            setOnClickListener(v -> m.root.unfold());
            setOnFocusChangeListener((v, on) -> {
                if (on) m.root.unfold();
            });
            setDefaultFocusHighlightEnabled(false);
            Spoken.as(this, "android.widget.Button");
        }

        @Override protected void onDraw(Canvas c) {
            Look k = m.look;
            TextPaint p = new TextPaint(k.pen(Look.SLIM, k.muted));
            p.setTextSize(Math.min(p.getTextSize(), k.dp(15)));
            float w = getWidth(), y = m.root.at.slimHigh / 2f, sign = "plain".equals(m.tab.get("state")) ? k.dp(18) : 0;
            CharSequence cut = TextUtils.ellipsize(row.pill.text, p, w * .8f, TextUtils.TruncateAt.START);
            float x = (w - p.measureText(cut, 0, cut.length()) - sign) / 2;
            if (sign > 0) k.icon(c, R.drawable.i_warn, x, y - k.dp(7), k.dp(14), k.warn);
            c.drawText(cut, 0, cut.length(), x + sign, y - (p.ascent() + p.descent()) / 2, p);
        }

        @Override public CharSequence getContentDescription() {
            return m.core == null ? null : m.core.say("Visa verktygsfältet");
        }
    }

    /** The line along the upper edge while a page loads. It only grows, and it moves nothing. */
    private final class Edge extends View {
        private float at;
        private final Paint paint = new Paint();
        private android.animation.ValueAnimator move;

        Edge() {
            super(Dock.this.m);
            setAlpha(0);
        }

        void to(int percent) {
            if (percent < 0) {
                if (move != null) move.cancel();
                animate().cancel();
                setAlpha(0);
                at = 0;
                return;
            }
            if (percent >= 100) {
                if (move != null) move.cancel();
                if (getAlpha() == 0) return;
                at = 1;
                invalidate();
                animate().alpha(0).setDuration(m.look.still() ? 0 : 200).withEndAction(() -> at = 0);
                return;
            }
            float next = Math.max(.1f, percent / 100f);
            if (at == 0 || getAlpha() < 1) {
                animate().cancel();
                at = Math.min(at, .1f);
                setAlpha(1);
            }
            if (next <= at) return;
            if (move != null) move.cancel();
            if (m.look.still()) at = next;
            else {
                move = android.animation.ValueAnimator.ofFloat(at, next);
                move.setDuration(200);
                move.setInterpolator(Look.EASE);
                move.addUpdateListener(v -> {
                    at = (float) v.getAnimatedValue();
                    invalidate();
                });
                move.start();
            }
            invalidate();
        }

        @Override protected void onDraw(Canvas c) {
            paint.setColor(m.look.accent);
            c.drawRect(0, 0, getWidth() * at, getHeight(), paint);
        }
    }
}
