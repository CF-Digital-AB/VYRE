package se.cfdigital.vyre;

import android.app.DownloadManager;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.text.format.Formatter;
import android.util.Base64;
import android.util.Log;
import android.webkit.CookieManager;
import android.webkit.MimeTypeMap;
import java.io.ByteArrayInputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLDecoder;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Files that are being fetched or have been. Android's DownloadManager fetches them and goes on when
 * VYRE is closed. It keeps a list on the disk and knows nothing of private cookies, so what a private
 * tab wants is fetched here instead, and so is a file that is written in the address itself.
 */
final class Loads {
    static final int RUNNING = 0, DONE = 1, FAILED = 2, STOPPED = 3, MISSING = 4;
    private static final String APK = "application/vnd.android.package-archive";

    /** One row of the list. `id` is below 0 for a file that VYRE fetches itself. */
    static final class One {
        long id, got, size, when;
        int state;
        String name = "", host = "", type = "";
        private String url = "", page = "";
        /** The private session that it came to, or null. */
        private String session;
        private long tab;

        private String sign() {
            return id + " " + got + " " + size + " " + state + " " + name;
        }
    }

    private final Main m;
    private final DownloadManager manager;
    private final SharedPreferences kept;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private final String agent;
    /** What was last read, newest first. */
    private List<One> list = List.of();
    private String drawn = "";
    private boolean reading, asked, away;
    /** What was started in this run of VYRE, with its tab and its page. */
    private final Map<Long, One> started = new HashMap<>();
    private final Map<Long, Fetch> own = new HashMap<>();
    private final Map<Long, Integer> told = new HashMap<>();
    private long next = -1, said;

    Loads(Main m) {
        this.m = m;
        manager = m.getSystemService(DownloadManager.class);
        kept = m.getSharedPreferences("nedladdningar", 0);
        agent = System.getProperty("http.agent", "");
    }

    // --------------------------------------------------------------- For the list

    /** Newest first. Read beside the main thread, so `loads` is drawn when there is something new. */
    static List<One> all(Main m) {
        Loads l = m.pages.loads;
        l.asked = true;
        l.read();
        return l.list;
    }

    static void open(Main m, long id) { m.pages.loads.open(id); }
    static void stop(Main m, long id) { m.pages.loads.stop(id); }
    static void again(Main m, long id) { m.pages.loads.again(id); }
    static void share(Main m, long id) { m.pages.loads.share(id); }

    /** Takes it off the list, and the file as well if `file`. */
    static void remove(Main m, long id, boolean file) { m.pages.loads.remove(id, file); }

    private One find(long id) {
        for (One o : list) if (o.id == id) return o;
        return null;
    }

    // --------------------------------------------------------------- A page gives a file

    /** WebView calls this instead of showing what it got. Nothing is saved before the user has said so. */
    void wanted(Web w, String url, String disposition, String type, long size) {
        // The answer may take the page away, and WebView is still in the middle of telling.
        clock.post(() -> w.looked(() -> {
            String page = w.address();
            boolean empty = w.empty();
            // A window that was only opened for the file has nothing to show.
            if (empty) m.core.turn(Core.line("unused", w.id));
            // Null at the start page.
            Web by = empty ? m.pages.front() : w;
            if (by != null && by.secret == w.secret && (page.isEmpty() || page.equals("about:blank"))) page = by.address();
            offer(by, w.session, url, page, disposition, type == null ? "" : type, size, w.wasPosted(url), false);
        }));
    }

