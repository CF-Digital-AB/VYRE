package se.cfdigital.vyre;

import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import java.io.File;
import java.time.Instant;
import java.time.ZoneId;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The browser's rules and state, written in Blood. The native names and types have to match
 * door.blood, and nothing checks that until the first call.
 */
final class Core {
    static { System.loadLibrary("vyre"); }

    // Where Blood stops on a mistake of its own, each of these throws IllegalStateException. Null and 0
    // mean that the number of the core is not valid, as after such a stop.

    // Main thread.
    private static native long open(String folder, String locale, boolean again);
    private static native void close(long core);
    private static native String turn(long core, long now, long clock, String lines);
    private static native String view(long core, String ask);
    private static native String save(long core);
    // The disk thread.
    private static native boolean write(String folder, String batch);
    // The rules of Shield. They stay the same as long as VYRE runs.
    private static native long guardOpen(String folder);
    // Any thread. 0: may be fetched, 1: stopped, 2: there are no rules to ask.
    private static native int asked(long guard, String url, String page);

    /** A change is on its way to the disk within this time, also when nothing more happens. */
    private static final int SOON = 2_000;
    /** A new stop within this time is taken for the fault of what was read from the files. */
    private static final int QUICKLY = 10_000;
    /** What is put aside when the core stops on its files: the tabs, the version before them, and then the rest. */
    private static final String[][] ASIDE = {
        {"flikar.txt", "flikar.txt.ny"},
        {"flikar.txt.gammal"},
        {"stangda.txt", "stangda.txt.ny", "stangda.txt.gammal", "historik.txt", "favoriter.txt", "tillstand.txt", "telefon.txt", "installningar.txt"},
    };

    // One for the whole process: what an activity wrote last is on the disk before the next one reads.
    private static final ExecutorService DISK = Executors.newSingleThreadExecutor();
    /** The user has seen tabs since the process began. */
    private static boolean ran;
    /** The core that is in use. An activity that Android has ended must not write over the files of a new one. */
    private static Core now;
    private static long guard;

    private final Main m;
    private final String folder;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private final ArrayDeque<String> waiting = new ArrayDeque<>();
    private final Map<String, String> texts = new HashMap<>();
    private long core;
    private boolean busy, soon;
    private boolean damaged, again;
    private volatile boolean unguarded;
    private int stops;
    private long stopped;
    private String zone = "", place = "";
    private long quarter;

    Core(Main m, boolean again) {
        this.again = again;
        this.m = m;
        folder = new File(m.getFilesDir(), "VYRE").getPath();
        if (now != null) now.end();
        now = this;
        if (guard == 0) guard = rules();
        open();
    }

    private long rules() {
        try {
            return guardOpen(folder);
        } catch (RuntimeException e) {
            Log.w("VYRE", "The rules of Shield stopped: " + e.getMessage());
            return 0;
        }
    }

    /** Files that stop the core would do it every time VYRE starts, so they are put aside. */
    private void open() {
        try {
            DISK.submit(() -> { }).get();
        } catch (ExecutionException | InterruptedException e) {
            Log.w("VYRE", "The disk did not answer");
        }
        while (true) {
            if (stops > 1) aside(Math.min(stops - 2, ASIDE.length - 1));
            try {
                core = open(folder, m.look.locale(), again);
            } catch (RuntimeException e) {
                Log.w("VYRE", "The core did not open: " + e.getMessage());
                core = 0;
            }
            if (core != 0) return;
            if (stops > ASIDE.length) throw new IllegalStateException("The core did not start");
            stops = Math.max(stops + 1, 2);
        }
    }

    /** Nothing is deleted, and what was put aside another time stays as well. */
    private void aside(int step) {
        // With the version before, the user hardly notices.
        if (step > 0) damaged = true;
        for (String n : ASIDE[step]) {
            File f = new File(folder, n);
            if (f.exists() && !f.renameTo(new File(folder, n + "." + System.currentTimeMillis() / 1000 + ".trasig"))) Log.w("VYRE", "Could not put a file aside");
        }
    }

    private void end() {
        clock.removeCallbacksAndMessages(null);
        if (core != 0) close(core);
        core = 0;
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
        if (now != this) return;
        if (!here()) {
            clock.post(() -> turn(lines));
            return;
        }
        for (String l : lines) waiting.add(l);
        if (busy) return;
        busy = true;
        try {
            while (!waiting.isEmpty()) {
                long seconds = System.currentTimeMillis() / 1000;
                zone(seconds);
                asked = waiting.stream().anyMatch(l -> !l.isEmpty() && l.charAt(0) != '!');
                String all = String.join("\n", waiting), orders = null;
                waiting.clear();
                try {
                    orders = turn(core, SystemClock.elapsedRealtime(), seconds, all);
                } catch (RuntimeException e) {
                    Log.w("VYRE", "The core stopped: " + e.getMessage());
                }
                if (orders == null) {
                    again();
                    continue;
                }
                if (!soon && !all.isEmpty() && !all.equals("!unwritten")) {
                    soon = true;
                    clock.postDelayed(this::save, SOON);
                }
                for (String o : orders.split("\n")) if (!o.isEmpty()) m.order(o.split("\t", -1));
            }
        } finally {
            busy = false;
        }
    }

