package se.cfdigital.vyre;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.annotation.SuppressLint;
import android.annotation.TargetApi;
import android.content.pm.ActivityInfo;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Paint;
import android.graphics.Rect;
import android.os.Build;
import android.os.SystemClock;
import android.util.DisplayMetrics;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsAnimation;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityManager;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import java.util.List;

/**
 * The whole window. From the back: the page, what stands in its place, the card for one that is not
 * ready, a screen, the strip, the toolbar, the message, the sheet and full-screen video. Places
 * says where everything is, and this carries it out and moves what moves.
 */
@SuppressLint("ViewConstructor")
final class Root extends ViewGroup implements Part {
    final Dock dock;
    final Strip strip;
    final Places at = new Places();
    private final Main m;
    private final Note note;
    private final Card card;
    private final View status;
    private final Fold fold = new Fold();
    private Screen screen;
    /** The view of a screen that is on its way out. */
    private View old;
    private Sheet sheet;
    private Quick quick;
    private View full;
    private Key leave;
    private boolean game;
    /** The keyboard's height, and where it stands while it moves, in pixels above where it will stop. */
    private int keyboard;
    private float ride;
    private boolean moving, riding, bars = true;

    Root(Main m) {
        super(m);
        this.m = m;
        // The languages of VYRE are all written from the left, also on a phone that is not.
        setLayoutDirection(LAYOUT_DIRECTION_LTR);
        setMotionEventSplittingEnabled(false);
        DisplayMetrics d = m.getResources().getDisplayMetrics();
        at.dp = d.density;
        at.w = d.widthPixels;
        at.h = d.heightPixels;
        at.shorten = m.engine < 139;
        at.work();
        dock = new Dock(m);
        strip = new Strip(m);
        note = new Note(m);
        card = new Card(m);
        status = new View(m);
        addView(m.pages.view());
        addView(m.lists.over());
        addView(card);
        addView(status);
        addView(strip);
        addView(dock);
        addView(note);
        strip.setVisibility(GONE);
        // The toolbar is read before the page, or the whole page would have to be walked through.
        if (m.pages.view().getId() == NO_ID) m.pages.view().setId(generateViewId());
        if (m.lists.over().getId() == NO_ID) m.lists.over().setId(generateViewId());
        dock.setId(generateViewId());
        dock.setAccessibilityTraversalBefore(m.pages.view().getId());
        m.lists.over().setAccessibilityTraversalAfter(dock.getId());
        edges();
        if (Build.VERSION.SDK_INT >= 30) setWindowInsetsAnimationCallback(new Riding(at.shorten));
        colours();
    }

    // --------------------------------------------------------------- What lies over the page

    /** Null shows the page again. */
    void screen(Screen s) {
        if (s == screen) return;
        Screen before = screen;
        screen = s;
        if (before != null) {
            if (before.view() != null) out(before.view());
            before.closed();
            // What closed it may have opened something else.
            if (screen != s) return;
        }
        if (s != null) {
            whole();
            note.hide();
            if (s.view() != null) {
                addView(s.view(), indexOfChild(status));
                s.view().setAccessibilityPaneTitle(s.name());
                in(s.view());
            }
        }
        if (s != null) s.dock(dock);
        m.draw("bar");
        arrange();
        requestLayout();
        if (s == null && !isInTouchMode()) m.pages.view().requestFocus();
    }

    /** Fades in and rises a little. */
    private void in(View v) {
        if (m.look.still()) return;
        v.setAlpha(0);
        v.setTranslationY(m.look.dp(24));
        v.animate().alpha(1).translationY(0).setDuration(200).setInterpolator(Look.EASE);
    }

    private void out(View v) {
        v.animate().cancel();
        if (old != null) removeView(old);
        old = null;
        if (m.look.still() || !v.isLaidOut()) {
            removeView(v);
            return;
        }
        old = v;
        v.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        v.animate().alpha(0).setDuration(140).setInterpolator(Look.EASE).withEndAction(() -> {
            if (old == v) old = null;
            post(() -> removeView(v));
        });
    }

    Screen screen() {
        return screen;
    }

    Sheet sheet() {
        return sheet;
    }

