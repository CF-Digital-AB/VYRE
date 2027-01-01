package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageInfo;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.ConnectivityManager;
import android.net.Network;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.print.PrintManager;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebStorage;
import android.webkit.WebView;
import android.widget.FrameLayout;
import androidx.webkit.Profile;
import androidx.webkit.ProfileStore;
import androidx.webkit.WebStorageCompat;
import androidx.webkit.WebViewFeature;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Every loaded page. A tab without a WebView is only a line in the core. */
final class Pages implements Part {
    private static final String SECRET = "privat-";
    /** Older engines lack what keeps the pages apart from VYRE. */
    private static final int OLDEST = 111;

    final Ask ask;
    final Loads loads;
    final Faces faces;
    final Choose choose;
    /** Slow things that have to happen in turn: pictures of sites and the list of downloads. */
    final ExecutorService work = Executors.newSingleThreadExecutor();

    private final Main m;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private final Box box;
    /** Looked at by the service workers' threads too. */
    private final Map<Long, Web> all = new ConcurrentHashMap<>();
    private Web front;
    /** The name of the private profile, as long as there is a private tab. */
    private String secret;
    /** Sites that have no https. The core has said that they may be opened anyway. */
    private final Set<String> plain = new HashSet<>();
    private volatile boolean guard = true;
    private boolean online = true, left;
    private static boolean stopped;
    private static Pages now;

    Pages(Main m) {
        this.m = m;
        now = this;
        box = new Box();
        ask = new Ask(m);
        loads = new Loads(m);
        faces = new Faces(m, work);
        choose = new Choose(m);
        if (canBePrivate()) for (String name : ProfileStore.getInstance().getAllProfileNames()) if (name.startsWith(SECRET)) forget(name);
        workers(ServiceWorkerController.getInstance());
        // The rules are put in order at the first question, and no page should wait for that.
        new Thread(() -> m.core.blocks("https://a.example/a.js", "https://b.example/")).start();
        listen();
    }

    /** Nothing here can work without it. Asked before anything else is made. */
    static boolean missing(Context c) {
        try {
            PackageInfo p = WebView.getCurrentWebViewPackage();
            return p == null || p.versionName == null || Main.number(p.versionName.split("\\.")[0]) < OLDEST;
        } catch (RuntimeException e) {
            return true;
        }
    }

    /** Where the pages are. Root gives it its place, and it never gets any insets. */
    View view() {
        return box;
    }

    /** The page on show. Null on the start page and where a page did not open. */
    Web front() {
        return front;
    }

    /** The page is seen: no other app and none of VYRE's own screens is over it. */
    boolean seen(Web w) {
        return w != null && w == front && open();
    }

    /** VYRE is in front with none of its own screens over the page, or over the start page. */
    boolean open() {
        return !left && (m.root.screen() == null || m.root.screen().view() == null);
    }