    /** `w` is the page that is seen, or null. The file may have come to another tab, which is gone by now: `session` is that one's. `own` when it is the user who wants the file, and not the page. */
    private void offer(Web w, String session, String url, String page, String disposition, String type, long size, boolean posted, boolean own) {
        String site = Names.server(page);
        if (!(w == null ? m.pages.open() : m.pages.seen(w)) || !own && w != null && w.silent(site)) return;
        boolean inside = url.startsWith("data:");
        // Only the page itself knows what a blob is, and the answer to a form cannot be asked for twice.
        if (posted || !inside && !Names.web(url)) {
            // A page could say it without end.
            if (SystemClock.uptimeMillis() - said > 5000) m.root.note(m.core.say("VYRE kan inte spara den här sortens fil än"), null, null);
            said = SystemClock.uptimeMillis();
            return;
        }
        String kind = type.split(";")[0].trim().toLowerCase(Locale.ROOT);
        if (inside && kind.isEmpty()) kind = url.substring(5, Math.max(5, url.indexOf(','))).split(";")[0].toLowerCase(Locale.ROOT);
        String end = MimeTypeMap.getSingleton().getExtensionFromMimeType(kind), name = Names.file(disposition, url, kind.equals(APK) ? "apk" : kind.equals("application/octet-stream") || end == null ? "" : end);
        // What the server calls it is only believed when it says more than the name does.
        String known = MimeTypeMap.getSingleton().getMimeTypeFromExtension(Names.end(name)), is = Names.end(name).equals("apk") ? APK : known != null ? known : kind.isEmpty() ? "application/octet-stream" : kind;
        One o = new One();
        o.name = name;
        o.type = is;
        o.url = url;
        o.page = page;
        o.size = size;
        o.host = Names.server(inside ? page : url);
        o.session = session;
        o.tab = w == null ? 0 : w.id;
        // A tab whose first page was a file is back at the start page by now, and the question is about the file.
        m.pages.ask.put(w == null || w.empty() ? null : w, url, () -> {}, () -> {
            String title = m.core.say("Ladda ned %1?", o.name), much = o.size > 0 ? Formatter.formatFileSize(m, o.size) : m.core.say("Okänd storlek");
            Sheet s = new Sheet(m, title).title(title).text(o.host.isEmpty() ? much : m.core.say("%1 från %2", much, o.host));
            if (o.type.equals(APK)) s.text(m.core.say("Filen kan installera en app. Öppna den bara om du litar på %1.", o.host));
            if (o.session != null) s.text(m.core.say("Filen finns kvar på telefonen när du stänger den privata fliken."));
            if (!own && w != null) m.pages.ask.tired(w, site, s);
            return s.ask(m.core.say("Avbryt"), m.core.say("Ladda ned"), false, yes -> {
                if (yes) fetch(o);
            });
        });
    }

    /** From the sheet for a link or picture. What it is called and how large it is only the server knows. */
    void get(Web w, String url) {
        if (!Names.web(url)) {
            offer(w, w.session, url, w.address(), null, "", -1, false, true);
            return;
        }
        String to = url.startsWith("http:") && !m.pages.plain(Names.host(url)) ? "https" + url.substring(4) : url, page = w.address(), name = w.getSettings().getUserAgentString();
        CookieManager jar = m.pages.jar(w.session);
        new Thread(() -> {
            String at = to, disposition = null, type = null;
            long size = -1;
            try {
                HttpURLConnection c = connect(to, page, name, jar);
                at = c.getURL().toString();
                if (c.getResponseCode() == 200) {
                    disposition = c.getHeaderField("Content-Disposition");
                    type = c.getContentType();
                    size = c.getContentLengthLong();
                }
                c.disconnect();
            } catch (IOException | RuntimeException e) {
                // Asked all the same. Then it is the download that says it did not work.
                Log.i("VYRE", "A file did not say what it is: " + e.getClass().getSimpleName());
            }
            String last = at, how = disposition, what = type == null ? "" : type;
            long much = size;
            clock.post(() -> offer(w, w.session, last, page, how, what, much, false, true));
        }).start();
    }

    // --------------------------------------------------------------- Fetching

