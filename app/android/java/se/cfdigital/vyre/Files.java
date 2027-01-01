package se.cfdigital.vyre;

import android.text.format.Formatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Downloaded files, the newest first. From Loads. */
final class Files extends Own {
    private final Map<Long, Loads.One> all = new LinkedHashMap<>();

    Files(Main m) {
        super(m);
        fill(false);
    }

    @Override String name() {
        return m.core.say("Nedladdningar");
    }

    @Override void dock(Dock d) {
        d.own(name(), null, 0, null, null);
    }

    @Override boolean news(String what) {
        return what.equals("loads");
    }

    private String size(long bytes) {
        return Formatter.formatShortFileSize(m, bytes);
    }

    private String state(Loads.One f) {
        switch (f.state) {
            case Loads.RUNNING:
                if (f.size > 0) return m.core.say("%1 av %2 laddat", size(f.got), size(f.size));
                return m.core.say("Laddar ned") + (f.got > 0 ? " · " + size(f.got) : "");
            case Loads.DONE: return m.core.say("Klar") + " · " + size(Math.max(f.size, f.got)) + (f.host.isEmpty() ? "" : " · " + f.host);
            case Loads.FAILED: return m.core.say("Misslyckades");
            case Loads.STOPPED: return m.core.say("Avbruten");
            default: return m.core.say("Filen finns inte kvar");
        }
    }

    @Override List<Item> items() {
        Look k = m.look;
        List<Item> out = new ArrayList<>();
        all.clear();
        for (Loads.One f : Loads.all(m)) {
            all.put(f.id, f);
            Item i = new Item(Item.LINE, (1L << 40) + f.id, f.name);
            i.file = true;
            i.icon = f.type.startsWith("image/") ? R.drawable.i_image : R.drawable.i_file;
            i.iconColor = k.muted;
            i.second = state(f);
            if (f.state == Loads.RUNNING && f.size > 0) i.part = Math.min(1, f.got / (float) f.size);
            i.buttons = new Item.Button[] {f.state == Loads.RUNNING ? new Item.Button(R.drawable.i_close, k.muted, m.core.say("Avbryt"))
                    : f.state == Loads.FAILED || f.state == Loads.STOPPED ? new Item.Button(R.drawable.i_reload, k.muted, m.core.say("Försök igen"))
                    : new Item.Button(R.drawable.i_more, k.muted, m.core.say("Alternativ för %1", f.name))};
            out.add(i);
        }
        if (out.isEmpty()) {
            out.add(new Item(Item.TEXT, NOTHING, m.core.say("Inga nedladdningar än")));
            out.add(new Item(Item.TEXT, MORE, m.core.say("Filer hamnar i mappen Download på telefonen.")));
        }
        return out;
    }

    private Loads.One file(Item i) {
        return i.kind == Item.LINE ? all.get(i.id - (1L << 40)) : null;
    }

    @Override public void tap(Item i, int button) {
        Loads.One f = file(i);
        if (f == null) return;
        if (button == 0) {
            if (f.state == Loads.DONE) Loads.open(m, f.id);
            else if (f.state != Loads.RUNNING) options(f);
        } else if (f.state == Loads.RUNNING) {
            Loads.stop(m, f.id);
        } else if (f.state == Loads.FAILED || f.state == Loads.STOPPED) {
            Loads.again(m, f.id);
        } else {
            options(f);
        }
    }

    @Override public void hold(Item i) {
        Loads.One f = file(i);
        if (f != null) options(f);
    }

    @Override public Map<String, Runnable> extras(Item i) {
        Loads.One f = file(i);
        Map<String, Runnable> out = new LinkedHashMap<>();
        if (f != null) out.put(m.core.say("Alternativ för %1", f.name), () -> options(f));
        return out;
    }

    private void options(Loads.One f) {
        boolean there = f.state == Loads.DONE;
        Sheet s = new Sheet(m, f.name).title(f.name);
        if (there) s.danger(R.drawable.i_trash, m.core.say("Ta bort filen"), () -> {
            String text = m.core.say("Vill du ta bort filen %1? Det går inte att ångra.", f.name);
            new Sheet(m, text).title(text).ask(m.core.say("Avbryt"), m.core.say("Ta bort"), true, yes -> {
                if (yes) Loads.remove(m, f.id, true);
            }).show();
        });
        if (f.state != Loads.RUNNING) s.row(R.drawable.i_close, m.core.say("Ta bort från listan"), null, () -> Loads.remove(m, f.id, false));
        if (f.state == Loads.RUNNING) s.row(R.drawable.i_close, m.core.say("Avbryt"), null, () -> Loads.stop(m, f.id));
        if (f.state == Loads.FAILED || f.state == Loads.STOPPED) s.row(R.drawable.i_reload, m.core.say("Försök igen"), null, () -> Loads.again(m, f.id));
        if (there) s.row(R.drawable.i_share, m.core.say("Dela"), null, () -> Loads.share(m, f.id));
        if (there) s.row(R.drawable.i_outside, m.core.say("Öppna"), null, () -> Loads.open(m, f.id));
        s.show();
    }
}
