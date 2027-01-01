package se.cfdigital.vyre;

import android.content.pm.ApplicationInfo;
import android.graphics.Rect;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityNodeProvider;
import android.widget.TextView;
import android.window.BackEvent;
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;

/**
 * Lets a test on the computer steer VYRE and see what it shows. Only in a build of one's own,
 * which Android calls debuggable, and only when adb has set debug.vyre.test to 1. The released
 * APK has neither.
 *
 * order.txt: lines for the core. The file is taken away when they have been carried out.
 * "~back" and a part is instead a gesture of Back that is let go when it has come so far, which adb has no finger for.
 * order.txt: lines for the core. The file is taken away when they have been carried out. When the first one is *,
 * they come from a thread that may not talk to the core, and that does so all the time meanwhile.
 * state.txt: the views tab, app and tabs, after every change.
 * lage.txt: last how many touches have come, and before that what can be touched or read, each with left, top, right, bottom, kind and name. Before the
 * name also what a screen reader offers ("+Next tab"), and what it says of a whole screen ("=Tabs, 3 open").
 */
final class Test {
    private final Main m;
    private final File folder;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private boolean changed = true;
    /** Where the window begins. Before Android 15 it is beside the camera when the phone lies down, and fingers go by the screen. */
    private final int[] corner = new int[2];

    static boolean wanted(Main m) {
        if ((m.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) == 0) return false;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(
                Runtime.getRuntime().exec(new String[] {"getprop", "debug.vyre.test"}).getInputStream(), StandardCharsets.UTF_8))) {
            return "1".equals(r.readLine());
        } catch (IOException e) {
            return false;
        }
    }

    Test(Main m) {
        this.m = m;
        folder = m.getFilesDir();
        Window w = m.getWindow();
        Window.Callback own = w.getCallback();
        w.setCallback((Window.Callback) Proxy.newProxyInstance(Test.class.getClassLoader(), new Class<?>[] {Window.Callback.class}, (proxy, method, with) -> {
            if (method.getName().equals("dispatchTouchEvent") && ((MotionEvent) with[0]).getActionMasked() == MotionEvent.ACTION_DOWN) touches++;
            try {
                return method.invoke(own, with);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
        }));
        clock.post(this::look);
    }

    /** How many fingers have come to the window. Android keeps some for itself, and those are nothing that VYRE can answer. */
    private int touches;

    /** Called after every order. */
    void changed() {
        changed = true;
    }

    private void look() {
        if (m.isDestroyed()) return;
        clock.postDelayed(this::look, 200);
        try {
            File order = new File(folder, "order.txt");
            if (order.exists()) {
                String[] lines = new String(Files.readAllBytes(order.toPath()), StandardCharsets.UTF_8).split("\n");
                if (lines[0].startsWith("~back ")) back(Float.parseFloat(lines[0].substring(6).trim()));
                else if (lines[0].equals("*")) new Thread(() -> {
                    m.core.turn(Arrays.copyOfRange(lines, 1, lines.length));
                    for (int i = 0; i < 2000; i++) m.core.text("app");
                }).start();
                else m.core.turn(lines);
                changed = true;
                Files.delete(order.toPath());
            }
            StringBuilder places = new StringBuilder();
            m.getWindow().getDecorView().getLocationOnScreen(corner);
            walk(m.getWindow().getDecorView(), places);
            write("lage.txt", places.append("touches ").append(touches).append('\n').toString());
            if (changed || !new File(folder, "state.txt").exists()) write("state.txt", "# tab\n" + m.core.text("tab", 0) + "# app\n" + m.core.text("app") + "# tabs\n" + m.core.text("tabs", 0, "") + "# private\n" + m.core.text("tabs", 1, ""));
            changed = false;
        } catch (IOException e) {
            android.util.Log.w("VYRE", "Test", e);
        }
    }

    private void back(float part) {
        if (Build.VERSION.SDK_INT < 34) return;
        Backs b = new Backs(m);
        b.onBackProgressed(new BackEvent(0, 0, part, BackEvent.EDGE_LEFT));
        b.onBackInvoked();
    }

    /** What a screen reader cannot reach lies under something else. */
    private void walk(View v, StringBuilder out) {
        if (v.getVisibility() != View.VISIBLE || v.getImportantForAccessibility() == View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS) return;
        CharSequence name = v.getContentDescription() != null ? v.getContentDescription() : v instanceof TextView ? ((TextView) v).getText() : "";
        if (name.length() == 0 && v instanceof TextView && ((TextView) v).getHint() != null) name = ((TextView) v).getHint();
        Rect r = new Rect();
        CharSequence pane = v.getAccessibilityPaneTitle();
        if ((name.length() > 0 || v.isClickable() || v instanceof Web || pane != null) && v.getGlobalVisibleRect(r)) {
            r.offset(corner[0], corner[1]);
            StringBuilder more = new StringBuilder(pane == null ? "" : " =" + pane);
            if (v.getAccessibilityDelegate() instanceof Spoken) for (String s : ((Spoken) v.getAccessibilityDelegate()).names()) more.append(" +").append(s);
            out.append(r.left).append(' ').append(r.top).append(' ').append(r.right).append(' ').append(r.bottom).append(' ')
                    .append(v.isClickable() ? "tap" : "text").append(' ').append(v.getClass().getSimpleName()).append(more).append('\t')
                    .append(name.toString().replace('\n', ' ')).append('\n');
        }
        // Buttons that are drawn in a view are there for a screen reader, with numbers from 1.
        AccessibilityNodeProvider drawn = v instanceof Web ? null : v.getAccessibilityNodeProvider();
        for (int i = 1; drawn != null; i++) {
            AccessibilityNodeInfo n = drawn.createAccessibilityNodeInfo(i);
            if (n == null) break;
            if (!n.isVisibleToUser()) continue;
            n.getBoundsInScreen(r);
            CharSequence said = n.getContentDescription() != null ? n.getContentDescription() : n.getText();
            out.append(r.left).append(' ').append(r.top).append(' ').append(r.right).append(' ').append(r.bottom).append(" tap Drawn\t").append(said == null ? "" : said).append('\n');
        }
        if (v instanceof ViewGroup && !(v instanceof Web)) for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) walk(((ViewGroup) v).getChildAt(i), out);
    }

    private void write(String name, String text) throws IOException {
        File part = new File(folder, name + ".ny");
        Files.write(part.toPath(), text.getBytes(StandardCharsets.UTF_8));
        Files.move(part.toPath(), new File(folder, name).toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
    }
}
