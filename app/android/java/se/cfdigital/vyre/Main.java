package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.annotation.TargetApi;
import android.app.Activity;
import android.app.ActivityManager;
import android.app.LocaleManager;
import android.app.UiModeManager;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.LocaleList;
import android.os.Looper;
import android.util.Log;
import android.view.KeyEvent;
import android.view.KeyboardShortcutGroup;
import android.view.Window;
import android.webkit.WebView;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;
import android.window.SystemOnBackInvokedCallbacks;
import java.util.List;
import java.util.Map;

/** The only activity. It joins the parts and carries the core's orders to the one they are for. */
public final class Main extends Activity {
    Look look;
    Core core;
    Pages pages;
    Lists lists;
    Root root;
    /** The tab on show, read again before every drawing of the toolbar. See view `tab` in views.blood. */
    Map<String, String> tab = Map.of();
    /** The choices that parts need to know at once. See view `app`. */
    Map<String, String> app = Map.of();
    /** The number of the WebView version. */
    int engine;
    /** VYRE's own choice of language has been given to Android too, so Android's is no longer the phone's. */
    boolean speaks;

    /** Longer than this is no address and no search. */
    private static final int LONG = 8000;

    private final Handler clock = new Handler(Looper.getMainLooper());
    private final Runnable tick = this::tick;
    private Test test;
    /** What another app asked for, as long as nothing has been done with it. */
    private Intent waits;
    /** Nobody sees VYRE. */
    boolean unseen;

