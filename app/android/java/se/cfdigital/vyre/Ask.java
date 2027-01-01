package se.cfdigital.vyre;

import android.Manifest;
import android.annotation.SuppressLint;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.Message;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.InputType;
import android.util.Log;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.webkit.GeolocationPermissions;
import android.webkit.HttpAuthHandler;
import android.webkit.JsPromptResult;
import android.webkit.JsResult;
import android.webkit.PermissionRequest;
import android.widget.EditText;
import android.widget.ScrollView;
import android.widget.TextView;
import java.net.URISyntaxException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;
import java.util.function.Supplier;

/**
 * Questions from a page: its own dialogs, sign-in, permissions and links to other apps. One at a
 * time, only from the page that is seen, and each names the site that asks. Whatever is not
 * answered by a person is answered with no.
 */
final class Ask {
    /** More than this may not wait. */
    private static final int MOST = 3;
    private static final int ANDROID = 1;
    /** Addresses that no page may send anywhere. */
    private static final Set<String> OURS = Set.of("file", "content", "javascript", "vyre", "chrome", "view-source", "filesystem", "about", "data", "blob", "android.resource", "");

    private final Main m;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private final ArrayDeque<One> waiting = new ArrayDeque<>();
    private One now;
    private long ended;

    private static final class One {
        final Web web;
        final Object key;
        final Runnable no;
        final Supplier<Sheet> sheet;
        Sheet shown;

        One(Web web, Object key, Runnable no, Supplier<Sheet> sheet) {
            this.web = web;
            this.key = key;
            this.no = no;
            this.sheet = sheet;
        }
    }

    Ask(Main m) {
        this.m = m;
    }

    // --------------------------------------------------------------- One at a time

    /** `no` runs when the question is never shown. After that it is the sheet's own answer that counts. `w` is null when the page that it came from is not needed for the answer. */
    void put(Web w, Object key, Runnable no, Supplier<Sheet> sheet) {
        if (!seen(w) || waiting.size() >= MOST) {
            no.run();
            return;
        }
        waiting.add(new One(w, key, no, sheet));
        next();
    }

    private boolean seen(Web w) {
        return w == null ? m.pages.open() : m.pages.seen(w);
    }

    private void next() {
        clock.removeCallbacksAndMessages(null);
        if (now != null || waiting.isEmpty()) return;
        // The user has something open. The page waits until it is closed.
        if (m.root.sheet() != null) {
            clock.postDelayed(this::next, 200);
            return;
        }
        One o = waiting.poll();
        if (!seen(o.web)) {
            o.no.run();
            next();
            return;
        }
        now = o;
        o.shown = o.sheet.get().closed(() -> {
            if (o.web != null) o.web.answered();
            if (now == o) now = null;
            ended = SystemClock.uptimeMillis();
            clock.post(this::next);
        });
        o.shown.show();
    }

    /** The page is gone, or another one is shown in its place. */
    void left(Web w) {
        drop(o -> o.web == w);
    }

    /** The page has changed its mind about this one. */
    void cancel(Object key) {
        drop(o -> o.key == key);
    }

    private void drop(java.util.function.Predicate<One> which) {
        List<One> out = new ArrayList<>();
        for (One o : waiting) if (which.test(o)) out.add(o);
        waiting.removeAll(out);
        for (One o : out) o.no.run();
        if (now != null && which.test(now)) now.shown.take();
    }

    /** Whether a question has been up after `time`. A page that waits for an answer holds up all the others. */
    boolean since(long time) {
        return now != null || ended > time;
    }

    /** From the second question in a row the user can put an end to them. */
    void tired(Web w, String site, Sheet s) {
        if (w.again() > 1) s.toggle(0, m.core.say("Hindra sidan från att fråga"), null, false, on -> w.silence(site, on));
    }

    /** The name of the one that asks. What has no site of its own, and could call itself anything, goes by that of the page it is on. */
    private static String site(Web w, String url) {
        String s = Names.server(url);
        if (s.isEmpty()) s = Names.server(w.address());
        return s.isEmpty() ? "about:blank" : s;
    }

