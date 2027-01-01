package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.content.pm.PackageInfo;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Rect;
import android.graphics.drawable.ColorDrawable;
import android.net.http.SslError;
import android.os.Handler;
import android.os.Looper;
import android.os.Message;
import android.os.SystemClock;
import android.view.ActionMode;
import android.view.Menu;
import android.view.MenuItem;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.webkit.GeolocationPermissions;
import android.webkit.HttpAuthHandler;
import android.webkit.JsPromptResult;
import android.webkit.JsResult;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SafeBrowsingResponse;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebBackForwardList;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebViewRenderProcess;
import android.webkit.WebViewRenderProcessClient;
import androidx.webkit.ScriptHandler;
import androidx.webkit.UserAgentMetadata;
import androidx.webkit.WebSettingsCompat;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;
import androidx.webkit.WebViewMediaIntegrityApiStatusConfig;
import java.io.ByteArrayInputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/** One page. It is made here and nowhere else, so every one has the same protection. */
@SuppressLint("ViewConstructor")
final class Web extends WebView {
    /** Pages with a fixed width in mind get it, also when they ask for the width of the phone. */
    private static final String WIDE = "(()=>{if(window!==top)return;const w='width=1100';const fix=n=>{if(n.nodeName==='META'&&/^viewport$/i.test(n.name)&&n.content!==w)n.content=w};"
            + "new MutationObserver(l=>{for(const r of l)for(const n of r.addedNodes)fix(n)}).observe(document,{childList:true,subtree:true})})();";
    /** How many words a page may send in a second before it is no longer listened to. */
    private static final int WORDS = 100;

    final long id;
    final boolean secret;
    /** The private session it belongs to, or null. There may be another one later. */
    final String session;
    /** A script opened it, so a script may close it. */
    boolean window;
    /** It has the camera or the microphone. */
    boolean call;
    /** The process does not answer, and the user knows. */
    boolean hung;
    /** WebView has said that the process does not answer, and not yet that it does again. */
    boolean deaf;
    /** The page has drawn something since it was made. */
    boolean drawn;
    /** What it has to show is WebView's own error page. */
    boolean wreck;
    /** How many documents have been shown in it. */
    int opened;
    /** The window that a page has asked for and nobody has answered yet. */
    Message waiting;
    /** One has just been given away, and WebView has not taken it yet. */
    private boolean giving;
    private int refusals;

    private final Main m;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private ScriptHandler script, wide;
    private boolean gone, desktop;

    // Read by WebView's own threads.
    /** The document on show. */
    private volatile String address = "";
    /** Where the page is on its way, or null. */
    private volatile String coming;
    /** About how much there is in the list of the way back. An address can be two million characters, and VYRE ends when WebView has no memory for a copy of them all. */
    private long weight;
    /** The last address that a form was sent to. It cannot be asked for again. */
    private volatile String posted = "";
    private final Ward ward = new Ward();
    /** Whether Shield is on for what lies before and after this page. These threads may not ask the core. */
    private volatile Map<String, Boolean> ways = Map.of();
    private final AtomicInteger stopped = new AtomicInteger();
    /** What was stopped on the page that is still on the screen while another one is on its way, or -1. */
    private volatile int before = -1;
    private final AtomicBoolean counting = new AtomicBoolean();

    private boolean busy, begun, refused, looking;
    private int status = 200, icons, words;
    private long second, placed;
    /** When somebody last set something on its way here, or 0 when the page has gone on by itself since then. */
    private volatile long wanted;
    private String failed = "";

    // What waits to be told, so that a page cannot keep the core busy.
    private String title, form, sound;
    private boolean game, moved, soon;

    // How often the page has asked something in a row, and the sites that may not any more.
    private int asked;
    private long askedAt;
    private final Set<String> silent = new HashSet<>();

