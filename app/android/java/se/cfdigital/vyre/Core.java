package se.cfdigital.vyre;

import android.os.SystemClock;
import android.util.Log;
import java.io.File;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The browser's rules and state, written in Blood. The native names and types have to match
 * door.blood, and nothing checks that until the first call.
 */
final class Core {
    static { System.loadLibrary("vyre"); }

    // Main thread. Null or 0 means that Blood stopped, and then the core is gone.
    private static native long open(String folder, String locale);
    private static native void close(long core);
    private static native String turn(long core, long now, long clock, String lines);
    private static native String view(long core, String ask);
    private static native String save(long core);
    // The disk thread.
    private static native boolean write(String folder, String batch);
    // The rules of Shield. They stay the same as long as VYRE runs.
    private static native long guardOpen(String folder);
    // Any thread.
    private static native boolean blocks(long guard, String url, String page);

    private final Main m;
    private final String folder;
    private final ExecutorService disk = Executors.newSingleThreadExecutor();
    private final ArrayDeque<String> waiting = new ArrayDeque<>();
    private final Map<String, String> texts = new HashMap<>();
    private long core;
    private final long guard;
    private boolean busy;
    private long lost = -60_000;

    Core(Main m) {
        this.m = m;
        folder = new File(m.getFilesDir(), "VYRE").getPath();
        guard = guardOpen(folder);
        core = open(folder, m.look.locale());
        if (core == 0) throw new IllegalStateException("The core did not start");
    }

    /** One line for the core. Tabs and line breaks inside a field become spaces. */
    static String line(Object... fields) {
        StringBuilder out = new StringBuilder();
        for (Object f : fields) {
            if (out.length() > 0) out.append('\t');
            String s = String.valueOf(f);
            for (int i = 0; i < s.length(); i++) out.append(s.charAt(i) < ' ' ? ' ' : s.charAt(i));
        }
        return out.toString();
    }

    /** The fields from `from` as one line again: the command that a button in an order carries. */
    static String rest(String[] p, int from) {
        return String.join("\t", List.of(p).subList(Math.min(from, p.length), p.length));
    }

    /**
     * Tells the core something and carries out its orders before it returns. A line that is sent
     * while orders are carried out waits until they are done.
     */
    void turn(String... lines) {
        for (String l : lines) waiting.add(l);
        if (busy) return;
        busy = true;
        try {
            while (!waiting.isEmpty()) {
                String all = String.join("\n", waiting);
                waiting.clear();
                String orders = turn(core, SystemClock.elapsedRealtime(), System.currentTimeMillis() / 1000, all);
                if (orders == null) {
                    again();
                    continue;
                }
                for (String o : orders.split("\n")) if (!o.isEmpty()) m.order(o.split("\t", -1));
            }
        } finally {
            busy = false;
        }
    }

    /** The core stopped. A new one starts from the files, and the pages with it. */
    private void again() {
        Log.w("VYRE", "The core stopped and starts again");
        long now = SystemClock.elapsedRealtime();
        if (now - lost < 10_000) throw new IllegalStateException("The core stopped twice");
        lost = now;
        close(core);
        core = open(folder, m.look.locale());
        waiting.clear();
        m.pages.dropAll();
        start();
    }

    void start() {
        turn(line("!start", m.pages.canBePrivate() ? 1 : 0, m.pages.engine()));
    }

    /** An answer with a name and a value on each line. Empty when there is none. */
    Map<String, String> card(Object... ask) {
        Map<String, String> out = new LinkedHashMap<>();
        for (String[] p : rows(ask)) if (p.length > 1) out.put(p[0], p[1]);
        return out;
    }

    /** An answer with a row on each line, the kind of row first. */
    List<String[]> rows(Object... ask) {
        List<String[]> out = new ArrayList<>();
        for (String l : text(ask).split("\n")) if (!l.isEmpty()) out.add(l.split("\t", -1));
        return out;
    }

    /** An answer as it is. */
    String text(Object... ask) {
        String s = view(core, line(ask));
        return s == null ? "" : s;
    }

    /** A text of the interface in the user's language. The key is the Swedish text in words.blood. */
    String say(String key, Object... parts) {
        if (parts.length == 0) return texts.computeIfAbsent(key, k -> text("say", k));
        Object[] ask = new Object[parts.length + 2];
        ask[0] = "say";
        ask[1] = key;
        System.arraycopy(parts, 0, ask, 2, parts.length);
        return text(ask);
    }

    /** The language has changed. */
    void forgetTexts() {
        texts.clear();
    }

    void save() {
        String batch = save(core);
        if (batch == null || batch.isEmpty()) return;
        disk.execute(() -> {
            if (!write(folder, batch)) m.runOnUiThread(() -> turn("!unwritten"));
        });
    }

    // --------------------------------------------------------------- Shield

    /** Any thread. `page` is the address of the page that asks. */
    boolean blocks(String url, String page) {
        return blocks(guard, url, page);
    }
}