    // --------------------------------------------------------------- The page's own dialogs

    /** alert, confirm and prompt. `start` is what stands in the field from the beginning, or null for no field. */
    boolean says(Web w, String url, String text, String start, boolean choice, JsResult r) {
        String site = site(w, url);
        if (w.silent(site)) {
            r.cancel();
            return true;
        }
        put(w, r, r::cancel, () -> {
            String title = m.core.say("%1 säger", site);
            EditText field = start == null ? null : m.look.field("", Names.text(start, 2000));
            Sheet s = new Sheet(m, title).title(title);
            String said = Names.text(text, 4000).trim();
            if (!said.isEmpty()) s.add(new Much(said));
            if (field != null) s.add(field);
            tired(w, site, s);
            s.ask(choice ? m.core.say("Avbryt") : null, m.core.say("OK"), false, yes -> {
                if (field != null) m.root.keyboard(field, false);
                if (!yes) r.cancel();
                else if (field != null) ((JsPromptResult) r).confirm(field.getText().toString());
                else r.confirm();
            });
            if (field != null) {
                field.setSelectAllOnFocus(true);
                field.post(() -> m.root.keyboard(field, true));
            }
            return s;
        });
        return true;
    }

    /** The page says that something written on it may be lost. */
    boolean leave(Web w, String url, JsResult r) {
        if (!m.pages.seen(w)) {
            r.confirm();
            return true;
        }
        put(w, r, r::confirm, () -> new Sheet(m, m.core.say("Vill du lämna sidan?")).title(m.core.say("Vill du lämna sidan?")).text(m.core.say("Det du har skrivit sparas kanske inte."))
                .ask(m.core.say("Stanna kvar"), m.core.say("Lämna"), false, yes -> {
                    if (yes) {
                        r.confirm();
                    } else {
                        r.cancel();
                        w.stays();
                    }
                }));
        return true;
    }

    /** To load the answer to a form again is to send the form again. WebView waits for one of the two, also when nobody can be asked. */
    void resend(Web w, Message no, Message yes) {
        Runnable not = () -> {
            no.sendToTarget();
            w.stays();
        };
        put(w, no, not, () -> new Sheet(m, m.core.say("Skicka formuläret igen?")).title(m.core.say("Skicka formuläret igen?")).text(m.core.say("Sidan är svaret på ett formulär. Det du skrev skickas en gång till."))
                .ask(m.core.say("Avbryt"), m.core.say("Skicka igen"), false, ok -> {
                    if (ok) yes.sendToTarget();
                    else not.run();
                }));
    }

    void signIn(Web w, String url, HttpAuthHandler h) {
        String site = site(w, url);
        if (w.silent(site)) {
            h.cancel();
            return;
        }
        put(w, h, h::cancel, () -> {
            String title = m.core.say("Logga in på %1", site);
            EditText name = m.look.field(m.core.say("Namn"), ""), word = m.look.field(m.core.say("Lösenord"), "");
            name.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            name.setImeOptions(name.getImeOptions() | EditorInfo.IME_ACTION_NEXT);
            word.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            // Android gives a password another typeface, and its hint too.
            word.setTypeface(name.getTypeface());
            word.setImeOptions(word.getImeOptions() | EditorInfo.IME_ACTION_DONE);
            Sheet s = new Sheet(m, title).title(title);
            if (!url.startsWith("https:")) s.text(m.core.say("Andra på nätverket kan läsa det du skickar. Skriv inga lösenord här."));
            s.add(name).add(word);
            tired(w, site, s);
            s.ask(m.core.say("Avbryt"), m.core.say("Logga in"), false, yes -> {
                m.root.keyboard(name, false);
                if (yes) h.proceed(name.getText().toString(), word.getText().toString());
                else h.cancel();
            });
            name.post(() -> m.root.keyboard(name, true));
            return s;
        });
    }