    boolean canBePrivate() {
        return WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE);
    }

    /** The name and version of what draws the pages. */
    String engine() {
        PackageInfo p = WebView.getCurrentWebViewPackage();
        return p == null ? "" : p.applicationInfo.loadLabel(m.getPackageManager()) + " " + p.versionName;
    }

    // --------------------------------------------------------------- Orders

    @Override public boolean order(String[] p) {
        switch (p[0]) {
            case "guard":
                for (Web w : all.values()) {
                    w.scripts();
                    w.ways();
                }
                return true;
            case "faces":
                faces.only(new HashSet<>(Arrays.asList(p).subList(1, p.length)));
                return true;
            case "clean":
                clean();
                return true;
            case "wipe":
                wipe(p[1]);
                return true;
            default:
        }
        if (p.length < 2) return false;
        long id;
        try {
            id = Long.parseLong(p[1]);
        } catch (NumberFormatException e) {
            return false;
        }
        if (p[0].equals("make")) {
            make(id, p[2].equals("1"), p[3].equals("1"), p.length > 4 ? all.get((long) Main.number(p[4])) : null);
            return true;
        }
        Web w = all.get(id);
        boolean on = p.length > 2 && p[2].equals("1");
        switch (p[0]) {
            case "front": show(w); return true;
            case "shield": if (w != null) w.shield(on); return true;
            case "load": if (w != null) load(w, p[2]); return true;
            case "hide":
                if (w != null) {
                    w.tellPlace();
                    w.onPause();
                }
                return true;
            // Android can only stop the timers of all pages at once. A page that is not seen is slowed down by the engine.
            case "sleep": if (w != null) w.onPause(); return true;
            case "wake": if (w != null && w == front) w.onResume(); return true;
            case "drop":
                if (w != null) {
                    drop(w);
                    alive(w);
                }
                return true;
            case "uncover": if (w != null) w.uncovered(); return true;
            case "step": if (w != null) w.step(Main.number(p[2])); return true;
            case "reload": if (w != null) w.anew(); return true;
            case "stop": if (w != null) w.stopLoading(); return true;
            case "place": if (w != null) w.place(Main.number(p[2])); return true;
            case "mute": if (w != null) w.mute(on); return true;
            case "desktop": if (w != null) w.desktop(on); return true;
            default: return false;
        }
    }

    private void make(long id, boolean hidden, boolean desktop, Web from) {
        if (all.containsKey(id)) return;
        boolean first = hidden && secret == null;
        if (first) secret = SECRET + UUID.randomUUID();
        Web w = new Web(m, id, hidden ? secret : null, desktop);
        if (first) workers(ProfileStore.getInstance().getProfile(secret).getServiceWorkerController());
        w.setVisibility(View.INVISIBLE);
        // WebView asks what it has been given, and not how tall it is: without this 100vh is 0 on every page.
        box.addView(w, new ViewGroup.LayoutParams(-1, -1));
        all.put(id, w);
        if (!left) timers(w, true);
        // A window can only be given to a page with the same cookies.
        if (from != null && from.secret == hidden) {
            w.window = true;
            // The user answered too late, and nothing will come to this tab.
            if (!from.open(w)) clock.post(() -> m.core.turn(Core.line("unused", id)));
        }
    }

    private void load(Web w, String url) {
        if (!Names.web(url)) {
            Log.w("VYRE", "An address that is not from the web");
            return;
        }
        if (url.startsWith("http:")) plain.add(Names.host(url));
        w.load(url);
        if (w.wreck && w == front) card(w);
    }

    /** Whether this site may be opened without https: at home, where nothing else exists, or because the user has said so. */
    boolean plain(String host) {
        return Names.local(host) || plain.contains(host);
    }

    private void show(Web w) {
        if (front != w) {
            full(front, null, null);
            if (front != null) ask.left(front);
        }
        front = w;
        for (Web o : all.values()) o.setVisibility(o == w ? View.VISIBLE : View.INVISIBLE);
        box.requestLayout();
        m.root.progress(w == null ? 100 : w.getProgress());
        if (w == null || w.drawn) m.root.ready();
        else card(w);
        if (w == null) return;
        if (!left) w.onResume();
        w.zoom(!m.root.game());
    }

    /** Stands in for a page that has nothing to show yet, for ten seconds at most. */
    private void card(Web w) {
        Map<String, String> tab = m.core.card("tab", w.id);
        // Then there are words in its place.
        if ("wrong".equals(tab.get("state"))) m.root.ready();
        else m.root.card(tab.getOrDefault("host", ""), tab.getOrDefault("title", ""));
    }

    private void drop(Web w) {
        if (front == w) {
            full(w, null, null);
            front = null;
        }
        ask.left(w);
        all.values().remove(w);
        box.removeView(w);
        w.end();
    }

    /** The page's process has ended, and with it every page that is loaded. Each says so by itself. */
    void gone(Web w) {
        if (all.get(w.id) != w) return;
        int why = w.hung ? 1 : ending != 0 && SystemClock.uptimeMillis() - ending < 5_000 && Objects.equals(w.session, ends) ? 2 : 0;
        w.hung = false;
        drop(w);
        // The core may make a new one at once, and the others have to be gone before that.
        clock.post(() -> m.core.turn(Core.line("!gone", w.id, why)));
    }

    /** When VYRE itself last ended a process, and whose. A page that is made at once can still get the old one, and goes with it. */
    private long ending;
    private String ends;

    void ending(Web by) {
        ending = SystemClock.uptimeMillis();
        ends = by.session;
    }

    /** The core has started again and knows of none of them. Also when the activity ends. */
    void dropAll() {
        for (Web w : all.values()) drop(w);
        if (!m.isDestroyed()) return;
        // The private tabs went with the window, and the new one does not know their profile.
        clean();
        if (net != null) m.getSystemService(ConnectivityManager.class).unregisterNetworkCallback(net);
        net = null;
        loads.end();
        clock.removeCallbacksAndMessages(null);
        work.shutdown();
    }

    @Override public void draw(String what) {
        if (what.equals("app")) {
            guard = !"0".equals(m.app.get("shield"));
            for (Web w : all.values()) w.look();
        }
        if (what.equals("bar") && front != null) front.zoom(!m.root.game());
    }

    // --------------------------------------------------------------- A sign of life

    /** Loading and heavy games can keep a page busy for some seconds. */
    private static final int PATIENCE = 8_000, LITTLE = 3_000;
    private final Runnable judge = this::judge;
    /** Who has been asked, without those in a process that has answered, and since when. */
    private final List<Web> asked = new ArrayList<>();
    private long since;
    private boolean owed;

    /**
     * Pages share a process, and one thread in it. If `gone` was stuck there, the others are
     * stuck as well, and WebView says nothing before somebody has touched one of them in vain.
     */
    void alive(Web gone) {
        owed = left;
        if (left || !asked.isEmpty()) return;
        // Many may go at the same time, and they have nothing more to say.
        clock.post(() -> {
            if (!asked.isEmpty() || all.isEmpty()) return;
            asked.addAll(all.values());
            since = SystemClock.uptimeMillis();
            for (Web w : all.values()) w.sign(() -> heard(w));
            clock.postDelayed(judge, gone != null && gone.deaf ? LITTLE : PATIENCE);
        });
    }

    /** A page has said something, and then all that share its process can. */
    void heard(Web w) {
        asked.removeIf(w::with);
        if (asked.isEmpty()) quiet();
        ask.awake(w);
    }

    private void quiet() {
        clock.removeCallbacks(judge);
        asked.clear();
    }

    private void judge() {
        List<Web> dumb = new ArrayList<>(asked);
        dumb.removeIf(w -> all.get(w.id) != w);
        quiet();
        if (dumb.isEmpty()) return;
        boolean calm = m.core.text("calm").trim().equals("1");
        // A page that is waiting for an answer from the user is silent with good reason. And what is written in another tab is only thrown away by somebody who can see the question.
        if (ask.since(since) || !calm && !(seen(front) && dumb.contains(front))) alive(null);
        else if (calm) dumb.get(0).stop();
        else ask.hung(front, false);
    }

    // --------------------------------------------------------------- Life

    /** The app has been left or is back. */
    void away(boolean away) {
        if (left == away) return;
        left = away;
        loads.away(away);
        boolean call = false;
        for (Web w : all.values()) call |= w.call;
        if (away) {
            // Android may hold everything still until VYRE is seen again, and then silence means nothing.
            owed |= !asked.isEmpty();
            quiet();
            if (front != null) {
                full(front, null, null);
                if (!front.call) front.onPause();
            }
            if (!call && !all.isEmpty()) timers(all.values().iterator().next(), false);
            work.execute(() -> CookieManager.getInstance().flush());
        } else {
            if (!all.isEmpty()) timers(all.values().iterator().next(), true);
            if (front != null) front.onResume();
            if (owed) alive(null);
        }
    }

    /** Any page stops and starts the timers of all there are and will be, so they may have to be started by a later one. */
    private void timers(Web any, boolean run) {
        if (now != this || stopped != run) return;
        stopped = !run;
        if (run) any.resumeTimers();
        else any.pauseTimers();
    }

    /** Tells the core how far down the page on show is, before it is saved. */
    void places() {
        if (front != null) front.tellPlace();
    }

    // --------------------------------------------------------------- The network

    private ConnectivityManager.NetworkCallback net;

    private void listen() {
        ConnectivityManager c = m.getSystemService(ConnectivityManager.class);
        online = c.getActiveNetwork() != null;
        net = new ConnectivityManager.NetworkCallback() {
            @Override public void onAvailable(Network n) {
                if (!online && !m.isDestroyed()) m.core.turn("!online");
                online = true;
            }

            @Override public void onLost(Network n) {
                online = false;
            }
        };
        c.registerDefaultNetworkCallback(net, clock);
    }

    boolean online() {
        return online;
    }

    // --------------------------------------------------------------- What sites save

    /** `session` is that of the page, null for an ordinary one. There are no cookies for a private session that is over, and another one must not lend it its own. */
    CookieManager jar(String session) {
        return session == null ? CookieManager.getInstance() : session.equals(secret) ? ProfileStore.getInstance().getProfile(secret).getCookieManager() : null;
    }

    /** What is not a tab but works for one: a site's script that goes on by itself. */
    private void workers(ServiceWorkerController c) {
        c.getServiceWorkerWebSettings().setAllowFileAccess(false);
        c.getServiceWorkerWebSettings().setAllowContentAccess(false);
        c.setServiceWorkerClient(new ServiceWorkerClient() {
            /** Not on the main thread, and an exception here ends the app. */
            @Override public WebResourceResponse shouldInterceptRequest(WebResourceRequest r) {
                try {
                    if (!guard) return null;
                    String from = "", host;
                    for (Map.Entry<String, String> h : r.getRequestHeaders().entrySet()) if (h.getKey().equalsIgnoreCase("Referer") || from.isEmpty() && h.getKey().equalsIgnoreCase("Origin")) from = h.getValue();
                    host = Names.host(from);
                    if (host.isEmpty()) return null;
                    for (Web w : all.values()) if (!w.guarded() && Names.host(w.address()).equals(host)) return null;
                    return m.core.blocks(r.getUrl().toString(), from) ? Web.nothing() : null;
                } catch (RuntimeException e) {
                    return null;
                }
            }
        });
    }

    /** The last private tab is gone. Its profile can only be deleted when VYRE starts the next time, so it is emptied now. */
    @SuppressLint("RequiresFeature")
    private void clean() {
        if (secret == null) return;
        String name = secret;
        secret = null;
        Profile p = ProfileStore.getInstance().getProfile(name);
        if (p == null) return;
        p.getCookieManager().removeAllCookies(null);
        p.getGeolocationPermissions().clearAll();
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DELETE_BROWSING_DATA)) WebStorageCompat.deleteBrowsingData(p.getWebStorage(), () -> forget(name));
        else p.getWebStorage().deleteAllData();
        forget(name);
    }

    private static void forget(String name) {
        try {
            ProfileStore.getInstance().deleteProfile(name);
        } catch (IllegalStateException e) {
            // Android keeps a profile that has been used until the process ends.
            Log.i("VYRE", "A private profile is emptied and is deleted at the next start");
        }
    }

    /** Whether what one site has saved can be deleted by itself. */
    boolean canWipe() {
        return WebViewFeature.isFeatureSupported(WebViewFeature.DELETE_BROWSING_DATA);
    }

    @SuppressLint("RequiresFeature")
    private void wipe(String site) {
        boolean every = site.equals("*");
        if (every) faces.clear();
        for (WebStorage s : secret == null ? new WebStorage[] {WebStorage.getInstance()} : new WebStorage[] {WebStorage.getInstance(), ProfileStore.getInstance().getProfile(secret).getWebStorage()}) {
            if (canWipe()) {
                if (every) WebStorageCompat.deleteBrowsingData(s, () -> {});
                else WebStorageCompat.deleteBrowsingDataForSite(s, site, () -> {});
            } else if (every) {
                s.deleteAllData();
            }
        }
        if (!every || canWipe()) return;
        CookieManager.getInstance().removeAllCookies(null);
        if (secret != null) jar(secret).removeAllCookies(null);
        // The cache belongs to the profile, but only a page can empty it.
        boolean mine = false;
        for (Web w : all.values()) {
            w.clearCache(true);
            mine |= !w.secret;
        }
        if (mine) return;
        WebView w = new WebView(m);
        w.clearCache(true);
        w.destroy();
    }

    /** A site's own picture, 48 x 48. Null when it has none, and always for private tabs. */
    Bitmap face(String host) {
        return m.look.secret ? null : faces.get(host);
    }

    // --------------------------------------------------------------- Full-screen video

    private Web filled;
    private WebChromeClient.CustomViewCallback leave;
    private int turned;

    /** The page has a view for the whole screen, or null when it wants its own place back. */
    void full(Web w, View v, WebChromeClient.CustomViewCallback end) {
        if (v == null) {
            if (filled == null || filled != w) return;
            filled = null;
            WebChromeClient.CustomViewCallback tell = leave;
            leave = null;
            m.root.full(null);
            m.setRequestedOrientation(turned);
            if (tell != null) tell.onCustomViewHidden();
            return;
        }
        if (w != front || filled != null) {
            end.onCustomViewHidden();
            return;
        }
        filled = w;
        leave = end;
        turned = m.getRequestedOrientation();
        FrameLayout black = new FrameLayout(m);
        black.setBackgroundColor(Color.BLACK);
        black.setKeepScreenOn(true);
        black.addView(v, new FrameLayout.LayoutParams(-1, -1));
        m.root.full(black);
        turn(w, 10);
    }

    /** Only a film that is wider than tall turns the phone. A part from another site is most often a player, and cannot be looked into. */
    private void turn(Web w, int tries) {
        if (filled != w || tries == 0) return;
        w.ask("(()=>{const e=document.fullscreenElement,v=e&&(e.matches('video,iframe')?e:e.querySelector('video,iframe'));if(!e||v&&v.matches('video')&&!v.videoWidth)return'';return v&&(v.matches('iframe')||v.videoWidth>v.videoHeight)?'wide':'other'})()", s -> {
            if (filled != w) return;
            if (s.equals("wide")) m.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
            // WebView gives the view away before the page itself knows that it fills the screen.
            else if (s.isEmpty()) clock.postDelayed(() -> turn(w, tries - 1), 200);
        });
    }

    /** Back or VYRE's own button. The page is told, but its answer is not waited for: it may never come. */
    void leaveFull() {
        full(filled, null, null);
    }

    // --------------------------------------------------------------- Print, and answers from Android

    /** Android's print view for the page on show. */
    void print() {
        if (front == null) return;
        String title = front.getTitle(), name = title == null || title.isEmpty() ? Names.host(front.address()) : Names.cut(Names.text(title, 100), 100);
        try {
            m.getSystemService(PrintManager.class).print(name, front.createPrintDocumentAdapter(name), null);
        } catch (RuntimeException e) {
            Log.w("VYRE", "The page could not be printed: " + e.getClass().getSimpleName());
        }
    }

    /** The answers to what this part has asked Android. Request numbers below 100 are its own. */
    void result(int request, int result, Intent data) {
        choose.result(request, result, data);
    }

    void allowed(int request, String[] names, int[] results) {
        boolean yes = results.length > 0 && Arrays.stream(results).anyMatch(r -> r == 0);
        if (request == Choose.CAMERA) choose.allowed(yes);
        else ask.allowed(request, names, results);
    }

    // --------------------------------------------------------------- Places

    /** Only the page on show follows when the place changes. The others would all draw anew for nothing. */
    private final class Box extends ViewGroup {
        Box() {
            super(m);
        }

        @Override protected void onMeasure(int w, int h) {
            setMeasuredDimension(MeasureSpec.getSize(w), MeasureSpec.getSize(h));
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                if (v != front && v.getWidth() > 0) continue;
                v.measure(MeasureSpec.makeMeasureSpec(r - l, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(b - t, MeasureSpec.EXACTLY));
                v.layout(0, 0, r - l, b - t);
            }
        }
    }
}
