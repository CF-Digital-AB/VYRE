package se.cfdigital.vyre;

import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.animation.PathInterpolator;
import android.widget.TextView;
import java.util.HashMap;
import java.util.Map;

/** Colours, sizes, text styles and pictures. Read again when the theme, the text size or the thumb changes. */
final class Look {
    private static final int[] LIGHT = {0xf6f9f8, 0xffffff, 0xffffff, 0xeff4f2, 0xe3ebe8, 0xdcebe6, 0xdfe7e4, 0x758a84, 0x243b39, 0x566a66,
            0x167965, 0xffffff, 0xb23839, 0xffffff, 0x9a5413, 0xb0730f, 0x8f5a52, 0x243b39, 0xffffff, 0x8fd9c5};
    private static final int[] DARK = {0x191e1c, 0x232b29, 0x262f2c, 0x303a37, 0x37423f, 0x2b3f3a, 0x323c39, 0x7f928d, 0xe4ece9, 0xa3b4af,
            0x6fc7b0, 0x10201c, 0xf0918c, 0x2b0f0d, 0xe3a768, 0xe3b04b, 0xc79a92, 0xe4ece9, 0x243b39, 0x0f5f4f};
    private static final int[] SECRET = {0x1f1929, 0x2a2036, 0x2a2036, 0x3a2a4d, 0x47355e, 0x43325a, 0x43345a, 0x9486a8, 0xf0eaf7, 0xcdbfe0,
            0xc9a9f0, 0x1c1426, 0xf0918c, 0x2b0f0d, 0xe3a768, 0xe3b04b, 0xc79a92, 0xf0eaf7, 0x2a2036, 0x5b3f77};
    private static final int[] FOLDER = {0x2f6fb5, 0x167965, 0x4d7c2c, 0xa86d12, 0xb23839, 0xb34779, 0x7a52a5, 0x65706d};
    private static final int[] TILE = {0xb23839, 0x167965, 0x2f6690, 0x8a5a9e, 0xc0722b, 0x4d7c2c, 0xa3476b, 0x3a7d89};

    // The styles of text.
    static final int CLOCK = 0, TITLE = 1, SHEET = 2, ROW = 3, ROW_STRONG = 4, HOST = 5, BUTTON = 6, HEAD = 7, SMALL = 8, LABEL = 9, SLIM = 10;
    private static final float[] SIZE = {64, 32, 20, 16, 16, 15, 15, 14, 13, 12, 12};
    private static final String THIN = "sans-serif-light", PLAIN = "sans-serif", STRONG = "sans-serif-medium";
    private static final String[] FAMILY = {THIN, PLAIN, STRONG, PLAIN, STRONG, PLAIN, STRONG, STRONG, PLAIN, PLAIN, PLAIN};

    static final PathInterpolator EASE = new PathInterpolator(.2f, 0, 0, 1);

    int page, bar, panel, field, press, soft, line, outline, text, muted, accent, onAccent, danger, onDanger, warn, star, shieldOff, note, onNote, noteAct;
    boolean dark, secret;
    /** The thumb is the left one. */
    boolean left;
    /** 0 normal, 1 large, 2 largest. */
    int step;

    private final Main m;
    private final Map<Integer, Drawable> icons = new HashMap<>();
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

    Look(Main m) {
        this.m = m;
        read(false, false);
    }

    void read(boolean secret, boolean left) {
        this.secret = secret;
        this.left = left;
        dark = secret || (m.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        int[] c = secret ? SECRET : dark ? DARK : LIGHT;
        int i = 0;
        page = solid(c[i++]); bar = solid(c[i++]); panel = solid(c[i++]); field = solid(c[i++]); press = solid(c[i++]);
        soft = solid(c[i++]); line = solid(c[i++]); outline = solid(c[i++]); text = solid(c[i++]); muted = solid(c[i++]);
        accent = solid(c[i++]); onAccent = solid(c[i++]); danger = solid(c[i++]); onDanger = solid(c[i++]); warn = solid(c[i++]);
        star = solid(c[i++]); shieldOff = solid(c[i++]); note = solid(c[i++]); onNote = solid(c[i++]); noteAct = solid(c[i]);
        DisplayMetrics d = m.getResources().getDisplayMetrics();
        float s = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 16, d) / d.density;
        step = s < 20 ? 0 : s < 26 ? 1 : 2;
    }

    private static int solid(int rgb) {
        return 0xff000000 | rgb;
    }

    private static int mix(int a, int b, int part) {
        int out = 0xff;
        for (int s = 16; s >= 0; s -= 8) out = out << 8 | (((a >> s & 255) * part + (b >> s & 255) * (100 - part) + 50) / 100);
        return out;
    }

    /** The colour of a folder, or its tint behind text. */
    int folder(int n, boolean tint) {
        int c = FOLDER[n & 7];
        if (dark) c = mix(0xffffff, c, 30);
        return tint ? mix(c, page, dark ? 14 : 12) : solid(c);
    }

    int dp(float v) {
        return Math.round(v * m.getResources().getDisplayMetrics().density);
    }

    float sp(float v) {
        return TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, v, m.getResources().getDisplayMetrics());
    }

    String locale() {
        return Resources.getSystem().getConfiguration().getLocales().get(0).toLanguageTag();
    }

    /** Things that move by themselves are off when Android's animations are. */
    boolean still() {
        return !android.animation.ValueAnimator.areAnimatorsEnabled();
    }

    TextView label(int style, int color, String s) {
        TextView v = new TextView(m);
        v.setTextSize(TypedValue.COMPLEX_UNIT_SP, SIZE[style]);
        v.setTypeface(Typeface.create(FAMILY[style], Typeface.NORMAL));
        v.setTextColor(color);
        v.setFallbackLineSpacing(true);
        v.setText(s);
        return v;
    }

    /** For text that a view draws by itself. */
    Paint pen(int style, int color) {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setTextSize(sp(SIZE[style]));
        p.setTypeface(Typeface.create(FAMILY[style], Typeface.NORMAL));
        p.setColor(color);
        return p;
    }

    GradientDrawable shape(int color, float radius) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radius));
        return g;
    }

    /** Draws R.drawable.i_<name> from icons.txt. x, y and size are pixels. */
    void icon(Canvas c, int icon, float x, float y, float size, int color) {
        Drawable d = icons.computeIfAbsent(icon, i -> m.getDrawable(i).mutate());
        d.setTint(color);
        d.setBounds(Math.round(x), Math.round(y), Math.round(x + size), Math.round(y + size));
        d.draw(c);
    }

    /** The site's own picture, or a coloured tile with its first letter. */
    void tile(Canvas c, String host, float x, float y, float size) {
        android.graphics.Bitmap own = m.pages.face(host);
        if (own != null) {
            c.drawBitmap(own, null, new android.graphics.RectF(x, y, x + size, y + size), paint);
            return;
        }
        int n = 7;
        for (byte b : host.getBytes(java.nio.charset.StandardCharsets.UTF_8)) n = (n * 31 + (b & 255)) % 1000003;
        paint.setColor(solid(TILE[n % 8]));
        c.drawRoundRect(x, y, x + size, y + size, size / 4, size / 4, paint);
        if (host.isEmpty()) return;
        paint.setColor(0xffffffff);
        paint.setTextSize(size * .54f);
        paint.setTextAlign(Paint.Align.CENTER);
        String letter = host.substring(0, host.offsetByCodePoints(0, 1)).toUpperCase(java.util.Locale.ROOT);
        c.drawText(letter, x + size / 2, y + size / 2 - (paint.ascent() + paint.descent()) / 2, paint);
    }
}