    /** The page's process does not answer. Others share it, and they do not answer either. `self` when this page may be to blame, and then it is not opened again by itself. */
    void hung(Web w, boolean self) {
        if (now != null && now.key == this) return;
        // Whatever else the page has asked can wait for ever.
        left(w);
        put(w, this, () -> {}, () -> new Sheet(m, m.core.say("Sidan svarar inte")).title(m.core.say("Sidan svarar inte"))
                .ask(m.core.say("Vänta"), m.core.say("Stoppa"), false, yes -> {
                    if (yes) {
                        w.hung = self;
                        w.stop();
                    } else if (!self) {
                        m.pages.alive(null);
                    }
                }));
    }

    void awake(Web w) {
        drop(o -> o.key == this && o.web.with(w));
    }

    // --------------------------------------------------------------- Permissions

    void wants(Web w, PermissionRequest r) {
        List<String> kinds = new ArrayList<>();
        for (String what : r.getResources()) {
            switch (what) {
                case PermissionRequest.RESOURCE_VIDEO_CAPTURE: kinds.add("camera"); break;
                case PermissionRequest.RESOURCE_AUDIO_CAPTURE: kinds.add("mic"); break;
                case PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID: kinds.add("film"); break;
                // Instruments can be given new programs by it. Nobody needs that here.
                default:
                    r.deny();
                    return;
            }
        }
        permit(w, r, r.getOrigin().toString(), kinds, yes -> {
            if (!yes) {
                r.deny();
                return;
            }
            r.grant(r.getResources());
            if (!kinds.contains("film")) w.called();
        });
    }

    void where(Web w, String origin, GeolocationPermissions.Callback answer) {
        // The engine keeps nothing. What is remembered is in the core, where the user can see it.
        permit(w, w, origin, List.of("place"), yes -> answer.invoke(origin, yes, false));
    }

    private void permit(Web w, Object key, String origin, List<String> kinds, Consumer<Boolean> done) {
        String site = Names.server(origin);
        boolean known = true, no = kinds.isEmpty() || site.isEmpty() || !origin.startsWith("https:") && !Names.here(Names.host(origin)) || w.silent(site);
        for (String k : kinds) {
            String is = m.core.text("allowed", w.id, site, k).trim();
            no |= is.equals("no");
            known &= is.equals("yes");
        }
        if (no || !m.pages.seen(w)) {
            done.accept(false);
            return;
        }
        if (known) {
            android(kinds, done);
            return;
        }
        put(w, key, () -> done.accept(false), () -> {
            boolean[] keep = {false};
            String title = wish(kinds, site);
            Sheet s = new Sheet(m, title).add(new Sign(icon(kinds.get(0)))).title(title);
            // Whoever only sees the page around it would think that it was that one that asked.
            String round = Names.server(w.address());
            if (!round.equals(site)) s.text(m.core.say("Innehållet är inbäddat på %1.", round));
            if (kinds.contains("film")) s.text(m.core.say("Webbplatsen får då ett id för den här enheten."));
            if (!lacks(kinds).isEmpty()) s.text(m.core.say("Android frågar också, första gången."));
            // Whoever says yes to a part of this page has not said yes to it in every other.
            if (!w.secret && Names.host(origin).equals(Names.host(w.address()))) s.toggle(0, m.core.say("Kom ihåg för %1", site), null, false, on -> keep[0] = on);
            return s.ask(m.core.say("Tillåt inte"), m.core.say("Tillåt"), false, yes -> {
                // The page has gone on, or something else came. That is nobody's no.
                if (!s.taken) m.core.turn(Core.line("allow", w.id, site, String.join(" ", kinds), yes ? 1 : 0, keep[0] ? 1 : 0));
                if (yes) android(kinds, done);
                else done.accept(false);
            }).even();
        });
    }