    /** Called by Sheet.show and Sheet.close. The sheet takes its own view away when it has slid out. */
    void sheet(Sheet s) {
        quick(null);
        sheet = s;
        if (s != null) {
            focused = findFocus();
            addView(s);
            // Back goes to Android's keyboard first, and would leave the sheet.
            if (dock.writing() && !away) {
                writes = true;
                hid = SystemClock.uptimeMillis();
                keyboard(this, false);
            }
        } else {
            if (focused != null && !isInTouchMode()) focused.requestFocus();
            focused = null;
            // Another sheet may take its place.
            if (writes) post(() -> {
                if (sheet != null) return;
                writes = false;
                if (dock.writing()) dock.write();
            });
        }
        cover();
        requestLayout();
    }

    /** Where the keyboard or the screen reader stood before the sheet. */
    private View focused;
    /** The keyboard went away for a sheet and comes back after it. */
    private boolean writes;
    /** When that was. Android tells a moment later that it is gone, and then the sheet may be gone too. */
    private long hid = -10_000;

    /** The card of the last used tabs. Null takes it away. */
    void quick(Quick q) {
        if (quick == q) return;
        if (quick != null) quick.leave();
        quick = q;
        if (q != null) {
            if (q.held) {
                // The finger that opened it now belongs to the card, and the button lets go.
                long now = SystemClock.uptimeMillis();
                MotionEvent e = MotionEvent.obtain(now, now, MotionEvent.ACTION_CANCEL, 0, 0, 0);
                super.dispatchTouchEvent(e);
                e.recycle();
            }
            addView(q);
        }
        cover();
        requestLayout();
    }

    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        if (quick != null && quick.held) {
            quick.track(e);
            return true;
        }
        finger = screen == null || sheet != null ? -1 : e.getY();
        try {
            return super.dispatchTouchEvent(e);
        } finally {
            finger = -1;
        }
    }

    /** Where the finger is that the list just now does something for, or -1, and where it was for the message on show. */
    private float finger = -1, under = -1;

    /** A message above the toolbar. Without an action the last two are null. */
    void note(String text, String action, Runnable act) {
        if (note.getVisibility() != VISIBLE || under < 0) under = finger;
        note.show(text, action, act);
        requestLayout();
    }

    /** Takes away everything that lies over the page: something from outside is on its way. */
    void clear() {
        if (full != null) m.pages.leaveFull();
        quick(null);
        if (sheet != null) sheet.take();
        screen(null);
    }

    /** The start page or "did not open" lay over the page when the reach was last worked out. */
    private boolean lies;

    /** What lies over the page is all that a screen reader and a keyboard can reach. */
    private void cover() {
        boolean over = sheet != null || quick != null, covered = screen != null && screen.view() != null;
        lies = m.lists.over().getVisibility() == VISIBLE;
        for (int i = 0; i < getChildCount(); i++) {
            View v = getChildAt(i);
            if (v == note || v == card || v == old) continue;
            boolean top = v == sheet || v == quick || v == full;
            boolean page = v == m.pages.view() || v == m.lists.over();
            // The page that did not open may still be there, under the words about it.
            boolean hide = !top && (over || full != null || page && covered || v == m.pages.view() && lies);
            v.setImportantForAccessibility(hide ? IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS : IMPORTANT_FOR_ACCESSIBILITY_AUTO);
            if (v instanceof ViewGroup) ((ViewGroup) v).setDescendantFocusability(hide ? FOCUS_BLOCK_DESCENDANTS : FOCUS_AFTER_DESCENDANTS);
        }
        m.backs();
    }

    /** True when nothing but the page is there, so that Back is the page's. */
    boolean clean() {
        return full == null && sheet == null && quick == null && screen == null && !game;
    }

    // --------------------------------------------------------------- Full screen and games

    /** Full-screen video. Null ends it. */
    void full(View v) {
        if (full != null) removeView(full);
        if (leave != null) removeView(leave);
        leave = null;
        if (v == null && full != null) note.hide();
        full = v;
        if (v != null) {
            quick(null);
            if (sheet != null) sheet.take();
            v.setBackgroundColor(Color.BLACK);
            addView(v);
            // A page can draw a toolbar of its own with any name in it.
            note.bringToFront();
            String host = m.tab.getOrDefault("host", "");
            note((host.isEmpty() ? m.core.say("Sidan visas i helskärm") : m.core.say("%1 visas i helskärm", host)) + "\n" + m.core.say("Gå tillbaka för att avsluta."), null, null);
            if (spoken()) {
                leave = new Key(m, R.drawable.i_close, () -> m.pages.leaveFull());
                leave.set(R.drawable.i_close, Color.WHITE);
                leave.setBackground(m.look.shape(0x99000000, 24));
                addView(leave.named(m.core.say("Avsluta helskärm")));
            }
        }
        alone();
    }

    /** Game mode: nothing but the page. Its size never changes, so the insets are left alone. */
    boolean game() {
        return game;
    }

    private void game(boolean on) {
        if (game == on) return;
        game = on;
        if (on) {
            screen(null);
            note(m.core.say("Spelläge. Gå tillbaka två gånger för att lämna."), null, null);
        } else {
            note.hide();
        }
        // The phone stays the way it is held, as a game often is played by tilting it.
        m.setRequestedOrientation(on ? ActivityInfo.SCREEN_ORIENTATION_LOCKED : ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
        alone();
    }

    private void leaveGame() {
        m.core.turn(Core.line("game", m.tab.get("id"), 0));
        // The core may have lost the tab, and nobody must be caught here.
        game(false);
    }

    private long asked = -10_000;

    /** The first Back asks and the second, soon after, leaves. */
    private void backInGame() {
        bars(false);
        long now = SystemClock.uptimeMillis();
        if (now - asked < 4000) {
            asked = -10_000;
            leaveGame();
            return;
        }
        asked = now;
        note(m.core.say("Spelläget är på"), m.core.say("Lämna"), this::leaveGame);
    }

    private void alone() {
        whole();
        at.alone = game || full != null;
        Window w = m.getWindow();
        if (at.alone) w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else w.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        WindowManager.LayoutParams p = w.getAttributes();
        p.layoutInDisplayCutoutMode = at.alone ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT;
        w.setAttributes(p);
        bars(!at.alone);
        cover();
        arrange();
        requestLayout();
    }

    // --------------------------------------------------------------- The card for a page that is not ready

    private final Runnable late = this::ready;

    /** Stands in for the page while it is not ready. Pages asks for it when it shows one that has drawn nothing. */
    void card(String host, String title) {
        card.set(host, title);
        card.animate().cancel();
        card.setAlpha(1);
        card.setTranslationX(0);
        card.setVisibility(VISIBLE);
        removeCallbacks(late);
        postDelayed(late, 10_000);
    }

    /** The page on show has drawn. The card goes. */
    void ready() {
        removeCallbacks(late);
        // While a finger moves it, it is the neighbour's.
        if (card.getVisibility() == GONE || sliding) return;
        if (m.look.still()) card.setVisibility(GONE);
        else card.animate().alpha(0).setDuration(120).setInterpolator(Look.EASE).withEndAction(() -> card.setVisibility(GONE));
    }

    // --------------------------------------------------------------- The neighbour tab

    private boolean sliding, limit;
    private String beside = "";
    private boolean loaded;
    private Spring spring;

    /** A finger has begun to move the page sideways. False when it is busy moving by itself. */
    boolean slides() {
        if (sliding || !clean()) return false;
        sliding = true;
        beside = null;
        limit = false;
        return true;
    }

    /** The page follows the finger, and the neighbour comes in beside it. At the ends it only gives a little. */
    void slide(float dx) {
        if (spring != null) return;
        String next = m.tab.getOrDefault(dx < 0 ? "next" : "prev", "");
        if (!next.equals(beside)) {
            beside = next;
            limit = false;
            removeCallbacks(late);
            card.animate().cancel();
            card.setVisibility(next.isEmpty() ? GONE : VISIBLE);
            card.setAlpha(1);
            if (!next.isEmpty()) {
                var t = m.core.card("tab", next);
                card.set(t.getOrDefault("host", ""), t.getOrDefault("title", ""));
                loaded = false;
                for (String[] p : m.core.rows("tabs", Main.is(t, "private") ? 1 : 0, "")) if (p[0].equals("tab") && p[1].equals(next)) loaded = p[5].contains("l");
            }
        }
        float w = at.page.w(), end = m.look.dp(48);
        float x = next.isEmpty() ? Math.signum(dx) * end * (1 - (float) Math.exp(-Math.abs(dx) / (2 * end))) : Math.max(-w, Math.min(w, dx));
        boolean past = next.isEmpty() ? Math.abs(dx) > end : Math.abs(dx) > .3f * w;
        if (past != limit) {
            limit = past;
            if (past || !next.isEmpty()) m.look.feel(this, next.isEmpty() ? Look.NO : Look.LIMIT);
        }
        aside(x);
    }

    private void aside(float x) {
        m.pages.view().setTranslationX(x);
        m.lists.over().setTranslationX(x);
        float w = at.page.w() + m.look.dp(16);
        card.setTranslationX(x < 0 ? x + w : x - w);
    }

    /** The finger has let go. */
    void slid(float dx, float speed) {
        if (!sliding || spring != null) return;
        float w = at.page.w(), from = m.pages.view().getTranslationX();
        String to = beside == null ? "" : beside;
        boolean goes = !to.isEmpty() && speed * dx >= 0 && (Math.abs(dx) > .3f * w || Math.abs(speed) > m.look.dp(600));
        float end = goes ? Math.signum(from) * (w + m.look.dp(16)) : 0;
        if (m.look.still()) {
            settled(goes, to);
            return;
        }
        spring = new Spring(from, end, to.isEmpty() ? 0 : speed, .32f, this::aside, () -> settled(goes, to));
    }

    private void settled(boolean goes, String to) {
        spring = null;
        sliding = false;
        aside(0);
        card.setTranslationX(0);
        if (!goes) {
            card.setVisibility(GONE);
            return;
        }
        // A page that is there already has at most a moment to draw itself again.
        postDelayed(late, loaded ? 400 : 10_000);
        m.core.turn(Core.line("show", to));
    }

    // --------------------------------------------------------------- Folding

    private final Runnable settle = this::settle;
    private ValueAnimator folding;
    private int stands;
    private String shown = "";
    private boolean loads;

    /** How far the page on show has loaded, 0 to 100, for the line on the toolbar. */
    void progress(int percent) {
        // The core knows when it is done.
        if (Main.is(m.tab, "loading")) dock.progress(Math.min(99, percent));
    }

    @SuppressWarnings("deprecation")
    private boolean folds() {
        if (!clean() || keyboard > 0 || sliding || !Main.is(m.app, "slim") || spoken()) return false;
        Web w = m.pages.front();
        // A page that hardly scrolls gives nothing back for the movement.
        return w != null && w.getContentHeight() * w.getScale() > 1.3f * at.page.h();
    }

    /** The page on show has scrolled: the toolbar folds or unfolds. */
    void scrolled(int y, int before) {
        stands = y;
        if (!folds() || folding != null) return;
        if (fold.scrolled(y, y - before, m.pages.front().most(), at.fold, at.dp, SystemClock.uptimeMillis())) arrange();
        moved();
        removeCallbacks(settle);
        postDelayed(settle, 160);
    }

    /** A finger is on the page, or has left it. */
    void finger(boolean down) {
        fold.finger(down);
        removeCallbacks(settle);
        if (down) catchFold();
        else postDelayed(settle, 160);
    }

    /** Stops the toolbar where it is. Not told to forget it first, the animation would take this for its end. */
    private void catchFold() {
        ValueAnimator a = folding;
        folding = null;
        if (a != null) a.cancel();
    }

    /** The whole toolbar at once: another page, a screen or another window. */
    private void whole() {
        removeCallbacks(settle);
        catchFold();
        fold.open();
    }

    private void settle() {
        float end = folds() ? fold.rest(stands, m.pages.front().most()) : 0;
        if (end >= 0) foldTo(end);
    }

    /** The whole toolbar again. */
    void unfold() {
        // The page may have been scrolling until just now, and then it has been decided for the thin one.
        removeCallbacks(settle);
        foldTo(0);
    }

    private void foldTo(float end) {
        catchFold();
        if (fold.at == end || m.look.still()) {
            rested(end);
            return;
        }
        ValueAnimator a = ValueAnimator.ofFloat(fold.at, end);
        folding = a;
        a.setDuration(120);
        a.setInterpolator(Look.EASE);
        a.addUpdateListener(v -> {
            if (folding != a) return;
            fold.at = (float) v.getAnimatedValue();
            moved();
        });
        a.addListener(new AnimatorListenerAdapter() {
            @Override public void onAnimationEnd(Animator x) {
                if (folding != a) return;
                folding = null;
                rested(end);
            }
        });
        a.start();
    }

    private void rested(float end) {
        if (fold.rested(end)) arrange();
        moved();
    }

    /** Puts everything that moves without a new layout where it belongs just now. */
    private void moved() {
        dock.fold(fold.at);
        float down = fold.at * at.fold + ride;
        dock.setTranslationY(down);
        note.setTranslationY(down);
        strip.setTranslationY(ride);
        if (screen != null && screen.view() != null && riding) screen.view().setTranslationY(ride);
    }

    /** A screen that comes up with the keyboard covers the page all the way, and not only from its own edge. */
    @Override protected boolean drawChild(Canvas c, View v, long time) {
        if (screen != null && v == screen.view() && v.getTranslationY() > 0) {
            paper.setColor(m.look.page);
            paper.setAlpha(Math.round(255 * v.getAlpha()));
            c.drawRect(v.getLeft(), v.getTop(), v.getRight(), v.getTop() + v.getTranslationY(), paper);
        }
        return super.drawChild(c, v, time);
    }

    private final Paint paper = new Paint();

    // --------------------------------------------------------------- Back

    /** Closes what lies on top. False when only the page is left. */
    boolean back() {
        if (full != null) {
            bars(false);
            m.pages.leaveFull();
            return true;
        }
        if (quick != null) {
            quick(null);
            return true;
        }
        if (sheet != null) {
            sheet.refuse();
            return true;
        }
        if (game) {
            backInGame();
            return true;
        }
        if (screen != null) {
            Screen s = screen;
            if (!s.back()) {
                if (screen == s) screen(null);
            } else if (screen == s && s.view() != null && s.view().getAlpha() < 1) {
                // Only something in it has ended, and the gesture had already moved all of it.
                s.view().animate().translationY(0).alpha(1).setDuration(m.look.still() ? 0 : 120).setInterpolator(Look.EASE);
            }
            return true;
        }
        return false;
    }

    /** The gesture of Back is on its way, 0 to 1, and what it would close shows that. */
    void lean(float part) {
        if (sheet != null) sheet.lean(part);
        else if (screen != null && screen.view() != null && !dock.writing() && full == null && quick == null) {
            View v = screen.view();
            v.animate().cancel();
            v.setTranslationY(part * m.look.dp(24));
            v.setAlpha(1 - .4f * part);
        }
    }

    boolean key(KeyEvent e) {
        if (game && KeyEvent.isGamepadButton(e.getKeyCode())) {
            // Android makes Back of the B button when nobody has taken it.
            if (m.pages.front() != null) m.pages.front().dispatchKeyEvent(e);
            return true;
        }
        return Keys.press(m, e);
    }

    // --------------------------------------------------------------- The keyboard

    void keyboard(View field, boolean show) {
        InputMethodManager k = m.getSystemService(InputMethodManager.class);
        if (show) {
            away = false;
            wanted = SystemClock.uptimeMillis();
            writer = field;
            raise(field);
        } else {
            writer = null;
            k.hideSoftInputFromWindow(getWindowToken(), 0);
        }
    }

    /** When VYRE last asked for the keyboard, and for which field. Null when it has been sent away since. */
    private long wanted = -10_000;
    private View writer;

    private void raise(View field) {
        InputMethodManager k = m.getSystemService(InputMethodManager.class);
        field.requestFocus();
        // The window may not have the focus yet, just after a start.
        field.post(() -> {
            if (field.hasWindowFocus()) k.showSoftInput(field, 0);
            else field.getViewTreeObserver().addOnWindowFocusChangeListener(new android.view.ViewTreeObserver.OnWindowFocusChangeListener() {
                @Override public void onWindowFocusChanged(boolean has) {
                    if (!has) return;
                    field.getViewTreeObserver().removeOnWindowFocusChangeListener(this);
                    if (field.isFocused()) k.showSoftInput(field, 0);
                }
            });
        });
    }

    /** Its height, with what is under it. */
    int keyboard() {
        return keyboard;
    }

    private boolean inSheet() {
        return sheet != null && sheet.findFocus() instanceof EditText;
    }

    /** VYRE's own fields ride on the keyboard. The page gets its new height when the keyboard has stopped, once. */
    @TargetApi(30)
    private final class Riding extends WindowInsetsAnimation.Callback {
        Riding(boolean stop) {
            super(stop ? DISPATCH_MODE_STOP : DISPATCH_MODE_CONTINUE_ON_SUBTREE);
        }

        @Override public void onPrepare(WindowInsetsAnimation a) {
            if ((a.getTypeMask() & WindowInsets.Type.ime()) == 0) return;
            moving = true;
            riding = dock.writing();
        }

        @Override public WindowInsetsAnimation.Bounds onStart(WindowInsetsAnimation a, WindowInsetsAnimation.Bounds bounds) {
            if (moving) riding |= dock.writing();
            return bounds;
        }

        @Override public WindowInsets onProgress(WindowInsets now, List<WindowInsetsAnimation> all) {
            if (moving) {
                int height = Math.max(at.bottom, now.getInsets(WindowInsets.Type.ime()).bottom);
                float y = Math.max(at.bottom, keyboard) - height;
                ride = riding && !m.look.still() ? y : 0;
                if (inSheet()) sheet.ride(y);
                moved();
            }
            return now;
        }

        @Override public void onEnd(WindowInsetsAnimation a) {
            if ((a.getTypeMask() & WindowInsets.Type.ime()) == 0) return;
            moving = false;
            ride = 0;
            moved();
            riding = false;
            if (sheet != null) sheet.ride(0);
            requestLayout();
        }
    }

    // --------------------------------------------------------------- Orders

    @Override public boolean order(String[] p) {
        if (p[0].equals("game")) {
            game(p.length > 1 && p[1].equals("1"));
            return true;
        }
        if (!p[0].equals("say")) return false;
        String command = Core.rest(p, 3);
        note(p[1], p.length > 2 && !p[2].isEmpty() ? p[2] : null, () -> m.core.turn(command));
        return true;
    }

    @Override public void draw(String what) {
        if (what.equals("app")) colours();
        String state = m.tab.getOrDefault("state", "start"), id = m.tab.getOrDefault("id", "");
        boolean begins = Main.is(m.tab, "loading"), other = !id.equals(shown);
        if (other || begins != loads) {
            // Another tab's line says nothing about this one.
            if (other) dock.progress(-1);
            if (begins) dock.progress(0);
            else if (!other) dock.progress(100);
            shown = id;
            loads = begins;
            // Another page, or a new load: the address is worth seeing.
            if (fold.at > 0 || fold.slim) unfold();
            // A keyboard goes on to the page that was asked for, and does not stand left in the toolbar.
            if (begins && clean() && !isInTouchMode() && m.pages.front() != null) m.pages.front().requestFocus();
        }
        if ((state.equals("start") || state.equals("wrong")) && !sliding) ready();
        if (screen == null) {
            if (!what.equals("tabs")) dock.page();
        } else {
            screen.draw(what);
            if (what.equals("app") && screen != null) screen.dock(dock);
        }
        arrange();
        if (strip.getVisibility() == VISIBLE && (what.equals("tabs") || what.equals("app"))) strip.draw();
        m.backs();
    }

    /** What decides the places may have changed. */
    void arrange() {
        boolean own = dock.writing(), row = screen != null && screen.strip() && !own, seen = screen != null && screen.view() == null;
        // The whole toolbar comes back behind a keyboard, but the page gets one new height and not two. WebView looks for the
        // field that is written in only at the first, and then the keyboard is not there yet.
        boolean slim = fold.slim || at.slim && keyboard > at.bottom + at.high, picks = dock.choosing();
        boolean same = at.ours == own && at.strip == row && at.seen == seen && at.slim == slim && at.picks == picks && at.leftHand == m.look.left && at.extra == dock.extra();
        same &= lies == (m.lists.over().getVisibility() == VISIBLE);
        at.ours = own;
        at.strip = row;
        at.seen = seen;
        at.slim = slim;
        at.picks = picks;
        at.leftHand = m.look.left;
        at.extra = dock.extra();
        strip.setVisibility(row ? VISIBLE : GONE);
        dock.setVisibility(at.alone ? GONE : VISIBLE);
        boolean start = m.lists.over().getVisibility() == VISIBLE, covered = screen != null && screen.view() != null;
        int edge = covered || start ? m.look.page : m.look.bar;
        // The landscape goes all the way up behind Android's signs.
        status.setBackgroundColor(start && !covered ? 0 : edge);
        setBackgroundColor(at.alone ? Color.BLACK : edge);
        // Beside it too, behind a camera and Android's buttons, but not when a list lies between them.
        ((ViewGroup) m.lists.over()).setClipToPadding(covered);
        if (!same) {
            moved();
            requestLayout();
            cover();
        }
    }

    private void colours() {
        at.dp = m.getResources().getDisplayMetrics().density;
        bars(!at.alone);
        dock.colours();
        if (Build.VERSION.SDK_INT >= 33) m.setRecentsScreenshotEnabled(!m.look.secret);
        else if (m.look.secret) m.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        else m.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
    }

    /** A screen reader is on that is used by touching around, so nothing may move away by itself. */
    boolean spoken() {
        return m.getSystemService(AccessibilityManager.class).isTouchExplorationEnabled();
    }

    // --------------------------------------------------------------- Edges and places

    @SuppressWarnings("deprecation")
    private void edges() {
        Window w = m.getWindow();
        // Android makes it when somebody asks, and gives no controller for the bars before that.
        w.getDecorView();
        w.setStatusBarColor(Color.TRANSPARENT);
        w.setNavigationBarColor(Color.TRANSPARENT);
        w.setNavigationBarContrastEnforced(false);
        w.setStatusBarContrastEnforced(false);
        if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false);
    }

    /** F11: Android's bars away, and back. */
    void wide() {
        bars(!bars);
    }

    /** Android's bars: shown with the right colour of signs, or hidden. */
    @SuppressWarnings("deprecation")
    private void bars(boolean show) {
        bars = show;
        if (Build.VERSION.SDK_INT < 30) {
            int light = m.look.dark ? 0 : SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            setSystemUiVisibility(SYSTEM_UI_FLAG_LAYOUT_STABLE | SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | light
                    | (show ? 0 : SYSTEM_UI_FLAG_FULLSCREEN | SYSTEM_UI_FLAG_HIDE_NAVIGATION | SYSTEM_UI_FLAG_IMMERSIVE));
            return;
        }
        WindowInsetsController c = m.getWindow().getInsetsController();
        if (c == null) return;
        int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
        c.setSystemBarsAppearance(m.look.dark ? 0 : light, light);
        // With the behaviour that swipes show the bars for a moment, Back does not reach us.
        c.setSystemBarsBehavior(1);
        if (show) c.show(WindowInsets.Type.systemBars());
        else c.hide(WindowInsets.Type.systemBars());
    }

    private final Runnable hideAgain = () -> {
        if (at.alone) bars(false);
    };

    /**
     * The insets are used here and passed on as nothing. Consumed ones would leave WebView with
     * the values it had before.
     */
    @SuppressWarnings("deprecation")
    @Override public WindowInsets onApplyWindowInsets(WindowInsets in) {
        int before = keyboard;
        WindowInsets.Builder out = new WindowInsets.Builder(in);
        if (Build.VERSION.SDK_INT >= 30) {
            int edges = WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout();
            Insets e = in.getInsets(edges);
            at.left = e.left;
            at.top = e.top;
            at.right = e.right;
            at.bottom = e.bottom;
            keyboard = in.getInsets(WindowInsets.Type.ime()).bottom;
            out.setInsets(edges, Insets.NONE);
            // A new WebView draws round the keyboard by itself, but only one that it is meant for.
            if (at.shorten || dock.writing() || inSheet()) out.setInsets(WindowInsets.Type.ime(), Insets.NONE);
            removeCallbacks(hideAgain);
            if (at.alone && in.isVisible(WindowInsets.Type.statusBars())) postDelayed(hideAgain, 3000);
        } else {
            at.left = in.getSystemWindowInsetLeft();
            at.top = in.getSystemWindowInsetTop();
            at.right = in.getSystemWindowInsetRight();
            at.bottom = Math.min(in.getStableInsetBottom(), in.getSystemWindowInsetBottom());
            keyboard = in.getSystemWindowInsetBottom() > in.getStableInsetBottom() ? in.getSystemWindowInsetBottom() : 0;
            out.setSystemWindowInsets(Insets.NONE);
        }
        requestLayout();
        if (keyboard > 0 && fold.at > 0) unfold();
        if (keyboard != before) arrange();
        // It is also gone for a moment when the phone is turned, and when something else lies over VYRE.
        boolean put = before > 0 && keyboard == 0 && hasWindowFocus() && SystemClock.uptimeMillis() - turned > 1000;
        long now = SystemClock.uptimeMillis();
        // Android also takes back a keyboard that it has just begun to show. Nobody is that fast, so it is asked for again.
        boolean early = now - wanted < 500;
        if (put && (early || now - hid < 1000)) {
            put = false;
            hid = -10_000;
            if (early && writer != null && writer.isFocused()) raise(writer);
        }
        if (keyboard > 0 || put) away = put;
        if (put && screen != null && sheet == null) screen.keyboardClosed();
        return out.build();
    }

    private long turned = -10_000;
    /** The user has put the keyboard away. */
    private boolean away;

    /** The window is about to get another size, or the phone another text size. */
    void turning() {
        turned = SystemClock.uptimeMillis();
    }

    @Override public void onWindowFocusChanged(boolean has) {
        super.onWindowFocusChanged(has);
        // Back from somewhere else in the middle of a word.
        if (has && dock.writing() && sheet == null && keyboard == 0 && !away) dock.write();
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        at.w = w;
        at.h = h;
        boolean low = at.low, wide = at.wide;
        at.work();
        if (oldW == 0 && low == at.low && wide == at.wide) return;
        whole();
        post(() -> {
            if (screen == null) dock.page();
            else screen.dock(dock);
            moved();
        });
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        // A page is not made shorter before the keyboard has come all the way up.
        at.keyboard = inSheet() || moving && !dock.writing() ? 0 : keyboard;
        at.work();
        // These look in Places for more than their own size, and would otherwise keep what they have.
        for (int i = 0; i < getChildCount(); i++) {
            View v = getChildAt(i);
            if (v == dock || v == strip || v instanceof Sheet || v instanceof Quick) v.forceLayout();
        }
        place(m.pages.view(), at.page);
        m.lists.over().setPadding(at.left, 0, at.right, 0);
        place(m.lists.over(), at.over);
        place(card, at.page);
        place(status, at.status);
        if (old != null) old.layout(old.getLeft(), old.getTop(), old.getRight(), old.getBottom());
        if (screen != null && screen.view() != null) place(screen.view(), at.screen);
        place(strip, at.folders);
        place(dock, at.dock);
        note.measure(MeasureSpec.makeMeasureSpec(at.note.w(), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(at.note.h(), MeasureSpec.AT_MOST));
        // In full screen it is at the top, under the button if there is one, as films have theirs at the bottom.
        int y = full != null ? at.note.t + m.look.dp(leave == null ? 16 : 72) : at.note.b - note.getMeasuredHeight();
        // Over the finger it would take the next touch at the same place, and that one is for the next row.
        if (full == null && under > y - m.look.dp(8) && under < at.note.b) y = Math.max(at.note.t, Math.round(under) - m.look.dp(36) - note.getMeasuredHeight());
        note.layout(at.note.l, y, at.note.r, y + note.getMeasuredHeight());
        for (int i = 0; i < getChildCount(); i++) {
            View v = getChildAt(i);
            if (v instanceof Sheet || v instanceof Quick || v == full) place(v, 0, 0, at.w, at.h);
        }
        if (leave != null) place(leave, at.w - m.look.dp(64), m.look.dp(16), at.w - m.look.dp(16), m.look.dp(64));
        List<Rect> mine = List.of();
        // In a game the sides are the game's, as far as Android allows: 200 dp of each.
        if (game) mine = List.of(new Rect(0, at.h - m.look.dp(200), m.look.dp(48), at.h), new Rect(at.w - m.look.dp(48), at.h - m.look.dp(200), at.w, at.h));
        setSystemGestureExclusionRects(mine);
    }

    private static void place(View v, Places.Box b) {
        place(v, b.l, b.t, b.r, b.b);
    }

    private static void place(View v, int l, int t, int r, int b) {
        v.measure(MeasureSpec.makeMeasureSpec(r - l, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(b - t, MeasureSpec.EXACTLY));
        v.layout(l, t, r, b);
    }
}
