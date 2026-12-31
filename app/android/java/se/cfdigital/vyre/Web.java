package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.graphics.Bitmap;
import android.net.http.SslError;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.WebBackForwardList;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.ScriptHandler;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;
import java.io.ByteArrayInputStream;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

/** One page. It is made here and nowhere else, so every one has the same protection. */
@SuppressLint("ViewConstructor")
final class Web extends WebView {
    final long id;
    private final Main m;
    private ScriptHandler script;
    private boolean gone;
    /** The address of the document on show. Read by WebView's threads. */
    private volatile String address = "";
    private volatile boolean shielded = true;
    private final AtomicInteger stopped = new AtomicInteger();
    private int status;

    /** `profile` is the private session's, or null. */
    @SuppressLint({"SetJavaScriptEnabled", "RequiresFeature"})
    Web(Main m, long id, String profile, boolean desktop) {
        super(m);
        this.m = m;
        this.id = id;
        // Has to be the first thing that happens to a WebView.
        if (profile != null) WebViewCompat.setProfile(this, profile);
        WebSettings s = getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        look();
        scripts();
        // The page can send any words here, so only a few short ones from the page itself count.
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER))
            WebViewCompat.addWebMessageListener(this, "vyreDoor", Set.of("*"), (view, message, origin, main, reply) -> {
                String word = message.getData();
                if (main && word != null && word.length() <= 16) tell("!word", word);
            });
        setWebViewClient(new Client());
        setWebChromeClient(new Chrome());
    }

    /** Tells the core about this page, unless it has been put away. */
    private void tell(String event, Object... more) {
        if (gone) return;
        Object[] line = new Object[more.length + 2];
        line[0] = event;
        line[1] = id;
        System.arraycopy(more, 0, line, 2, more.length);
        m.core.turn(Core.line(line));
    }

    /** The page script runs before the page's own. Set again when Shield changes. */
    @SuppressLint("RequiresFeature")
    void scripts() {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) return;
        if (script != null) script.remove();
        script = WebViewCompat.addDocumentStartJavaScript(this, m.core.text("script"), Set.of("*"));
    }

    /** Whether Shield is on for the page. The core says so before the page is loaded. */
    void shield(boolean on) {
        shielded = on;
    }

    void look() {
        // What a page that says nothing about colours stands on, also in dark theme: its text is black.
        setBackgroundColor(android.graphics.Color.WHITE);
        // WebView does not follow Android's text size while it lives.
        getSettings().setTextZoom(Math.round(getResources().getConfiguration().fontScale * Math.max(50, Main.number(m.app.getOrDefault("size", "100")))));
    }

    void end() {
        gone = true;
        stopLoading();
        destroy();
    }

    private void trail() {
        WebBackForwardList list = copyBackForwardList();
        int n = list.getSize(), from = Math.max(0, list.getCurrentIndex() - 15), to = Math.min(n, from + 30);
        if (list.getCurrentIndex() < 0) return;
        Object[] line = new Object[to - from + 1];
        line[0] = list.getCurrentIndex() - from;
        for (int i = from; i < to; i++) line[i - from + 1] = list.getItemAtIndex(i).getUrl();
        tell("!trail", line);
    }

    private final class Client extends WebViewClient {
        @Override public void onPageStarted(WebView v, String url, Bitmap icon) {
            address = url;
            stopped.set(0);
            status = 200;
            tell("!started", url);
        }

        @Override public void doUpdateVisitedHistory(WebView v, String url, boolean again) {
            address = url;
            tell("!address", url);
            trail();
        }

        @Override public void onPageFinished(WebView v, String url) {
            trail();
            tell("!finished", status);
            if (stopped.get() > 0) tell("!stopped", stopped.get());
        }

        /** Not on the main thread. */
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            if (!shielded || r.isForMainFrame() || !m.core.blocks(r.getUrl().toString(), address)) return null;
            stopped.incrementAndGet();
            return new WebResourceResponse("text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
        }

        @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse answer) {
            if (r.isForMainFrame()) status = answer.getStatusCode();
        }

        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (!r.isForMainFrame() || e.getErrorCode() == -1 && "net::ERR_ABORTED".contentEquals(e.getDescription())) return;
            String kind = e.getErrorCode() == ERROR_HOST_LOOKUP ? "host" : e.getErrorCode() == ERROR_CONNECT || e.getErrorCode() == ERROR_TIMEOUT ? "silent" : "other";
            tell("!failed", kind, e.getDescription(), r.getUrl());
        }

        /** There is no way past a bad certificate. */
        @SuppressLint("WebViewClientOnReceivedSslError")
        @Override public void onReceivedSslError(WebView v, SslErrorHandler h, SslError e) {
            h.cancel();
            tell("!failed", "cert", e.getPrimaryError(), e.getUrl());
        }

        /** Without true here the whole app ends with the page. */
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            tell("!gone");
            return true;
        }
    }

    private final class Chrome extends WebChromeClient {
        @Override public void onProgressChanged(WebView v, int percent) {
            if (m.pages.front() == v) m.root.progress(percent);
        }

        @Override public void onReceivedTitle(WebView v, String title) {
            tell("!title", title);
        }
    }
}
