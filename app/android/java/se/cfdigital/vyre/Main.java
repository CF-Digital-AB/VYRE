package se.cfdigital.vyre;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.KeyEvent;
import android.view.Window;
import android.window.OnBackInvokedDispatcher;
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

    private final Handler clock = new Handler(Looper.getMainLooper());
    private final Runnable tick = this::tick;
    private Test test;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        look = new Look(this);
        core = new Core(this);
        pages = new Pages(this);
        lists = new Lists(this);
        root = new Root(this);
        setContentView(root);
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::back);
        core.start();
        // An activity that Android rebuilds has already seen its intent.
        if (state == null) take(getIntent());
        if (Test.wanted(this)) test = new Test(this);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        take(intent);
    }

    /** What another app or a shortcut asks for. Everything in it can be made up, so the core looks at it as typed text. */
    private void take(Intent i) {
        String what = i.getAction() == null ? "" : i.getAction();
        if (what.isEmpty() || what.equals(Intent.ACTION_MAIN)) return;
        root.clear();
        try {
            Uri link = i.getData();
            CharSequence sent = i.getCharSequenceExtra(what.equals(Intent.ACTION_PROCESS_TEXT) ? Intent.EXTRA_PROCESS_TEXT : Intent.EXTRA_TEXT);
            switch (what) {
                case Intent.ACTION_VIEW: if (link != null) core.turn(Core.line("open", link, "outside")); break;
                case Intent.ACTION_SEND: if (sent != null) core.turn(Core.line("open", sent, "shared")); break;
                case Intent.ACTION_PROCESS_TEXT: if (sent != null) core.turn(Core.line("open", sent, "outside")); break;
                case Intent.ACTION_WEB_SEARCH: core.turn(Core.line("open", i.getStringExtra("query"), "outside")); break;
                case "se.cfdigital.vyre.TAB": lists.newTab(false); break;
                case "se.cfdigital.vyre.PRIVATE": lists.newTab(true); break;
                default: break;
            }
        } catch (RuntimeException e) {
            Log.w("VYRE", "An intent that could not be read", e);
        }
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

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        back();
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        return root.key(e) || super.dispatchKeyEvent(e);
    }

    // --------------------------------------------------------------- Life

    @Override protected void onStart() {
        super.onStart();
        pages.away(false);
        core.turn(Core.line("!away", 0));
    }

    @Override protected void onResume() {
        super.onResume();
        core.turn(Core.line("!role", Role.held(this) ? 1 : 0, Role.possible(this) ? 1 : 0));
        clock.postDelayed(tick, 10_000);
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
        clock.removeCallbacks(tick);
        pages.places();
        core.save();
    }

    @Override protected void onStop() {
        super.onStop();
        core.turn(Core.line("!away", 1));
        pages.away(true);
        core.save();
    }

    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (core != null) core.turn(Core.line("!trim", level));
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        core.turn(Core.line("!locale", look.locale()));
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (request == Role.REQUEST) Role.answered(this, result);
        else pages.result(request, result, data);
    }

    @Override public void onRequestPermissionsResult(int request, String[] names, int[] results) {
        pages.allowed(request, names, results);
    }

    @Override protected void onDestroy() {
        clock.removeCallbacks(tick);
        pages.dropAll();
        super.onDestroy();
    }
}