    private String wish(List<String> kinds, String site) {
        if (kinds.size() > 1) return m.core.say("%1 vill använda kameran och mikrofonen", site);
        switch (kinds.get(0)) {
            case "camera": return m.core.say("%1 vill använda kameran", site);
            case "mic": return m.core.say("%1 vill använda mikrofonen", site);
            case "place": return m.core.say("%1 vill veta var du är", site);
            default: return m.core.say("%1 vill spela skyddad film", site);
        }
    }

    static int icon(String kind) {
        switch (kind) {
            case "camera": return R.drawable.i_camera;
            case "mic": return R.drawable.i_mic;
            case "place": return R.drawable.i_place;
            default: return R.drawable.i_film;
        }
    }

    // What Android has been asked for, and since when.
    private Consumer<Boolean> asked;
    private List<String> askedFor = List.of();
    private long since;

    private List<String> lacks(List<String> kinds) {
        List<String> out = new ArrayList<>();
        for (String k : kinds) {
            if (k.equals("camera")) out.add(Manifest.permission.CAMERA);
            if (k.equals("mic")) out.add(Manifest.permission.RECORD_AUDIO);
            if (k.equals("place") && m.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
                out.add(Manifest.permission.ACCESS_FINE_LOCATION);
                out.add(Manifest.permission.ACCESS_COARSE_LOCATION);
            }
        }
        out.removeIf(p -> m.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED);
        return out;
    }

    /** VYRE cannot give away what it does not have itself. */
    private void android(List<String> kinds, Consumer<Boolean> done) {
        List<String> names = lacks(kinds);
        if (names.isEmpty() || asked != null) {
            done.accept(names.isEmpty());
            return;
        }
        asked = done;
        askedFor = kinds;
        since = SystemClock.uptimeMillis();
        m.requestPermissions(names.toArray(new String[0]), ANDROID);
    }

    void allowed(int request, String[] names, int[] results) {
        if (request != ANDROID || asked == null) return;
        Consumer<Boolean> done = asked;
        asked = null;
        boolean yes = lacks(askedFor).isEmpty();
        done.accept(yes);
        // An answer that comes sooner than anybody can give it means that Android no longer asks.
        if (!yes && SystemClock.uptimeMillis() - since < 700) off(askedFor.get(0));
    }

