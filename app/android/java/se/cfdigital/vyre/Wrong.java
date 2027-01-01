package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Canvas;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.List;

/** Stands in the place of a page that did not open and says why. From view `wrong`. */
@SuppressLint("ViewConstructor")
final class Wrong extends ViewGroup {
    private static final String ENGINE = "com.google.android.webview";
    private final Main m;
    private final Lake lake;
    private final ScrollView box;
    private final LinearLayout text, buttons;
    private final Shore at = new Shore();

    Wrong(Main m) {
        super(m);
        this.m = m;
        setClipChildren(false);
        lake = new Lake(m, false);
        text = new LinearLayout(m);
        text.setOrientation(LinearLayout.VERTICAL);
        text.setGravity(Gravity.CENTER_HORIZONTAL);
        box = new ScrollView(m);
        box.addView(text);
        box.setVerticalScrollBarEnabled(false);
        buttons = new LinearLayout(m);
        buttons.setOrientation(LinearLayout.VERTICAL);
        addView(lake);
        addView(box);
        addView(buttons);
    }

    /** The whole window when Android has no WebView that VYRE can use. Only look and core exist then. */
    static View noEngine(Main m) {
        Look k = m.look;
        LinearLayout all = new LinearLayout(m);
        all.setOrientation(LinearLayout.VERTICAL);
        all.setGravity(Gravity.CENTER_HORIZONTAL);
        all.setBackgroundColor(k.page);
        all.setFitsSystemWindows(true);
        ScrollView box = new ScrollView(m);
        box.setFillViewport(true);
        LinearLayout text = new LinearLayout(m);
        text.setOrientation(LinearLayout.VERTICAL);
        text.setGravity(Gravity.CENTER);
        words(m, text, R.drawable.i_warn, m.core.say("Android System WebView saknas eller är för gammal"), m.core.say("VYRE behöver den för att visa webbsidor. Uppdatera den i Google Play."), "");
        box.addView(text);
        all.addView(box, new LinearLayout.LayoutParams(-1, 0, 1));
        TextView go = k.button(m.core.say("Öppna Google Play"), k.accent, k.onAccent);
        go.setOnClickListener(v -> {
            for (String page : new String[] {"market://details?id=", "https://play.google.com/store/apps/details?id="}) try {
                m.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(page + ENGINE)));
                return;
            } catch (ActivityNotFoundException e) {
                // A phone without Google Play, and then there may be another browser.
            }
        });
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.setMargins(k.dp(20), k.dp(8), k.dp(20), k.dp(16));
        all.addView(go, p);
        return all;
    }

    private static void words(Main m, LinearLayout into, int icon, String title, String text, String code) {
        Look k = m.look;
        into.setPadding(k.dp(20), k.dp(16), k.dp(20), k.dp(16));
        View sign = new View(m) {
            @Override protected void onDraw(Canvas c) {
                k.icon(c, icon, 0, 0, getWidth(), k.muted);
            }
        };
        into.addView(sign, new LinearLayout.LayoutParams(k.dp(48), k.dp(48)));
        TextView head = k.label(Look.SHEET, k.text, title);
        head.setAccessibilityHeading(true);
        String[] lines = {null, text, code};
        for (int i = 0; i < 3; i++) {
            if (i > 0 && lines[i].isEmpty()) continue;
            TextView v = i == 0 ? head : k.label(i == 1 ? Look.ROW : Look.SMALL, k.muted, lines[i]);
            v.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-2, -2);
            p.topMargin = k.dp(i == 0 ? 16 : 8);
            into.addView(v, p);
        }
    }

    void draw() {
        Look k = m.look;
        setBackgroundColor(k.page);
        text.removeAllViews();
        buttons.removeAllViews();
        List<String[]> rows = m.core.rows("wrong", m.tab.get("id"));
        String icon = "warn", title = m.core.say("Sidan kunde inte öppnas"), more = "", code = "";
        for (String[] p : rows) {
            if (p.length < 2) continue;
            switch (p[0]) {
                case "icon": icon = p[1]; break;
                case "title": title = p[1]; break;
                case "text": more = p[1]; break;
                case "code": code = p[1]; break;
                case "button": {
                    boolean main = p.length > 2 && p[2].equals("1");
                    String command = Core.rest(p, 3);
                    TextView v = k.button(p[1], main ? k.accent : k.field, main ? k.onAccent : k.text);
                    v.setOnClickListener(w -> m.core.turn(command));
                    LinearLayout.LayoutParams q = new LinearLayout.LayoutParams(-1, -2);
                    q.topMargin = k.dp(8);
                    buttons.addView(v, q);
                    break;
                }
                default: break;
            }
        }
        words(m, text, icon.equals("offline") ? R.drawable.i_offline : icon.equals("search") ? R.drawable.i_search : R.drawable.i_warn, title, more, code);
        box.scrollTo(0, 0);
        requestLayout();
    }

    @Override protected void onMeasure(int ws, int hs) {
        int w = MeasureSpec.getSize(ws), h = MeasureSpec.getSize(hs), wide = MeasureSpec.makeMeasureSpec(Math.min(w, m.look.dp(480)), MeasureSpec.EXACTLY);
        setMeasuredDimension(w, h);
        int inside = MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(wide) - m.look.dp(40), MeasureSpec.EXACTLY);
        buttons.measure(inside, MeasureSpec.UNSPECIFIED);
        int room = Math.max(0, h - m.root.at.top - buttons.getMeasuredHeight() - m.look.dp(24));
        box.measure(wide, MeasureSpec.makeMeasureSpec(room, MeasureSpec.AT_MOST));
        int left = room - box.getMeasuredHeight();
        // The landscape never stands behind the words, and not at all where there is too little left of it.
        lake.setVisibility(left >= m.look.dp(180) ? VISIBLE : INVISIBLE);
        int whole = w + m.root.at.left + m.root.at.right;
        at.w = whole;
        at.h = h;
        at.high = Math.min(left * .55f, m.look.dp(260));
        at.shore = h - buttons.getMeasuredHeight() - m.look.dp(24) - at.high * .36f;
        at.base = at.shore + at.high * .32f;
        at.wide = Math.max(whole, at.high * 3);
        at.aside = at.wide > whole ? Math.max(whole - at.wide, Math.min(0, -(at.wide * .77f - whole * .66f))) : 0;
        lake.measure(MeasureSpec.makeMeasureSpec(whole, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
        lake.set(at);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int w = r - l, h = b - t, foot = h - m.look.dp(16);
        lake.layout(-m.root.at.left, 0, lake.getMeasuredWidth() - m.root.at.left, h);
        int x = (w - buttons.getMeasuredWidth()) / 2, top = foot - buttons.getMeasuredHeight();
        buttons.layout(x, top, x + buttons.getMeasuredWidth(), foot);
        x = (w - box.getMeasuredWidth()) / 2;
        // With the landscape under it, or a little above the middle without.
        int above = m.root.at.top, room = top - m.look.dp(8) - above, free = room - box.getMeasuredHeight();
        int y = above + Math.round(free * (lake.getVisibility() == VISIBLE ? .22f : .45f));
        box.layout(x, y, x + box.getMeasuredWidth(), y + box.getMeasuredHeight());
    }
}