    private boolean asked;

    /** Whether somebody has asked for what is being carried out. If not it comes from something that Android or a page has told. */
    boolean asked() {
        return asked;
    }

    /** Only the main thread may come here. For another one the core is taken, and that looks as if it had stopped: all pages would be loaded again, and the private tabs be gone. */
    private static boolean here() {
        if (Looper.myLooper() == Looper.getMainLooper()) return true;
        Log.e("VYRE", "The core was asked from another thread", new IllegalStateException());
        return false;
    }

    /** The core stopped. A new one starts from the files, and the pages with it. */
    private void again() {
        long at = SystemClock.elapsedRealtime();
        stops = stops > 0 && at - stopped < QUICKLY ? stops + 1 : 1;
        stopped = at;
        if (stops > ASIDE.length + 1) throw new IllegalStateException("The core stopped again and again");
        if (core != 0) close(core);
        again = true;
        open();
        waiting.clear();
        zone = "";
        m.pages.dropAll();
        // The private tabs are gone with the old core, and it can no longer say so.
        m.order(new String[] {"clean"});
        start();
    }

    static boolean ran() {
        return ran;
    }

    void start() {
        ran = true;
        // A core that stopped on a line about a page may do it while nobody looks.
        turn(line("!away", m.unseen ? 1 : 0), line("!start", m.pages.canBePrivate() ? 1 : 0, m.pages.engine()));
        if (damaged) turn("!damaged");
        damaged = false;
    }

    /**
     * The core knows no clock but the one in London. It is told how far away the phone's is, now and
     * before the last times it was changed, so that a visit from last winter keeps its day in summer.
     */
    private void zone(long seconds) {
        String here = java.util.TimeZone.getDefault().getID();
        if (!zone.isEmpty() && quarter == seconds / 900 && here.equals(place)) return;
        quarter = seconds / 900;
        place = here;
        Instant at = Instant.ofEpochSecond(seconds);
        ZoneRules r = ZoneId.systemDefault().getRules();
        StringBuilder out = new StringBuilder("!zone\t").append(r.getOffset(at).getTotalSeconds());
        ZoneOffsetTransition t = r.previousTransition(at.plusSeconds(1));
        for (int n = 0; n < 8 && t != null && t.toEpochSecond() > 0; n++) {
            out.append('\t').append(t.toEpochSecond()).append('\t').append(t.getOffsetBefore().getTotalSeconds());
            t = r.previousTransition(t.getInstant());
        }
        if (zone.contentEquals(out)) return;
        zone = out.toString();
        waiting.addFirst(zone);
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
        if (now != this || !here()) return "";
        String s = null;
        try {
            s = view(core, line(ask));
        } catch (RuntimeException e) {
            Log.w("VYRE", "The core stopped on " + ask[0] + ": " + e.getMessage());
        }
        // Not at once: whoever asks may be in the middle of drawing what would be dropped.
        if (s == null) clock.post(() -> turn(""));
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
        if (now != this) return;
        if (!here()) {
            clock.post(this::save);
            return;
        }
        soon = false;
        String batch = null;
        try {
            batch = save(core);
        } catch (RuntimeException e) {
            Log.w("VYRE", "The core stopped on saving: " + e.getMessage());
        }
        if (batch == null) clock.post(() -> turn(""));
        else if (!batch.isEmpty()) {
            String all = batch;
            DISK.execute(() -> {
                if (!written(all)) clock.post(() -> turn("!unwritten"));
            });
        }
    }

    private boolean written(String batch) {
        try {
            return write(folder, batch);
        } catch (RuntimeException e) {
            Log.w("VYRE", "Writing stopped: " + e.getMessage());
            return false;
        }
    }

    // --------------------------------------------------------------- Shield

    /**
     * Any thread, and it never throws. `page` is the address of the page that asks. A question that
     * stops the rules is answered with yes. When there are no rules the page still loads, but the
     * user is told and the shield is no longer drawn as if it were on.
     */
    boolean blocks(String url, String page) {
        int answer = 2;
        try {
            if (guard != 0) answer = asked(guard, url, page);
        } catch (RuntimeException e) {
            Log.w("VYRE", "Shield stopped on a question: " + e.getMessage());
            return true;
        }
        if (answer == 2 && !unguarded) {
            unguarded = true;
            clock.post(() -> turn("!unguarded"));
        }
        return answer == 1;
    }
}
