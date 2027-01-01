package se.cfdigital.vyre;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Executor;

/** Sites' own pictures, 48 x 48, by the name of the site without www. Nothing from a private tab comes here. */
final class Faces {
    private static final int SIZE = 48, MOST = 400;
    private final Main m;
    private final Executor work;
    private final File folder;
    /** Null for a site that has none on the disk. */
    private final Map<String, Bitmap> known = new LinkedHashMap<>(64, .75f, true) {
        @Override protected boolean removeEldestEntry(Map.Entry<String, Bitmap> e) {
            return size() > MOST;
        }
    };
    private boolean drawing;

    Faces(Main m, Executor work) {
        this.m = m;
        this.work = work;
        folder = new File(m.getCacheDir(), "bilder");
        work.execute(this::thin);
    }

    /** Null when there is none or it has to be read first. Then `faces` is drawn when it has come. */
    Bitmap get(String host) {
        String name = Names.bare(host);
        if (known.containsKey(name) || !good(name)) return known.get(name);
        known.put(name, null);
        work.execute(() -> {
            // Android writes the name of a file that is not there in its log, and here that is the name of a site.
            Bitmap b = file(name).exists() ? BitmapFactory.decodeFile(file(name).getPath()) : null;
            if (b != null) m.runOnUiThread(() -> take(name, b));
        });
        return null;
    }

    void keep(String host, Bitmap icon) {
        String name = Names.bare(host);
        if (!good(name) || icon.getWidth() < 1 || icon.getHeight() < 1) return;
        Bitmap b = Bitmap.createScaledBitmap(icon, SIZE, SIZE, true);
        take(name, b);
        work.execute(() -> {
            folder.mkdirs();
            // Written beside and moved, so that half a picture is never read.
            File part = new File(folder, "ny");
            try (FileOutputStream out = new FileOutputStream(part)) {
                b.compress(Bitmap.CompressFormat.PNG, 100, out);
            } catch (IOException e) {
                return;
            }
            part.renameTo(file(name));
        });
    }

    void clear() {
        known.clear();
        work.execute(() -> {
            File[] all = folder.listFiles();
            if (all != null) for (File f : all) f.delete();
        });
        soon();
    }

    /** The history has been deleted, and a picture has the name of its site. */
    void only(Set<String> names) {
        known.keySet().removeIf(n -> !names.contains(n));
        work.execute(() -> {
            File[] all = folder.listFiles();
            if (all != null) for (File f : all) if (!names.contains(f.getName().replaceFirst("\\.png$", ""))) f.delete();
        });
    }

    private void take(String name, Bitmap b) {
        known.put(name, b);
        soon();
    }

    /** A list asks for many at once, and is drawn once for all of them. */
    private void soon() {
        if (drawing) return;
        drawing = true;
        m.pages.view().postDelayed(() -> {
            drawing = false;
            if (!m.isDestroyed()) m.draw("faces");
        }, 100);
    }

    private File file(String name) {
        return new File(folder, name + ".png");
    }

    /** What may be the name of a file. */
    private static boolean good(String host) {
        return host.length() < 120 && host.matches("[a-z0-9][a-z0-9.-]*");
    }

    /** The oldest go when there are too many. */
    private void thin() {
        File[] all = folder.listFiles();
        if (all == null || all.length <= MOST) return;
        Arrays.sort(all, Comparator.comparingLong(File::lastModified));
        for (int i = 0; i < all.length - MOST * 3 / 4; i++) all[i].delete();
    }
}