    /** `session` is the name of the private one's profile, or null. */
    @SuppressWarnings({"deprecation", "removal"})
    @SuppressLint({"SetJavaScriptEnabled", "RequiresFeature"})
    Web(Main m, long id, String session, boolean desktop) {
        super(m);
        this.m = m;
        this.id = id;
        this.session = session;
        secret = session != null;
        // Has to be the first thing that happens to a WebView.
        if (secret) WebViewCompat.setProfile(this, session);
        WebSettings s = getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        s.setSupportMultipleWindows(true);
        // The engine would stop a window that nobody asked for without a word. Here it is stopped in onCreateWindow, and the user is told.
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setDisabledActionModeMenuItems(WebSettings.MENU_ITEM_WEB_SEARCH);
        if (WebViewFeature.isFeatureSupported(WebViewFeature.HYPERLINK_CONTEXT_MENU_ITEMS)) WebSettingsCompat.setHyperlinkContextMenuItems(s, WebSettingsCompat.HYPERLINK_CONTEXT_MENU_DISABLED);
        // No more about VYRE and the phone to anybody than a browser has to say. A site that asks Google to vouch for the app, and one that measures what advertisements lead to, gets no.
        if (WebViewFeature.isFeatureSupported(WebViewFeature.REQUESTED_WITH_HEADER_ALLOW_LIST)) WebSettingsCompat.setRequestedWithHeaderOriginAllowList(s, Set.of());
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEBVIEW_MEDIA_INTEGRITY_API_STATUS)) WebSettingsCompat.setWebViewMediaIntegrityApiStatus(s, new WebViewMediaIntegrityApiStatusConfig.Builder(WebViewMediaIntegrityApiStatusConfig.WEBVIEW_MEDIA_INTEGRITY_API_DISABLED).build());
        if (WebViewFeature.isFeatureSupported(WebViewFeature.ATTRIBUTION_REGISTRATION_BEHAVIOR)) WebSettingsCompat.setAttributionRegistrationBehavior(s, WebSettingsCompat.ATTRIBUTION_BEHAVIOR_DISABLED);
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOWNLOAD_FAVICONS_ENABLED)) WebSettingsCompat.setDownloadFaviconsEnabled(s, !secret);
        m.pages.jar(session).setAcceptThirdPartyCookies(this, false);
        setRendererPriorityPolicy(RENDERER_PRIORITY_IMPORTANT, true);
        look();
        desktop(desktop);
        listen();
        scripts();
        setWebViewClient(new Client());
        setWebChromeClient(new Chrome());
        setWebViewRenderProcessClient(new Renderer());
        setDownloadListener((url, agent, disposition, type, size) -> {
            // A page may be on its way all the same, when the file came from a frame.
            if (itself(url)) ward.stays();
            m.pages.loads.wanted(this, url, disposition, type, size);
        });
        setOnLongClickListener(v -> Links.held(m, this));
    }

    // --------------------------------------------------------------- Telling the core

    /** Tells the core about this page, unless it has been put away. */
    private void tell(String event, Object... more) {
        if (!gone) m.core.turn(line(event, more));
    }

    private String line(String event, Object... more) {
        Object[] line = new Object[more.length + 2];
        line[0] = event;
        line[1] = id;
        System.arraycopy(more, 0, line, 2, more.length);
        return Core.line(line);
    }

    /** Tells at most ten times a second what a page can change as often as it likes. */
    private void soon() {
        if (soon) return;
        soon = true;
        clock.postDelayed(this::flush, 100);
    }

    private void flush() {
        soon = false;
        if (gone) return;
        List<String> lines = new ArrayList<>();
        if (moved) {
            lines.add(line("!address", Names.told(address)));
            trail(lines);
        }
        if (title != null) lines.add(line("!title", title));
        if (form != null) lines.add(line("!word", form));
        if (sound != null) lines.add(line("!word", sound));
        if (game) lines.add(line("!word", "spel"));
        moved = game = false;
        title = form = sound = null;
        if (!lines.isEmpty()) m.core.turn(lines.toArray(new String[0]));
    }

    private void trail(List<String> lines) {
        // The list can be far ahead of what has been told here: fifty, each just under this, still fit.
        if (weight > 500_000) return;
        WebBackForwardList list = copyBackForwardList();
        int here = list.getCurrentIndex(), from = Math.max(0, here - 15), to = Math.min(list.getSize(), from + 30);
        if (here < 0) return;
        Object[] row = new Object[to - from + 1];
        row[0] = here - from;
        for (int i = from; i < to; i++) row[i - from + 1] = Names.listed(list.getItemAtIndex(i).getUrl());
        lines.add(line("!trail", row));
        ways();
    }

    /** Also when Shield has been paused somewhere or is on again. */
    void ways() {
        WebBackForwardList list = copyBackForwardList();
        int here = list.getCurrentIndex();
        Map<String, Boolean> sites = new HashMap<>(), all = new HashMap<>();
        for (int i = Math.max(0, here - 15); i < Math.min(list.getSize(), here + 15); i++) {
            String url = Names.page(list.getItemAtIndex(i).getUrl());
            all.put(url, sites.computeIfAbsent(Names.host(url), h -> guards(url)));
        }
        ways = all;
    }

    private boolean guards(String url) {
        String on = m.core.text("guarded", url).trim();
        return on.isEmpty() ? ward.here() : on.equals("1");
    }

    // --------------------------------------------------------------- What the page says

    /** A page can send any words here, so only a few short ones from the page itself count. See WATCH in shield.blood. */
    @SuppressLint("RequiresFeature")
    private void listen() {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) return;
        WebViewCompat.addWebMessageListener(this, "vyreDoor", Set.of("*"), (view, message, origin, main, reply) -> {
            long now = SystemClock.uptimeMillis();
            if (now - second > 1000) {
                second = now;
                words = 0;
            }
            if (++words == WORDS) {
                // Nobody who means well says so much. The door is opened again for the next page.
                WebViewCompat.removeWebMessageListener(this, "vyreDoor");
                return;
            }
            String word = main && words < WORDS ? message.getData() : null;
            if (word == null || word.length() > 16) return;
            switch (word) {
                case "form": case "klar": form = word; break;
                case "media": case "tyst": sound = word; break;
                case "spel": game = true; break;
                default: return;
            }
            soon();
        });
    }

    /** The page script runs before the page's own. Set again when Shield changes. */
    @SuppressLint("RequiresFeature")
    void scripts() {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) return;
        if (script != null) script.remove();
        script = WebViewCompat.addDocumentStartJavaScript(this, m.core.text("script"), Set.of("*"));
        if (wide != null) wide.remove();
        wide = desktop ? WebViewCompat.addDocumentStartJavaScript(this, WIDE, Set.of("*")) : null;
    }

    // --------------------------------------------------------------- What the core and the settings decide

    /** Shield has changed. The core says so before a page is loaded too, and for the one on show that is then too early. */
    void shield(boolean on) {
        String to = coming;
        ward.turn(address, address.isEmpty() ? on : guards(address));
        if (to != null) ward.turn(to, guards(to));
    }

    /** Whether Shield is on for the page on show. */
    boolean guarded() {
        return ward.here();
    }

    /** What a request says of the page that it comes from: its address, only its site, or nothing. */
    static String from(WebResourceRequest r) {
        String from = "";
        for (Map.Entry<String, String> h : r.getRequestHeaders().entrySet()) if (h.getKey().equalsIgnoreCase("Referer") || from.isEmpty() && h.getKey().equalsIgnoreCase("Origin")) from = h.getValue();
        return from;
    }

    /** The address of the document on show, not of one that is on its way. */
    String address() {
        return address;
    }

    void load(String url) {
        boolean again = wreck && posted.equals(url) && address.equals(url);
        // Not when the page itself goes on, or when a tab is opened again at a start or because the network is back.
        if (m.core.asked()) {
            ordered();
            wanted = SystemClock.uptimeMillis();
        }
        refused = false;
        failed = "";
        going(url);
        busy = true;
        // What was written in a form is only left in WebView. It asks before it sends it again.
        if (again) reload();
        else loadUrl(url);
    }

    void anew() {
        ordered();
        coming = address;
        reload();
    }

    void step(int way) {
        ordered();
        goBackOrForward(way);
    }

    /** The user has read why a page did not open and is back at the one under it. Where that one is the core knows: it has been told all the time. */
    void uncovered() {
        ordered();
        tell("!stopped", stopped.get());
    }

    /** The user wants something of the page, so what it was refused before is forgotten. */
    private void ordered() {
        refused = false;
        failed = "";
        asked = 0;
        silent.clear();
    }

    @SuppressLint("RequiresFeature")
    void look() {
        WebSettings s = getSettings();
        // What a page that says nothing about colours stands on, also in dark theme: its text is black.
        setBackgroundColor(Color.WHITE);
        // WebView does not follow Android's text size while it lives.
        s.setTextZoom(Math.round(getResources().getConfiguration().fontScale * Math.max(50, Main.number(m.app.getOrDefault("size", "100")))));
        s.setSafeBrowsingEnabled(!"0".equals(m.app.get("warn")));
        if (WebViewFeature.isFeatureSupported(WebViewFeature.ALGORITHMIC_DARKENING)) WebSettingsCompat.setAlgorithmicDarkeningAllowed(s, Main.is(m.app, "darken"));
        if (wreck) veil(true);
    }

    /** Game mode: two thumbs on the glass must not zoom. */
    void zoom(boolean on) {
        if (getSettings().supportZoom() != on) getSettings().setSupportZoom(on);
    }

    @SuppressLint("RequiresFeature")
    void mute(boolean on) {
        if (WebViewFeature.isFeatureSupported(WebViewFeature.MUTE_AUDIO)) WebViewCompat.setAudioMuted(this, on);
    }

    /**
     * What a page is told about the browser. WebView's own text says that it is part of an app, and
     * many sites then ask for a "real" browser.
     */
    @SuppressLint("RequiresFeature")
    void desktop(boolean on) {
        boolean again = desktop != on;
        desktop = on;
        PackageInfo engine = getCurrentWebViewPackage();
        String full = engine == null || engine.versionName == null ? "120.0.0.0" : engine.versionName, major = full.split("\\.")[0];
        boolean small = !on && getResources().getConfiguration().smallestScreenWidthDp < 600;
        WebSettings s = getSettings();
        s.setUserAgentString("Mozilla/5.0 (" + (on ? "X11; Linux x86_64" : "Linux; Android 10; K") + ") AppleWebKit/537.36 (KHTML, like Gecko) Chrome/" + major + ".0.0.0 " + (small ? "Mobile " : "") + "Safari/537.36");
        if (WebViewFeature.isFeatureSupported(WebViewFeature.USER_AGENT_METADATA)) try {
            UserAgentMetadata.Builder b = new UserAgentMetadata.Builder().setMobile(small).setPlatform(on ? "Linux" : "Android").setFullVersion(full).setModel("").setBrandVersionList(List.of(
                    brand("Chromium", major, full), brand("Not)A;Brand", "99", "99.0.0.0"), brand("VYRE", major, full)));
            WebSettingsCompat.setUserAgentMetadata(s, (on ? b.setPlatformVersion("").setArchitecture("x86").setBitness(64) : b.setPlatformVersion("10.0.0").setArchitecture("")).build());
        } catch (UnsupportedOperationException | IllegalArgumentException e) {
            // Some versions say that they can, and cannot.
            android.util.Log.w("VYRE", "No own name for the browser: " + e.getClass().getSimpleName());
        }
        if (again && script != null) scripts();
    }

    private static UserAgentMetadata.BrandVersion brand(String name, String major, String full) {
        return new UserAgentMetadata.BrandVersion.Builder().setBrand(name).setMajorVersion(major).setFullVersion(full).build();
    }

    void end() {
        gone = true;
        clock.removeCallbacksAndMessages(null);
        forget();
        if (hung) stop();
        else stopLoading();
        destroy();
    }

    /** The ordinary pages share one process, and the private ones another. */
    boolean with(Web w) {
        return Objects.equals(session, w.session);
    }

    /** Ends the process, and with it every page that shares it. */
    void stop() {
        WebViewRenderProcess all = getWebViewRenderProcess();
        if (all == null) return;
        m.pages.ending(this);
        all.terminate();
    }

    // --------------------------------------------------------------- The place on the page

    /** Goes there as soon as the page is long enough. A finger that comes first decides. */
    void place(int y) {
        placed = y <= 0 ? 0 : SystemClock.uptimeMillis() + 5000;
        if (y > 0) seek(y);
    }

    private void seek(int y) {
        if (gone || placed == 0) return;
        if (computeVerticalScrollRange() - getHeight() >= y || SystemClock.uptimeMillis() > placed) {
            placed = 0;
            scrollTo(0, Math.max(0, Math.min(y, computeVerticalScrollRange() - getHeight())));
        } else {
            clock.postDelayed(() -> seek(y), 100);
        }
    }

    private final Runnable place = this::tellPlace;

    void tellPlace() {
        clock.removeCallbacks(place);
        if (begun && !busy && placed == 0) tell("!place", Math.max(0, getScrollY()));
    }

    @Override protected void onScrollChanged(int l, int t, int before, int above) {
        super.onScrollChanged(l, t, before, above);
        // WebView scrolls before this class has got its own fields.
        if (clock == null || gone) return;
        clock.removeCallbacks(place);
        clock.postDelayed(place, 1000);
        if (front()) m.root.scrolled(t, above);
    }

    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        int what = e.getActionMasked();
        if (what == MotionEvent.ACTION_DOWN) placed = 0;
        if (front() && (what == MotionEvent.ACTION_DOWN || what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL)) m.root.finger(what == MotionEvent.ACTION_DOWN);
        return super.onTouchEvent(e);
    }

    boolean front() {
        return m.pages != null && m.pages.front() == this;
    }

    // --------------------------------------------------------------- Writing and choosing text

    @Override public InputConnection onCreateInputConnection(EditorInfo info) {
        InputConnection c = super.onCreateInputConnection(info);
        // The keyboard must not remember what is written here.
        if (secret) info.imeOptions |= EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
        return c;
    }

    @Override public ActionMode startActionMode(ActionMode.Callback callback, int type) {
        return super.startActionMode(type == ActionMode.TYPE_FLOATING ? new Chosen(callback) : callback, type);
    }

    /** Android's own menu for chosen text, with a search that stays in this tab's folder and is private when the tab is. */
    private final class Chosen extends ActionMode.Callback2 {
        private static final int SEARCH = 0x5659;
        private final ActionMode.Callback own;

        Chosen(ActionMode.Callback own) {
            this.own = own;
        }

        @Override public boolean onCreateActionMode(ActionMode mode, Menu menu) {
            return own.onCreateActionMode(mode, menu);
        }

        @Override public boolean onPrepareActionMode(ActionMode mode, Menu menu) {
            boolean changed = own.onPrepareActionMode(mode, menu);
            // VYRE offers a search to other apps. Here that would come back as an ordinary tab.
            for (int i = menu.size() - 1; i >= 0; i--) {
                MenuItem o = menu.getItem(i);
                if (o.getIntent() != null && o.getIntent().getComponent() != null && o.getIntent().getComponent().getPackageName().equals(m.getPackageName())) menu.removeItem(o.getItemId());
            }
            if (menu.findItem(SEARCH) == null) menu.add(Menu.NONE, SEARCH, 50, m.core.say("Sök med %1", m.tab.getOrDefault("engine", ""))).setShowAsAction(MenuItem.SHOW_AS_ACTION_IF_ROOM);
            return changed;
        }

        @Override public boolean onActionItemClicked(ActionMode mode, MenuItem item) {
            if (item.getItemId() != SEARCH) return own.onActionItemClicked(mode, item);
            ask("String(getSelection()).slice(0,1000)", s -> {
                if (!s.trim().isEmpty()) m.core.turn(Core.line("open", s, "front", id));
            });
            mode.finish();
            return true;
        }

        @Override public void onDestroyActionMode(ActionMode mode) {
            own.onDestroyActionMode(mode);
        }

        @Override public void onGetContentRect(ActionMode mode, View view, Rect out) {
            if (own instanceof ActionMode.Callback2) ((ActionMode.Callback2) own).onGetContentRect(mode, view, out);
            else super.onGetContentRect(mode, view, out);
        }
    }

    /** Asks the page for a text. The page can answer what it wants. */
    void ask(String code, java.util.function.Consumer<String> answer) {
        evaluateJavascript(code, json -> {
            if (gone || json == null || !json.startsWith("\"")) return;
            try {
                answer.accept(new org.json.JSONArray("[" + json + "]").getString(0));
            } catch (org.json.JSONException e) {
                android.util.Log.w("VYRE", "An answer from a page could not be read");
            }
        });
    }

    // --------------------------------------------------------------- Questions in a row

    /** How many times the page has asked something without half a minute between. */
    int again() {
        long now = SystemClock.uptimeMillis();
        if (now - askedAt > 30_000) asked = 0;
        askedAt = now;
        return ++asked;
    }

    /** The user has seen a question from the page until now. */
    void answered() {
        askedAt = SystemClock.uptimeMillis();
    }

    boolean silent(String site) {
        return silent.contains(site);
    }

    void silence(String site, boolean on) {
        if (on) silent.add(site);
        else silent.remove(site);
    }

    /** The user chose not to leave the page, so nothing is on its way any more. */
    void stays() {
        arrived();
        ward.stays();
        // With nothing there but WebView's own error page, the reason comes back.
        if (wreck) tell("stop");
        else tell("!loading", 0);
    }

    // --------------------------------------------------------------- Windows

    /** Gives the window that the page asked for to `child`, or to nobody. False when there is none any more. */
    boolean open(Web child) {
        Message msg = waiting;
        waiting = null;
        clock.removeCallbacks(late);
        if (msg == null) return false;
        ((WebViewTransport) msg.obj).setWebView(child);
        // WebView has room for one window that nobody has taken. A no has to reach it before the next one comes, or it would be that one's.
        if (child == null) {
            msg.getTarget().dispatchMessage(msg);
            return true;
        }
        msg.sendToTarget();
        giving = true;
        clock.post(() -> giving = false);
        // A window that the page writes in itself never says that it has begun.
        child.clock.postDelayed(() -> {
            if (child.begun || child.busy || child.coming != null) return;
            child.ready();
            child.looked(() -> { });
        }, 600);
        // Nobody gets a window without having touched something.
        child.wanted = SystemClock.uptimeMillis();
        return true;
    }

    /** A page can write in a window that it has opened, and WebView says nothing about it. `then` runs when it is known whether one has. */
    void looked(Runnable then) {
        if (begun || !window) {
            then.run();
            return;
        }
        // To ask an empty window makes WebView say that about:blank has begun in it.
        looking = true;
        evaluateJavascript("document.body&&document.body.firstChild?1:0", s -> {
            clock.post(() -> looking = false);
            if (gone) return;
            if (s.equals("1") && !begun) {
                begun = true;
                tell("!started", "about:blank");
                if (!busy) tell("!loading", 0);
            }
            then.run();
        });
    }

    /** Runs `then` when the page answers. A page that is stuck never does. */
    void sign(Runnable then) {
        // As in looked(): an empty window is still empty when it has been asked.
        if (!begun) looking = true;
        evaluateJavascript("1", x -> {
            clock.post(() -> looking = false);
            then.run();
        });
    }

    private final Runnable late = this::forget;

    void forget() {
        if (waiting != null) open(null);
    }

    // --------------------------------------------------------------- Loading

    /** Something is on its way to `url`. Shield has to be right before the new page's first requests, which come before the core has heard of it. */
    private void going(String url) {
        coming = url;
        ward.coming(url, guards(url));
    }

    /** Whatever was on its way is here, or never came. */
    private void arrived() {
        coming = null;
        ward.still();
        if (before >= 0) stopped.addAndGet(before);
        before = -1;
    }

    /** `url` is that of the page itself, not of a picture on it. */
    private boolean itself(String url) {
        String to = coming;
        return to != null && Names.page(to).equals(Names.page(url));
    }

    /** Nothing is loading. If no page came it was a file, or an empty answer, and what is on the screen is what was there. */
    private void still() {
        if (busy) return;
        arrived();
        tell("!loading", 0);
    }

    private void fail(String kind, Object code, String url) {
        arrived();
        refused = false;
        failed = Names.page(url);
        tell("!failed", kind, code, Names.told(url));
    }

    private void count() {
        counting.set(false);
        if (!busy && !gone) tell("!stopped", stopped.get());
    }

    private void ready() {
        if (gone || drawn || wreck) return;
        drawn = true;
        veil(false);
        if (front()) m.root.ready();
    }

    /** WebView's own error page is never seen. Ours stands over it, and while another try is on its way an empty page does. */
    private void veil(boolean on) {
        setForeground(on ? new ColorDrawable(m.look.page) : null);
        setImportantForAccessibility(on ? IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS : IMPORTANT_FOR_ACCESSIBILITY_AUTO);
    }

    private final class Client extends WebViewClient {
        /** The new document has taken the old one's place. WebView also says it before an error, and about a window that its opener writes in. */
        @Override public void onPageStarted(WebView v, String url, Bitmap icon) {
            // It is said about a dangerous page too, which never comes.
            if (gone || refused && failed.equals(Names.page(url)) || looking && !begun && url.equals("about:blank")) return;
            m.pages.heard(Web.this);
            begun = true;
            wreck = false;
            opened++;
            call = false;
            // The new page's first requests may have been stopped already.
            if (before < 0) stopped.set(0);
            before = -1;
            // The core will say the same, but the page does not wait for it.
            ward.begun(url, guards(url));
            arrived();
            icons = 0;
            if (refusals >= 5) getSettings().setJavaScriptCanOpenWindowsAutomatically(true);
            refusals = 0;
            title = form = sound = null;
            moved = game = false;
            m.pages.ask.left(Web.this);
            if (words >= WORDS) {
                words = 0;
                listen();
            }
            // Under a warning the page before goes on. Then doUpdateVisitedHistory tells where it is, and the warning stays.
            if (!refused) {
                address = url;
                tell("!started", Names.told(url));
            }
            // At the latest a moment after the document has come, also when it draws nothing.
            if (!drawn) clock.postDelayed(Web.this::ready, 1200);
        }

        @Override public void onPageCommitVisible(WebView v, String url) {
            if (gone || drawn) return;
            postVisualStateCallback(1, new VisualStateCallback() {
                @Override public void onComplete(long n) {
                    ready();
                }
            });
        }

        @Override public void doUpdateVisitedHistory(WebView v, String url, boolean again) {
            if (gone) return;
            address = url;
            weight += url.length() - weight / 50;
            moved = true;
            // A new document is told at once. A page that only writes a new address for itself can do so all the time.
            if (soon) return;
            flush();
            soon = true;
            clock.postDelayed(Web.this::flush, 100);
        }

        @Override public void onPageFinished(WebView v, String url) {
            if (gone) return;
            int was = status;
            status = 200;
            if (refused) return;
            moved = true;
            flush();
            tell("!finished", was);
            if (stopped.get() > 0) tell("!stopped", stopped.get());
        }

        /** Not on the main thread, and an exception here ends the app. */
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            try {
                String url = r.getUrl().toString();
                if (r.isForMainFrame()) {
                    if ("POST".equals(r.getMethod())) {
                        posted = url;
                        wanted = r.hasGesture() ? SystemClock.uptimeMillis() : 0;
                    }
                    coming = url;
                    Boolean on = ways.get(Names.page(url));
                    ward.coming(url, on != null ? on : ward.here());
                    // Where a form goes WebView has not told. The answer takes longer than to ask.
                    if (on == null) clock.post(() -> {
                        if (!gone && url.equals(coming)) going(url);
                    });
                    int old = stopped.getAndSet(0);
                    if (before < 0) before = old;
                    return null;
                }
                String from = from(r);
                if (!ward.guards(from)) return null;
                String page = ward.page(from);
                if (!m.core.blocks(url, page == null ? address : page)) return null;
                stopped.incrementAndGet();
                if (counting.compareAndSet(false, true)) clock.postDelayed(Web.this::count, 2000);
                return nothing();
            } catch (RuntimeException e) {
                return null;
            }
        }

        /** Only for what is tapped, what the page does by itself and where a server sends us. Not for what the core has ordered. */
        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (gone) return true;
            String url = r.getUrl().toString(), scheme = Names.scheme(url);
            switch (scheme) {
                case "https": case "http":
                    if (!r.isForMainFrame()) return false;
                    if (r.hasGesture()) wanted = SystemClock.uptimeMillis();
                    else if (!r.isRedirect()) wanted = 0;
                    if (scheme.equals("http") && !m.pages.plain(Names.host(url))) {
                        going(url);
                        tell("!link", Names.told(url), r.isRedirect() ? 1 : 0);
                        return true;
                    }
                    going(url);
                    return false;
                case "about": case "blob": case "data": return false;
                default:
                    // When a server sends us there WebView no longer knows of the finger that began it.
                    boolean hand = r.hasGesture() || r.isRedirect() && r.isForMainFrame() && wanted != 0 && SystemClock.uptimeMillis() - wanted < 20_000;
                    // The answer may take this page away, and WebView is still in the middle of asking.
                    clock.post(() -> looked(() -> m.pages.ask.outside(Web.this, url, hand)));
                    return true;
            }
        }

        @Override public void onFormResubmission(WebView v, Message no, Message yes) {
            m.pages.ask.resend(Web.this, no, yes);
        }

        @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse answer) {
            if (r.isForMainFrame()) status = answer.getStatusCode();
        }

        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            String url = r.getUrl().toString(), text = String.valueOf(e.getDescription());
            if (gone || !r.isForMainFrame() || text.contains("ERR_ABORTED")) return;
            // The reason has been told already, and this only says that nothing came.
            if (failed.equals(Names.page(url))) return;
            wreck = true;
            drawn = false;
            veil(true);
            // Back to the answer to a form, which the site does not let anybody keep. It is not the network that is missing.
            boolean form = text.contains("ERR_CACHE_MISS");
            if (form) posted = url;
            int code = e.getErrorCode();
            fail(form ? "other" : code == ERROR_UNSAFE_RESOURCE ? "danger" : !m.pages.online() && !Names.here(Names.host(url)) ? "offline" : code == ERROR_HOST_LOOKUP ? "host"
                    : code == ERROR_CONNECT || code == ERROR_TIMEOUT || code == ERROR_IO ? "silent" : "other", text, url);
        }

        /** There is no way past a bad certificate. */
        @SuppressLint("WebViewClientOnReceivedSslError")
        @Override public void onReceivedSslError(WebView v, SslErrorHandler h, SslError e) {
            h.cancel();
            if (!gone && itself(e.getUrl())) fail("cert", e.getPrimaryError(), e.getUrl());
        }

        /** The page is not opened, and Google is not told that somebody tried. */
        @Override public void onSafeBrowsingHit(WebView v, WebResourceRequest r, int threat, SafeBrowsingResponse answer) {
            if (gone) return;
            fail("danger", threat, r.isForMainFrame() || address.isEmpty() ? r.getUrl().toString() : address);
            // WebView goes to the page before by itself. The reason stays on the screen until the user has done something.
            refused = true;
            answer.backToSafety(false);
        }

        @Override public void onReceivedHttpAuthRequest(WebView v, HttpAuthHandler h, String host, String realm) {
            String to = coming == null ? address : coming;
            // A picture from another site must not be able to put the question.
            if (gone || !Names.host(to).equals(Names.host("https://" + host))) h.cancel();
            else m.pages.ask.signIn(Web.this, to, h);
        }

        /** Without true here the whole app ends with the page. */
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            m.pages.gone(Web.this);
            return true;
        }
    }

    static WebResourceResponse nothing() {
        return new WebResourceResponse("text/plain", "utf-8", 200, "OK", Map.of("Access-Control-Allow-Origin", "*"), new ByteArrayInputStream(new byte[0]));
    }

    private final class Renderer extends WebViewRenderProcessClient {
        private long since;

        /** Comes every five seconds as long as the process does not answer. */
        @Override public void onRenderProcessUnresponsive(WebView v, WebViewRenderProcess process) {
            long now = SystemClock.uptimeMillis();
            if (since == 0) since = now;
            deaf = true;
            if (!gone && now - since > 4000) m.pages.ask.hung(Web.this, true);
        }

        @Override public void onRenderProcessResponsive(WebView v, WebViewRenderProcess process) {
            since = 0;
            deaf = false;
            m.pages.heard(Web.this);
        }
    }

    // --------------------------------------------------------------- The page as a window

    private final class Chrome extends WebChromeClient {
        @Override public void onProgressChanged(WebView v, int percent) {
            if (gone) return;
            if (front()) m.root.progress(percent);
            if (busy == percent < 100) return;
            busy = percent < 100;
            if (busy) {
                tell("!loading", 1);
            } else if (begun) {
                still();
            } else {
                // Nothing has come yet, and a tab without a page is taken away. If it was a file, WebView tells in a moment.
                clock.postDelayed(() -> looked(Web.this::still), 500);
            }
        }

        @Override public void onReceivedTitle(WebView v, String text) {
            if (gone) return;
            title = Names.cut(text == null ? "" : text, 300);
            soon();
        }

        @Override public void onReceivedIcon(WebView v, Bitmap icon) {
            // Some pages move their icon all the time.
            if (!gone && !secret && icon != null && ++icons <= 4) m.pages.faces.keep(Names.host(address), icon);
        }

        @Override public boolean onCreateWindow(WebView v, boolean dialog, boolean byHand, Message msg) {
            // One at a time. A page that asks for a thousand gets the first.
            if (gone || giving || waiting != null && !byHand) {
                // Each one costs a whole page to say no to. The engine can do it sooner, but it tells nobody.
                if (++refusals == 5) getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
                return false;
            }
            forget();
            waiting = msg;
            clock.postDelayed(late, 15_000);
            // The core makes the tab for it before this returns, or waits for the user, or says nothing.
            tell("!window", byHand ? 1 : 0);
            return true;
        }

        @Override public void onCloseWindow(WebView v) {
            if (window && !gone) clock.post(() -> tell("close"));
        }

        @Override public boolean onJsAlert(WebView v, String url, String text, JsResult r) {
            return m.pages.ask.says(Web.this, url, text, null, false, r);
        }

        @Override public boolean onJsConfirm(WebView v, String url, String text, JsResult r) {
            return m.pages.ask.says(Web.this, url, text, null, true, r);
        }

        @Override public boolean onJsPrompt(WebView v, String url, String text, String start, JsPromptResult r) {
            return m.pages.ask.says(Web.this, url, text, start == null ? "" : start, true, r);
        }

        @Override public boolean onJsBeforeUnload(WebView v, String url, String text, JsResult r) {
            return m.pages.ask.leave(Web.this, url, r);
        }

        @Override public void onPermissionRequest(PermissionRequest r) {
            m.pages.ask.wants(Web.this, r);
        }

        @Override public void onPermissionRequestCanceled(PermissionRequest r) {
            m.pages.ask.cancel(r);
        }

        @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback answer) {
            m.pages.ask.where(Web.this, origin, answer);
        }

        @Override public void onGeolocationPermissionsHidePrompt() {
            m.pages.ask.cancel(Web.this);
        }

        @Override public boolean onShowFileChooser(WebView v, ValueCallback<android.net.Uri[]> answer, FileChooserParams what) {
            m.pages.choose.files(Web.this, answer, what);
            return true;
        }

        @Override public void onShowCustomView(View view, CustomViewCallback end) {
            m.pages.full(Web.this, view, end);
        }

        @Override public void onHideCustomView() {
            m.pages.full(Web.this, null, null);
        }

        /** Android's grey picture in place of a film that has not begun looks like an error. */
        @Override public Bitmap getDefaultVideoPoster() {
            return Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888);
        }

        /** What a page writes for its own developers may say where the user is, and Android's log can be read by others. */
        @Override public boolean onConsoleMessage(android.webkit.ConsoleMessage text) {
            return true;
        }
    }

    // --------------------------------------------------------------- For the other classes of this part

    void called() {
        call = true;
        tell("!call", 1);
    }

    void fetching(int count) {
        tell("!downloads", count);
    }

    /** The answer to a form cannot be asked for again. */
    boolean wasPosted(String url) {
        return posted.equals(url);
    }

    /** It was opened for something that turned out not to be a page. */
    boolean empty() {
        return !begun;
    }

    /** How far down the page goes. */
    int most() {
        return computeVerticalScrollRange() - computeVerticalScrollExtent();
    }

    @Override protected int computeVerticalScrollRange() {
        return super.computeVerticalScrollRange();
    }
}
