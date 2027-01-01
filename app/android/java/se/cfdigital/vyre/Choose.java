package se.cfdigital.vyre;

import android.Manifest;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.util.Log;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient.FileChooserParams;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Gives a page the files that the user chooses, or a picture taken now. The page is always answered, and once. */
final class Choose {
    static final int CAMERA = 2;
    private static final int FILES = 3, TAKEN = 4;

    private final Main m;
    private ValueCallback<Uri[]> answer;
    /** Where the camera puts what it takes. */
    private Uri place;
    private boolean film;
    private long since;

    Choose(Main m) {
        this.m = m;
    }

    void files(Web w, ValueCallback<Uri[]> to, FileChooserParams what) {
        give(null);
        if (!m.pages.seen(w) || what.getMode() == FileChooserParams.MODE_SAVE) {
            to.onReceiveValue(null);
            return;
        }
        answer = to;
        Set<String> types = types(what.getAcceptTypes());
        boolean many = what.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE, picture = takes(types, "image/"), movie = takes(types, "video/");
        // What the camera takes stays among the phone's pictures, and a private tab should leave nothing behind.
        if (w.secret || !picture && !movie || !m.getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)) {
            pick(types, many);
            return;
        }
        boolean[] chosen = {false};
        Sheet s = new Sheet(m, m.core.say("Välj filer"));
        if (movie) s.row(R.drawable.i_film, m.core.say("Spela in en film"), null, () -> camera(true));
        if (picture) s.row(R.drawable.i_camera, m.core.say("Ta en bild"), null, () -> camera(false));
        s.row(R.drawable.i_file, m.core.say("Välj filer"), null, () -> pick(types, many));
        // A row closes the sheet before it acts, so this waits until it has had its chance.
        s.closed(() -> m.root.post(() -> {
            if (answer == to && !busy) give(null);
        }));
        s.show();
    }

    /** Something of Android's is open and will answer. */
    private boolean busy;

    private void give(Uri[] files) {
        ValueCallback<Uri[]> to = answer;
        answer = null;
        busy = false;
        if (to != null) to.onReceiveValue(files);
    }

    private static boolean takes(Set<String> types, String kind) {
        for (String t : types) if (t.startsWith(kind)) return true;
        return false;
    }

    /** The page writes kinds of files or endings. Empty when it has said nothing that Android understands. */
    private static Set<String> types(String[] accept) {
        Set<String> out = new LinkedHashSet<>();
        for (String list : accept) for (String one : list.split(",")) {
            String s = one.trim().toLowerCase(Locale.ROOT);
            if (s.isEmpty()) continue;
            if (s.startsWith(".")) s = MimeTypeMap.getSingleton().getMimeTypeFromExtension(s.substring(1));
            // One that Android does not know would hide the very files that the page wants.
            if (s == null || !s.matches("[a-z0-9*.+-]+/[a-z0-9*.+-]+")) return Set.of();
            out.add(s);
        }
        return out;
    }

    private void pick(Set<String> types, boolean many) {
        Intent i = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(types.size() == 1 ? types.iterator().next() : "*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, many);
        if (types.size() > 1) i.putExtra(Intent.EXTRA_MIME_TYPES, types.toArray(new String[0]));
        ask(i, FILES);
    }

    private void camera(boolean film) {
        this.film = film;
        busy = true;
        // VYRE may use the camera for pages, and Android then wants the permission for this too.
        if (m.checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            take();
        } else {
            since = SystemClock.uptimeMillis();
            m.requestPermissions(new String[] {Manifest.permission.CAMERA}, CAMERA);
        }
    }

    void allowed(boolean yes) {
        if (yes) {
            take();
            return;
        }
        give(null);
        if (SystemClock.uptimeMillis() - since < 700) m.pages.ask.off("camera");
    }

    private void take() {
        try {
            ContentValues v = new ContentValues();
            v.put(MediaStore.MediaColumns.MIME_TYPE, film ? "video/mp4" : "image/jpeg");
            place = m.getContentResolver().insert(film ? MediaStore.Video.Media.EXTERNAL_CONTENT_URI : MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
        } catch (RuntimeException e) {
            Log.w("VYRE", "No place for a picture: " + e.getClass().getSimpleName());
            place = null;
        }
        if (place == null) give(null);
        else ask(new Intent(film ? MediaStore.ACTION_VIDEO_CAPTURE : MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, place).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION), TAKEN);
    }

    private void ask(Intent i, int request) {
        busy = true;
        try {
            m.startActivityForResult(i, request);
        } catch (RuntimeException e) {
            Log.w("VYRE", "No app could choose a file: " + e.getClass().getSimpleName());
            nothing();
        }
    }

    /** The camera has an empty picture waiting, and nobody wants it. */
    private void nothing() {
        if (place != null) m.getContentResolver().delete(place, null, null);
        place = null;
        give(null);
    }

    void result(int request, int result, Intent data) {
        if (request == TAKEN && place != null) {
            Uri at = place;
            if (result != Main.RESULT_OK) {
                nothing();
                return;
            }
            place = null;
            give(new Uri[] {at});
        } else if (request == FILES) {
            List<Uri> out = new ArrayList<>();
            if (result == Main.RESULT_OK && data != null) {
                ClipData c = data.getClipData();
                if (c == null) out.add(data.getData());
                else for (int i = 0; i < c.getItemCount(); i++) out.add(c.getItemAt(i).getUri());
            }
            // Another app could answer with the path to one of VYRE's own files.
            out.removeIf(u -> u == null || !"content".equals(u.getScheme()));
            give(out.isEmpty() ? null : out.toArray(new Uri[0]));
        }
    }
}