    @SuppressWarnings("deprecation")
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        look = new Look(this);
        // An activity that Android rebuilds, or opens again from the list of apps, has already seen its intent.
        if (state != null) waits = state.getParcelable("waits");
        else if ((getIntent().getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) == 0) waits = getIntent();
        // Some links make Android start over in the middle of everything, and that is not the user starting VYRE either.
        core = new Core(this, state != null || Core.ran() && !Intent.ACTION_MAIN.equals(getIntent().getAction()));
        // Pages are told the theme that stands when they are made.
        app = core.card("app");
        theme();
        if (Pages.missing(this)) {
            look.read(false, is(app, "left"));
            setContentView(Wrong.noEngine(this));
            return;
        }
        String version = WebView.getCurrentWebViewPackage().versionName;
        engine = number(version.split("\\.")[0]);
        pages = new Pages(this);
        lists = new Lists(this);
        root = new Root(this);
        setContentView(root);
        core.start();
        if (waits != null) take(waits);
        waits = null;
        if (Test.wanted(this)) test = new Test(this);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (root != null) take(intent);
        else if (intent.getAction() != null && !intent.getAction().equals(Intent.ACTION_MAIN)) waits = intent;
    }

    /** Without WebView nothing can be done with a link. Any other has been opened, and Android would hand it over once more. */
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        if (waits != null) out.putParcelable("waits", waits);
    }

    /** What another app or a shortcut asks for. Everything in it can be made up, so the core looks at it as typed text. */
    private void take(Intent i) {
        try {
            String what = i.getAction() == null ? "" : i.getAction(), text = "", how = "outside";
            switch (what) {
                case Intent.ACTION_VIEW:
                    Uri link = i.getData();
                    if (link == null || !"https".equalsIgnoreCase(link.getScheme()) && !"http".equalsIgnoreCase(link.getScheme())) return;
                    text = link.toString();
                    break;
                case Intent.ACTION_SEND: text = said(i, Intent.EXTRA_TEXT); how = "shared"; break;
                case Intent.ACTION_PROCESS_TEXT: text = said(i, Intent.EXTRA_PROCESS_TEXT); break;
                case Intent.ACTION_WEB_SEARCH: text = said(i, android.app.SearchManager.QUERY); break;
                case "se.cfdigital.vyre.TAB": case "se.cfdigital.vyre.PRIVATE": break;
                default: return;
            }
            root.clear();
            if (what.startsWith("se.")) lists.newTab(what.endsWith("PRIVATE"));
            else if (text.isEmpty()) lists.newTab(false);
            else core.turn(Core.line("open", text, how));
        } catch (RuntimeException e) {
            Log.w("VYRE", "An intent that could not be read");
        }
    }

    private static String said(Intent i, String name) {
        CharSequence s = i.getCharSequenceExtra(name);
        String text = s == null ? "" : s.toString().trim();
        return text.substring(0, Math.min(text.length(), LONG));
    }

    /** One order from the core. */
    void order(String[] p) {
        switch (p[0]) {
            case "draw": draw(p[1]); break;
            case "save": core.save(); break;
            case "leave": moveTaskToBack(true); break;
            default: if (!pages.order(p) && !root.order(p) && !lists.order(p)) Log.w("VYRE", "Nobody took the order " + p[0]);
        }
        if (test != null) test.changed();
    }

    /** Tells every part that something has changed. The topics are in Part. */
    void draw(String what) {
        if (what.equals("app")) {
            core.forgetTexts();
            app = core.card("app");
            theme();
            language();
        }
        if (what.equals("app") || what.equals("bar") || what.equals("page")) {
            tab = core.card("tab", 0);
            boolean secret = root.screen() == null ? is(tab, "private") : root.screen().secret();
            if (what.equals("app") || look.secret != secret) {
                look.read(secret, is(app, "left"));
                what = "app";
            }
        }
        pages.draw(what);
        lists.draw(what);
        root.draw(what);
    }

    /** The theme is also Android's for this app, so pages and the window that is seen at a start follow it. */
    @SuppressWarnings("deprecation")
    private void theme() {
        String want = app.getOrDefault("theme", "auto");
        Configuration now = getResources().getConfiguration();
        if (Build.VERSION.SDK_INT >= 31) {
            if (want.equals(themed)) return;
            themed = want;
            int mode = want.equals("mörkt") ? UiModeManager.MODE_NIGHT_YES : want.equals("ljust") ? UiModeManager.MODE_NIGHT_NO : UiModeManager.MODE_NIGHT_AUTO;
            getSystemService(UiModeManager.class).setApplicationNightMode(mode);
            return;
        }
        int phone = android.content.res.Resources.getSystem().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
        boolean dark = want.equals("mörkt") || want.equals("auto") && phone == Configuration.UI_MODE_NIGHT_YES;
        int mode = dark ? Configuration.UI_MODE_NIGHT_YES : Configuration.UI_MODE_NIGHT_NO;
        if ((now.uiMode & Configuration.UI_MODE_NIGHT_MASK) == mode) return;
        Configuration c = new Configuration(now);
        c.uiMode = c.uiMode & ~Configuration.UI_MODE_NIGHT_MASK | mode;
        getResources().updateConfiguration(c, getResources().getDisplayMetrics());
        getTheme().rebase();
        if (root != null) getWindow().getDecorView().dispatchConfigurationChanged(c);
    }

    private String themed = "", given;

    /** The language too, from Android 13 on: Android's own page for VYRE shows it, and sites are asked for it. */
    private void language() {
        if (Build.VERSION.SDK_INT < 33) return;
        String want = app.getOrDefault("choice", "auto");
        LocaleManager l = getSystemService(LocaleManager.class);
        LocaleList has = l.getApplicationLocales();
        // Every choice made here is given to Android at once, so another one there was made there.
        boolean there = want.equals(given) || given == null && !has.isEmpty();
        given = want;
        String said = has.isEmpty() ? "auto" : has.get(0).getLanguage().equals("in") ? "id" : has.get(0).getLanguage();
        if (there && !said.equals(want)) {
            core.turn(Core.line("set", "språk", said));
            return;
        }
        boolean own = !want.equals("auto");
        if (!own && !speaks) return;
        speaks = own;
        LocaleList to = own ? LocaleList.forLanguageTags(want.equals("zh") ? "zh-Hans" : want) : LocaleList.getEmptyLocaleList();
        if (!to.equals(l.getApplicationLocales())) l.setApplicationLocales(to);
    }

    static boolean is(Map<String, String> card, String name) {
        return "1".equals(card.get(name));
    }

    static int number(String s) {
        try {
            return s == null ? 0 : Integer.parseInt(s);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    // --------------------------------------------------------------- Back and keys

    /** What lies over the page goes first. The core knows the rest. */
    void back() {
        if (!root.back()) core.turn(Core.line("back", tab.get("id")));
    }

    private OnBackInvokedCallback mine, home, active;

    /**
     * From Android 13 the right callback has to stand there before the gesture begins. When there is
     * nothing left to go back to, Android's own puts VYRE away, and shows it going.
     */
    void backs() {
        if (Build.VERSION.SDK_INT < 33) return;
        if (mine == null) mine = Build.VERSION.SDK_INT >= 34 ? new Backs(this) : this::back;
        if (home == null && Build.VERSION.SDK_INT >= 36) home = home();
        OnBackInvokedCallback now = home != null && root.clean() && "root".equals(tab.get("back")) ? home : mine;
        if (now == active) return;
        if (active != null) getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(active);
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, now);
        active = now;
    }

    /** Asked for only once: the second time Android has answered with nothing. */
    @TargetApi(36)
    private OnBackInvokedCallback home() {
        return SystemOnBackInvokedCallbacks.moveTaskToBackCallback(this);
    }

    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (root == null) super.onBackPressed();
        else back();
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        return root != null && root.key(e) || super.dispatchKeyEvent(e);
    }

    @Override public void onProvideKeyboardShortcuts(List<KeyboardShortcutGroup> data, android.view.Menu menu, int device) {
        super.onProvideKeyboardShortcuts(data, menu, device);
        if (root != null) Keys.list(this, data);
    }

    // --------------------------------------------------------------- Life

    @Override protected void onStart() {
        super.onStart();
        unseen = false;
        if (root == null) return;
        pages.away(false);
        core.turn(Core.line("!away", 0));
    }

    @Override protected void onResume() {
        super.onResume();
        if (root == null) {
            // It may have been installed or made new in the meantime.
            if (!Pages.missing(this)) recreate();
            return;
        }
        role();
        clock.postDelayed(tick, 10_000);
    }

    /** Whether VYRE is the phone's browser may have changed in Android's settings. */
    void role() {
        core.turn(Core.line("!role", Role.held(this) ? 1 : 0, Role.possible(this) ? 1 : 0));
    }

    private void tick() {
        core.turn(Core.line("!tick", load()));
        clock.postDelayed(tick, 10_000);
    }

    /** How short the phone is of memory, in the numbers that policy.blood knows from Windows. */
    private int load() {
        ActivityManager.MemoryInfo now = new ActivityManager.MemoryInfo();
        getSystemService(ActivityManager.class).getMemoryInfo(now);
        return now.lowMemory ? 94 : now.availMem < 2 * now.threshold ? 88 : 0;
    }

    /** Android may end the process at any time after this without another word. */
    @Override protected void onPause() {
        super.onPause();
        if (root == null) return;
        clock.removeCallbacks(tick);
        pages.places();
        core.save();
    }

    @Override protected void onStop() {
        super.onStop();
        unseen = true;
        if (root == null) return;
        core.turn(Core.line("!away", 1));
        pages.away(true);
        core.save();
    }

    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (root != null) core.turn(Core.line("!trim", level));
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        if (root == null) {
            recreate();
            return;
        }
        root.turning();
        // On Android 10 and 11 the phone's own values have just taken the place of the chosen theme.
        theme();
        core.turn(Core.line("!locale", look.locale()));
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (root == null) return;
        if (request == Role.REQUEST) Role.answered(this, result);
        else pages.result(request, result, data);
    }

    @Override public void onRequestPermissionsResult(int request, String[] names, int[] results) {
        if (root != null) pages.allowed(request, names, results);
    }

    @Override protected void onDestroy() {
        clock.removeCallbacks(tick);
        if (root != null) pages.dropAll();
        super.onDestroy();
    }
}
