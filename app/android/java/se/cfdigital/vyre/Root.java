package se.cfdigital.vyre;

import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.inputmethod.InputMethodManager;

/**
 * The whole window. From the back: the page, what stands in its place, a screen, the strip, the
 * toolbar, the message, the sheet and full-screen video. One function gives every one its place.
 */
final class Root extends ViewGroup implements Part {
    final Dock dock;
    final Strip strip;
    private final Main m;
    private final Note note;
    private final View status;
    private Screen screen;
    private Sheet sheet;
    private View full;
    private int top, bottom, side, keyboard;

    Root(Main m) {
        super(m);
        this.m = m;
        dock = new Dock(m);
        strip = new Strip(m);
        note = new Note(m);
        status = new View(m);
        addView(m.pages.view());
        addView(m.lists.over());
        addView(status);
        addView(strip);
        addView(dock);
        addView(note);
        strip.setVisibility(GONE);
        edges();
        colours();
    }

    // --------------------------------------------------------------- What lies over the page

    /** Null shows the page again. */
    void screen(Screen s) {
        if (s == screen) return;
        Screen old = screen;
        screen = s;
        if (old != null) {
            if (old.view() != null) removeView(old.view());
            old.closed();
        }
        if (s != null && s.view() != null) {
            addView(s.view(), 2);
            s.view().setAccessibilityPaneTitle(s.name());
        }
        boolean covered = s != null && s.view() != null;
        m.pages.view().setImportantForAccessibility(covered ? IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS : IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        strip.setVisibility(s != null && s.strip() ? VISIBLE : GONE);
        if (s != null) s.dock(dock);
        m.draw("bar");
        requestLayout();
    }

    Screen screen() {
        return screen;
    }

    Sheet sheet() {
        return sheet;
    }

    /** Called by Sheet.show and Sheet.close. */
    void sheet(Sheet s) {
        if (sheet != null) removeView(sheet);
        sheet = s;
        if (s != null) addView(s);
        requestLayout();
    }

    /** A message above the toolbar. Without an action the last two are null. */
    void note(String text, String action, Runnable act) {
        note.show(text, action, act);
    }

    /** Takes away everything that lies over the page: something from outside is on its way. */
    void clear() {
        if (full != null) m.pages.leaveFull();
        if (sheet != null) sheet.refuse();
        screen(null);
    }

    /** Full-screen video. Null ends it. */
    void full(View v) {
        if (full != null) removeView(full);
        full = v;
        if (v != null) addView(v);
        bars(v == null);
        requestLayout();
    }

    /** Stands in for the page while it is not ready. Pages asks for it when it shows one that has drawn nothing. */
    void card(String host, String title) {}

    /** The page on show has drawn. The card goes. */
    void ready() {}

    /** How far the page on show has loaded, 0 to 100, for the line on the toolbar. */
    void progress(int percent) {}

    /** The page on show has scrolled: the toolbar folds or unfolds. */
    void scrolled(int y, int before) {}

    /** A finger is on the page, or has left it. */
    void finger(boolean down) {}

    /** Game mode: nothing but the page, and the root leaves the insets alone. */
    boolean game() {
        return false;
    }

    /** Closes what lies on top. False when only the page is left. */
    boolean back() {
        if (full != null) {
            m.pages.leaveFull();
            return true;
        }
        if (sheet != null) {
            sheet.refuse();
            return true;
        }
        if (screen != null) {
            if (!screen.back()) screen(null);
            return true;
        }
        return false;
    }

    boolean key(KeyEvent e) {
        if (e.getKeyCode() == KeyEvent.KEYCODE_ESCAPE && e.getAction() == KeyEvent.ACTION_UP) return back();
        return false;
    }

    void keyboard(View field, boolean show) {
        InputMethodManager k = m.getSystemService(InputMethodManager.class);
        if (show) {
            field.requestFocus();
            field.post(() -> k.showSoftInput(field, 0));
        } else {
            k.hideSoftInputFromWindow(getWindowToken(), 0);
        }
    }

    // --------------------------------------------------------------- Orders

    @Override public boolean order(String[] p) {
        if (!p[0].equals("say")) return false;
        String command = Core.rest(p, 3);
        note(p[1], p.length > 2 && !p[2].isEmpty() ? p[2] : null, () -> m.core.turn(command));
        return true;
    }

    @Override public void draw(String what) {
        if (what.equals("app")) colours();
        if (screen == null) {
            if (!what.equals("tabs")) dock.page();
        } else {
            screen.draw(what);
            if (what.equals("app")) screen.dock(dock);
        }
        if (strip.getVisibility() == VISIBLE) strip.draw();
    }

    private void colours() {
        setBackgroundColor(m.look.page);
        status.setBackgroundColor(m.look.bar);
        bars(true);
        dock.colours();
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
        if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false);
        else setSystemUiVisibility(SYSTEM_UI_FLAG_LAYOUT_STABLE | SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    /** Android's bars: shown with the right colour of signs, or hidden. */
    private void bars(boolean show) {
        if (Build.VERSION.SDK_INT < 30) return;
        WindowInsetsController c = m.getWindow().getInsetsController();
        if (c == null) return;
        int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
        c.setSystemBarsAppearance(m.look.dark ? 0 : light, light);
        // With the behaviour that swipes show the bars for a moment, Back does not reach us.
        c.setSystemBarsBehavior(1);
        if (show) c.show(WindowInsets.Type.systemBars());
        else c.hide(WindowInsets.Type.systemBars());
    }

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
            top = e.top;
            bottom = e.bottom;
            side = Math.max(e.left, e.right);
            keyboard = in.getInsets(WindowInsets.Type.ime()).bottom;
            out.setInsets(edges, Insets.NONE).setInsets(WindowInsets.Type.ime(), Insets.NONE);
        } else {
            top = in.getSystemWindowInsetTop();
            bottom = in.getStableInsetBottom();
            keyboard = in.getSystemWindowInsetBottom() > bottom ? in.getSystemWindowInsetBottom() : 0;
            out.setSystemWindowInsets(Insets.NONE);
        }
        requestLayout();
        if (before > 0 && keyboard == 0 && screen != null) screen.keyboardClosed();
        return out.build();
    }

    @Override protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int w = r - l, h = b - t;
        int floor = h - Math.max(bottom, keyboard);
        int bar = floor - m.look.dp(52);
        dock.setPadding(side, 0, side, 0);
        place(dock, 0, bar, w, h);
        int above = strip.getVisibility() == VISIBLE ? bar - m.look.dp(48) : bar;
        place(strip, 0, above, w, bar);
        place(status, 0, 0, w, top);
        place(m.pages.view(), side, top, w - side, bar);
        place(m.lists.over(), side, 0, w - side, bar);
        if (screen != null && screen.view() != null) place(screen.view(), side, top, w - side, above);
        int gap = m.look.dp(8);
        note.measure(MeasureSpec.makeMeasureSpec(w - 2 * gap - 2 * side, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.AT_MOST));
        note.layout(side + gap, above - gap - note.getMeasuredHeight(), w - side - gap, above - gap);
        if (sheet != null) {
            sheet.setPadding(side, top, side, Math.max(bottom, keyboard));
            place(sheet, 0, 0, w, h);
        }
        if (full != null) place(full, 0, 0, w, h);
    }

    private static void place(View v, int l, int t, int r, int b) {
        v.measure(MeasureSpec.makeMeasureSpec(Math.max(0, r - l), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(Math.max(0, b - t), MeasureSpec.EXACTLY));
        v.layout(l, t, Math.max(l, r), Math.max(t, b));
    }
}