    private void fetch(One o) {
        o.when = System.currentTimeMillis() / 1000;
        o.state = RUNNING;
        o.got = 0;
        if (o.session == null && Names.web(o.url)) try {
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(o.url)).setTitle(o.name).setMimeType(o.type)
                    .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, o.name)
                    .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            r.addRequestHeader("User-Agent", name());
            String cookie = m.pages.jar(null).getCookie(o.url), from = Names.referer(o.page, o.url);
            if (cookie != null) r.addRequestHeader("Cookie", cookie);
            if (!from.isEmpty()) r.addRequestHeader("Referer", from);
            o.id = manager.enqueue(r);
            started.put(o.id, o);
            read();
            return;
        } catch (RuntimeException e) {
            // It can be switched off in Android's settings.
            Log.w("VYRE", "Android's downloads did not take a file: " + e.getClass().getSimpleName());
        }
        o.id = next--;
        Fetch f = new Fetch(o, name(), m.pages.jar(o.session));
        own.put(o.id, f);
        f.start();
        read();
    }

    private String name() {
        Web w = m.pages.front();
        return w == null ? agent : w.getSettings().getUserAgentString();
    }

    /** Follows the server's directions by itself, so that no cookie goes to another site than its own and https never becomes http. */
    private static HttpURLConnection connect(String url, String page, String agent, CookieManager jar) throws IOException {
        for (int i = 0; i < 20; i++) {
            if (!Names.web(url)) throw new IOException("Not from the web");
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(20_000);
            c.setReadTimeout(60_000);
            // Java asks for a packed answer by itself, and then the length is not that of the file.
            c.setRequestProperty("Accept-Encoding", "identity");
            c.setRequestProperty("User-Agent", agent);
            String cookie = jar == null ? null : jar.getCookie(url), from = Names.referer(page, url), to;
            if (cookie != null) c.setRequestProperty("Cookie", cookie);
            if (!from.isEmpty()) c.setRequestProperty("Referer", from);
            int code = c.getResponseCode();
            if (code < 300 || code > 399 || (to = c.getHeaderField("Location")) == null) return c;
            c.disconnect();
            to = new URL(new URL(url), to).toString();
            if (url.startsWith("https:") && !to.startsWith("https:")) throw new IOException("Not safe any more");
            url = to;
        }
        throw new IOException("Sent round and round");
    }

    private final class Fetch extends Thread {
        private final One one;
        private final String agent;
        private final CookieManager jar;
        private volatile long got, size;
        private volatile int state = RUNNING;
        private volatile boolean stopped;
        private volatile Uri at;

        Fetch(One one, String agent, CookieManager jar) {
            this.one = one;
            this.agent = agent;
            this.jar = jar;
            size = one.size;
        }

        @Override public void run() {
            HttpURLConnection c = null;
            try {
                InputStream in;
                if (one.url.startsWith("data:")) {
                    byte[] all = inside(one.url);
                    size = all.length;
                    in = new ByteArrayInputStream(all);
                } else {
                    c = connect(one.url, one.page, agent, jar);
                    if (c.getResponseCode() != 200) throw new IOException("The server said " + c.getResponseCode());
                    size = c.getContentLengthLong();
                    in = c.getInputStream();
                }
                save(in);
                state = DONE;
            } catch (IOException | RuntimeException e) {
                Log.i("VYRE", "A file was not fetched: " + e.getClass().getSimpleName());
                if (at != null) m.getContentResolver().delete(at, null, null);
                state = stopped ? STOPPED : FAILED;
            } finally {
                if (c != null) c.disconnect();
            }
            clock.post(Loads.this::read);
        }

        private void save(InputStream in) throws IOException {
            ContentValues v = new ContentValues();
            v.put(MediaStore.MediaColumns.DISPLAY_NAME, one.name);
            v.put(MediaStore.MediaColumns.MIME_TYPE, one.type);
            v.put(MediaStore.MediaColumns.IS_PENDING, 1);
            at = m.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (at == null) throw new IOException("No place for it");
            try (InputStream from = in; OutputStream out = m.getContentResolver().openOutputStream(at)) {
                byte[] part = new byte[1 << 16];
                for (int n; (n = from.read(part)) >= 0;) {
                    if (stopped) throw new IOException("Stopped");
                    out.write(part, 0, n);
                    got += n;
                }
            }
            if (size > 0 && got != size) throw new IOException("Cut short");
            size = got;
            v.clear();
            v.put(MediaStore.MediaColumns.IS_PENDING, 0);
            m.getContentResolver().update(at, v, null, null);
        }
    }

    /** The bytes of a data: address. */
    private static byte[] inside(String url) throws IOException {
        int at = url.indexOf(',');
        if (at < 0) throw new IOException("Nothing in it");
        String text = url.substring(at + 1);
        if (!url.substring(0, at).toLowerCase(Locale.ROOT).endsWith(";base64")) return URLDecoder.decode(text.replace("+", "%2B"), "ISO-8859-1").getBytes(java.nio.charset.StandardCharsets.ISO_8859_1);
        return Base64.decode(text.indexOf('%') < 0 ? text : URLDecoder.decode(text.replace("+", "%2B"), "UTF-8"), Base64.DEFAULT);
    }

    // --------------------------------------------------------------- Following them

    void away(boolean away) {
        this.away = away;
        if (!away && (asked || !started.isEmpty() || !own.isEmpty())) read();
    }

    void end() {
        clock.removeCallbacksAndMessages(null);
    }

    private void read() {
        if (reading || m.isDestroyed()) return;
        reading = true;
        Set<String> hidden = new HashSet<>(kept.getStringSet("dolda", Set.of()));
        m.pages.work.execute(() -> {
            List<One> all = new ArrayList<>();
            Set<String> still = new HashSet<>();
            try (Cursor c = manager.query(new DownloadManager.Query())) {
                while (c != null && c.moveToNext()) {
                    One o = one(c);
                    if (hidden.contains(String.valueOf(o.id))) still.add(String.valueOf(o.id));
                    else all.add(o);
                }
            } catch (RuntimeException e) {
                Log.w("VYRE", "Android's downloads did not answer: " + e.getClass().getSimpleName());
            }
            clock.post(() -> take(all, still.equals(hidden) ? null : still));
        });
    }

    private One one(Cursor c) {
        One o = new One();
        o.id = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_ID));
        o.got = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR));
        o.size = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES));
        o.when = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_LAST_MODIFIED_TIMESTAMP)) / 1000;
        o.name = text(c, DownloadManager.COLUMN_TITLE);
        o.type = text(c, DownloadManager.COLUMN_MEDIA_TYPE);
        o.url = text(c, DownloadManager.COLUMN_URI);
        o.host = Names.server(o.url);
        // Android may have given it another name, when there was one with the same already.
        String at = Uri.decode(text(c, DownloadManager.COLUMN_LOCAL_URI));
        if (at.startsWith("file:")) o.name = at.substring(at.lastIndexOf('/') + 1);
        int state = c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
        o.state = state == DownloadManager.STATUS_SUCCESSFUL ? DONE : state == DownloadManager.STATUS_FAILED ? FAILED : RUNNING;
        if (o.state == DONE) try {
            manager.openDownloadedFile(o.id).close();
        } catch (FileNotFoundException | SecurityException e) {
            // Android takes back the right to a file when what VYRE has saved is deleted.
            o.state = MISSING;
        } catch (IOException | RuntimeException e) {
            Log.i("VYRE", "A file could not be looked at: " + e.getClass().getSimpleName());
        }
        return o;
    }

    private static String text(Cursor c, String column) {
        String s = c.getString(c.getColumnIndexOrThrow(column));
        return s == null ? "" : s;
    }

    private void take(List<One> all, Set<String> hidden) {
        reading = false;
        if (m.isDestroyed()) return;
        if (hidden != null) kept.edit().putStringSet("dolda", hidden).apply();
        Map<Long, Integer> before = new HashMap<>(), count = new HashMap<>();
        for (One o : list) before.put(o.id, o.state);
        for (Fetch f : own.values()) {
            f.one.got = f.got;
            f.one.size = f.size;
            f.one.state = f.state;
            all.add(f.one);
        }
        for (One o : all) {
            One s = started.remove(o.id);
            if (s == null) continue;
            o.page = s.page;
            o.tab = s.tab;
            started.put(o.id, o);
        }
        // What the user has stopped is gone from Android's list, but not from this one.
        for (One o : started.values()) if (o.state == STOPPED && !all.contains(o)) all.add(o);
        all.sort((a, b) -> Long.compare(b.when, a.when));
        StringBuilder sign = new StringBuilder();
        boolean running = false;
        for (One o : all) {
            sign.append(o.sign()).append('\n');
            boolean mine = started.containsKey(o.id) || own.containsKey(o.id);
            if (o.state == RUNNING) {
                running = true;
                if (mine) count.merge(o.tab, 1, Integer::sum);
            }
            // A small file can be here before anybody has seen it on its way.
            if (mine && before.getOrDefault(o.id, RUNNING) == RUNNING) tell(o);
        }
        list = all;
        for (Long tab : new HashSet<>(told.keySet())) count.putIfAbsent(tab, 0);
        count.forEach((tab, n) -> {
            Integer old = n == 0 ? told.remove(tab) : told.put(tab, n);
            if (old == null ? n > 0 : !old.equals(n)) m.core.turn(Core.line("!downloads", tab, n));
        });
        if (!sign.toString().equals(drawn)) {
            drawn = sign.toString();
            m.draw("loads");
        }
        if (running && !away) clock.postDelayed(this::read, 1000);
    }

    private void tell(One o) {
        if (o.state == DONE) m.root.note(m.core.say("%1 är nedladdad", o.name), m.core.say("Öppna"), () -> open(o.id));
        if (o.state == FAILED) m.root.note(m.core.say("%1 kunde inte laddas ned", o.name), m.core.say("Försök igen"), () -> again(o.id));
    }

    // --------------------------------------------------------------- What can be done with one

    private Uri at(One o) {
        Fetch f = own.get(o.id);
        try {
            return f == null ? manager.getUriForDownloadedFile(o.id) : f.at;
        } catch (RuntimeException e) {
            return null;
        }
    }

    private void open(long id) {
        One o = find(id);
        if (o == null) return;
        Uri at = o.state == DONE ? at(o) : null;
        if (at == null) {
            m.root.note(m.core.say("Filen finns inte kvar"), null, null);
            return;
        }
        // VYRE never asks to install anything. Android's own list of downloads may.
        Intent i = o.type.equals(APK) ? new Intent(DownloadManager.ACTION_VIEW_DOWNLOADS) : new Intent(Intent.ACTION_VIEW).setDataAndType(at, o.type);
        if (!m.pages.ask.start(i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK))) m.root.note(m.core.say("Ingen app kan öppna filen"), null, null);
    }

    private void share(long id) {
        One o = find(id);
        Uri at = o == null || o.state != DONE ? null : at(o);
        if (at == null) return;
        Intent i = new Intent(Intent.ACTION_SEND).setType(o.type.isEmpty() ? "*/*" : o.type).putExtra(Intent.EXTRA_STREAM, at).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        // The right to read follows what is in the clip, also through Android's list of apps.
        i.setClipData(android.content.ClipData.newRawUri("", at));
        m.pages.ask.start(Intent.createChooser(i, null));
    }

    private void stop(long id) {
        One o = find(id);
        if (o == null || o.state != RUNNING) return;
        Fetch f = own.get(id);
        if (f != null) {
            f.stopped = true;
            return;
        }
        manager.remove(id);
        o.state = STOPPED;
        started.put(id, o);
        read();
    }

    private void again(long id) {
        One o = find(id);
        if (o == null || o.state == RUNNING) return;
        if (o.tab == 0 && m.pages.front() != null) o.tab = m.pages.front().id;
        drop(o, true);
        fetch(o);
    }

    private void remove(long id, boolean file) {
        One o = find(id);
        if (o == null) return;
        drop(o, file);
        read();
    }

    /** DownloadManager throws the file away with its row, so a row whose file is to stay is only hidden. */
    private void drop(One o, boolean file) {
        started.remove(o.id);
        Fetch f = own.remove(o.id);
        if (f != null) {
            f.stopped = true;
            if (file && f.at != null && f.state == DONE) m.getContentResolver().delete(f.at, null, null);
        } else if (file || o.state != DONE) {
            manager.remove(o.id);
        } else {
            Set<String> hidden = new HashSet<>(kept.getStringSet("dolda", Set.of()));
            hidden.add(String.valueOf(o.id));
            kept.edit().putStringSet("dolda", hidden).apply();
        }
    }
}