    /** Android has been told never to ask again. Only its own settings can change that. */
    void off(String kind) {
        String text = kind.equals("camera") ? m.core.say("Android har stängt av kameran för VYRE") : kind.equals("mic") ? m.core.say("Android har stängt av mikrofonen för VYRE") : m.core.say("Android har stängt av platsen för VYRE");
        m.root.note(text, m.core.say("Öppna Androids inställningar"), () -> start(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", m.getPackageName(), null))));
    }

    // --------------------------------------------------------------- Other apps

    /** A link that is not for the web. `hand` is false when nobody has touched the page just before. */
    void outside(Web w, String url, boolean hand) {
        boolean empty = w.empty();
        // A window that was only opened for the link has nothing to show.
        if (empty) m.core.turn(Core.line("unused", w.id));
        // Null at the start page.
        Web by = empty ? m.pages.front() : w;
        String site = by == null ? "" : site(by, by.address());
        if (!hand || url.length() > 20_000 || by != null && by.silent(site)) return;
        Intent i = intent(url);
        if (i == null) return;
        String back = i.getStringExtra("browser_fallback_url"), name = who(i);
        i.removeExtra("browser_fallback_url");
        if (name == null) {
            // What began in a private tab does not go on in an ordinary one.
            if (back != null && Names.web(back)) m.core.turn(by == null || by.secret != w.secret ? Core.line("open", back, w.secret ? "private" : "outside") : Core.line("go", by.id, back));
            else if (seen(by)) m.root.note(m.core.say("Ingen app kan öppna länken"), null, null);
            return;
        }
        put(by, url, () -> {}, () -> {
            String title = m.core.say("Öppna i %1?", name);
            Sheet s = new Sheet(m, title).title(title).text(m.core.say("Sidan vill öppna en annan app."));
            if (by != null) tired(by, site, s);
            return s.ask(m.core.say("Avbryt"), m.core.say("Öppna"), false, yes -> {
                if (yes && !start(i)) m.root.note(m.core.say("Ingen app kan öppna länken"), null, null);
            });
        });
    }

    /** What the page may say to another app: only what any link could, and never in VYRE's name. Null when it may not. */
    @SuppressLint("UnsafeImplicitIntentLaunch")
    private Intent intent(String url) {
        String scheme = Names.scheme(url);
        if (OURS.contains(scheme)) return null;
        Intent i;
        if (scheme.equals("intent") || scheme.equals("android-app")) {
            try {
                i = Intent.parseUri(url, scheme.equals("intent") ? Intent.URI_INTENT_SCHEME : Intent.URI_ANDROID_APP_SCHEME);
            } catch (URISyntaxException | RuntimeException e) {
                return null;
            }
            if (i.getData() != null && OURS.contains(Names.scheme(i.getData().toString()))) return null;
            // "Show" and nothing more: any app will do, and none has anything to show.
            if (i.getData() == null && i.getPackage() == null && (i.getAction() == null || i.getAction().equals(Intent.ACTION_VIEW))) return null;
            if (i.getAction() == null) i.setAction(Intent.ACTION_VIEW);
        } else {
            i = new Intent(scheme.equals("tel") ? Intent.ACTION_DIAL : scheme.equals("mailto") || scheme.equals("sms") ? Intent.ACTION_SENDTO : Intent.ACTION_VIEW, Uri.parse(url));
        }
        // A named part of an app could be one that is not meant for links, and a flag could lend it VYRE's own rights.
        i.setComponent(null);
        i.setSelector(null);
        i.setClipData(null);
        i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (!i.getAction().equals(Intent.ACTION_DIAL) && !i.getAction().equals(Intent.ACTION_SENDTO)) i.addCategory(Intent.CATEGORY_BROWSABLE);
        return m.getPackageName().equals(i.getPackage()) ? null : i;
    }

    /** The name of the app that would open it. Null when there is none. */
    private String who(Intent i) {
        PackageManager all = m.getPackageManager();
        ResolveInfo r = all.resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY);
        if (r == null || r.activityInfo == null || r.activityInfo.packageName.equals(m.getPackageName())) return null;
        // Android's own list of several apps.
        if (r.activityInfo.packageName.equals("android") || r.activityInfo.packageName.equals("com.android.intentresolver")) return m.core.say("En annan app");
        String name = Names.text(r.activityInfo.applicationInfo.loadLabel(all).toString(), 60).trim();
        return name.isEmpty() ? m.core.say("En annan app") : name;
    }

    /** False when nobody took it. */
    boolean start(Intent i) {
        try {
            m.startActivity(i);
            return true;
        } catch (RuntimeException e) {
            Log.w("VYRE", "No app opened it: " + e.getClass().getSimpleName());
            return false;
        }
    }

    // --------------------------------------------------------------- Views

    /** A text from a page. It may fill two fifths of the height and then it scrolls. */
    private final class Much extends ScrollView {
        Much(String s) {
            super(m);
            TextView v = m.look.label(Look.ROW, m.look.text, s);
            v.setTextIsSelectable(false);
            addView(v);
        }

        @Override protected void onMeasure(int w, int h) {
            super.onMeasure(w, MeasureSpec.makeMeasureSpec(m.root.getHeight() * 2 / 5, MeasureSpec.AT_MOST));
        }
    }

    /** A picture above the question. */
    private final class Sign extends View {
        private final int icon;

        Sign(int icon) {
            super(m);
            this.icon = icon;
            setMinimumHeight(m.look.dp(24));
        }

        @Override protected void onDraw(android.graphics.Canvas c) {
            m.look.icon(c, icon, 0, 0, m.look.dp(24), m.look.text);
        }
    }
}
