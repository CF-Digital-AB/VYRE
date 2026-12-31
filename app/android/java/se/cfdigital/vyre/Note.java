package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.view.Gravity;
import android.view.accessibility.AccessibilityManager;
import android.widget.LinearLayout;
import android.widget.TextView;

/** One message above the toolbar, with at most one button. */
@SuppressLint("ViewConstructor")
final class Note extends LinearLayout {
    private final Main m;
    private final Runnable hide = () -> setVisibility(GONE);

    Note(Main m) {
        super(m);
        this.m = m;
        setVisibility(GONE);
        setGravity(Gravity.CENTER_VERTICAL);
        setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
    }

    void show(String text, String action, Runnable act) {
        removeCallbacks(hide);
        removeAllViews();
        setBackground(m.look.shape(m.look.note, 14));
        TextView t = m.look.label(Look.HOST, m.look.onNote, text);
        t.setPadding(m.look.dp(16), m.look.dp(14), m.look.dp(8), m.look.dp(14));
        addView(t, new LayoutParams(0, -2, 1));
        if (action != null) {
            TextView b = m.look.label(Look.BUTTON, m.look.noteAct, action);
            b.setGravity(Gravity.CENTER);
            b.setMinHeight(m.look.dp(48));
            b.setPadding(m.look.dp(12), 0, m.look.dp(16), 0);
            b.setOnClickListener(v -> {
                hide.run();
                act.run();
            });
            addView(b);
        }
        setVisibility(VISIBLE);
        AccessibilityManager a = m.getSystemService(AccessibilityManager.class);
        postDelayed(hide, a.getRecommendedTimeoutMillis(action == null ? 4000 : 5000,
                AccessibilityManager.FLAG_CONTENT_TEXT | (action == null ? 0 : AccessibilityManager.FLAG_CONTENT_CONTROLS)));
    }
}
