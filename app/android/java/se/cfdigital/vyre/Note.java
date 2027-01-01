package se.cfdigital.vyre;

import android.annotation.SuppressLint;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.view.accessibility.AccessibilityManager;
import android.widget.LinearLayout;
import android.widget.TextView;

/** One message above the toolbar, with at most one button. It lies over the page and moves nothing. */
@SuppressLint("ViewConstructor")
final class Note extends LinearLayout {
    private final Main m;
    private final Runnable hide = this::hide;
    private String undo = "";
    private long left;
    private float fromX, fromY;
    private boolean sliding;

    Note(Main m) {
        super(m);
        this.m = m;
        setVisibility(GONE);
        setGravity(Gravity.CENTER_VERTICAL);
        setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
    }

    /** With two lines in `text`, the first is never more than one and loses its beginning. */
    void show(String text, String action, Runnable act) {
        boolean again = getVisibility() == VISIBLE && getAlpha() > .5f;
        // One closed tab after another makes one thing to undo, and that deserves longer.
        boolean many = action != null && action.equals(m.core.say("Ångra")) && (again && action.equals(undo) || text.matches(".*\\d.*"));
        undo = action == null ? "" : action;
        removeAllViews();
        setBackground(m.look.shape(m.look.note, 14));
        setMinimumHeight(m.look.dp(52));
        LinearLayout words = new LinearLayout(m);
        words.setOrientation(VERTICAL);
        words.setPadding(m.look.dp(16), m.look.dp(12), m.look.dp(action == null ? 16 : 8), m.look.dp(12));
        int end = text.indexOf('\n');
        if (end >= 0) {
            TextView name = m.look.label(Look.HOST, m.look.onNote, text.substring(0, end));
            // The end of a name says whose it is, and a long one must not push away what follows.
            name.setSingleLine();
            name.setEllipsize(TextUtils.TruncateAt.START);
            words.addView(name);
        }
        words.addView(m.look.label(Look.HOST, m.look.onNote, text.substring(end + 1)));
        addView(words, new LayoutParams(0, -2, 1));
        if (action != null) {
            TextView b = m.look.label(Look.BUTTON, m.look.noteAct, action);
            b.setGravity(Gravity.CENTER);
            b.setMinHeight(m.look.dp(52));
            b.setMinWidth(m.look.dp(48));
            b.setPadding(m.look.dp(12), 0, m.look.dp(16), 0);
            Spoken.as(b, "android.widget.Button");
            b.setOnClickListener(v -> {
                hide();
                act.run();
            });
            addView(b);
        }
        animate().cancel();
        setTranslationX(0);
        setVisibility(VISIBLE);
        if (again || m.look.still()) setAlpha(1);
        else {
            setAlpha(0);
            animate().alpha(1).setDuration(160).setInterpolator(Look.EASE);
        }
        int time = action == null ? 4000 : many ? 10_000 : 5000;
        left = m.getSystemService(AccessibilityManager.class).getRecommendedTimeoutMillis(time,
                AccessibilityManager.FLAG_CONTENT_TEXT | (action == null ? 0 : AccessibilityManager.FLAG_CONTENT_CONTROLS));
        stay();
    }

    private void stay() {
        removeCallbacks(hide);
        postDelayed(hide, left);
    }

    void hide() {
        removeCallbacks(hide);
        if (getVisibility() == GONE) return;
        if (m.look.still()) setVisibility(GONE);
        else animate().alpha(0).setDuration(120).setInterpolator(Look.EASE).withEndAction(() -> setVisibility(GONE));
    }

    /** It stays as long as a finger is on it, and goes with a finger that slides it away. */
    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        // A film or a game gets every touch.
        if (m.root.at.alone && undo.isEmpty()) return false;
        int what = e.getActionMasked();
        if (what == MotionEvent.ACTION_DOWN) removeCallbacks(hide);
        boolean mine = super.dispatchTouchEvent(e);
        if ((what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL) && getVisibility() == VISIBLE && getAlpha() == 1) stay();
        return mine;
    }

    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        return slides(e);
    }

    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        slides(e);
        // Where the finger leaves counts, also when no move has told of it.
        if (e.getActionMasked() == MotionEvent.ACTION_UP && sliding) setTranslationX(e.getRawX() - fromX);
        if (e.getActionMasked() == MotionEvent.ACTION_MOVE && sliding) {
            setTranslationX(e.getRawX() - fromX);
            setAlpha(Math.max(.2f, 1 - Math.abs(getTranslationX()) / Math.max(1, getWidth())));
        } else if (e.getActionMasked() == MotionEvent.ACTION_UP && sliding && Math.abs(getTranslationX()) > getWidth() * .25f) {
            hide();
        } else if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) {
            if (sliding) animate().translationX(0).alpha(1).setDuration(m.look.still() ? 0 : 160).setInterpolator(Look.EASE).withEndAction(this::stay);
        }
        return true;
    }

    private boolean slides(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
            fromX = e.getRawX();
            fromY = e.getRawY();
            sliding = false;
        } else if (e.getActionMasked() == MotionEvent.ACTION_MOVE && !sliding) {
            float dx = Math.abs(e.getRawX() - fromX);
            sliding = dx > ViewConfiguration.get(m).getScaledTouchSlop() && dx > 1.2f * Math.abs(e.getRawY() - fromY);
        }
        return sliding;
    }
}
