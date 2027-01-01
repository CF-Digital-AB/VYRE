package se.cfdigital.vyre;

import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

/** The licences of what VYRE is made of. They are long, so each paragraph is a row. */
final class Fine extends Own {
    private final List<String> parts = new ArrayList<>();

    Fine(Main m) {
        super(m);
        try (InputStream in = m.getAssets().open("licences.txt"); Scanner s = new Scanner(in, "UTF-8").useDelimiter("\n\\s*\n")) {
            while (s.hasNext()) parts.add(s.next().trim());
        } catch (IOException e) {
            android.util.Log.w("VYRE", "No licences");
        }
        fill(false);
    }

    @Override String name() {
        return m.core.say("Källkod och licenser");
    }

    @Override void dock(Dock d) {
        d.own(name(), null, 0, null, null);
    }

    @Override List<Item> items() {
        List<Item> out = new ArrayList<>();
        for (String s : parts) if (!s.isEmpty()) out.add(new Item(Item.TEXT, out.size() + 1, s));
        return out;
    }

    /** Back to the settings that it was opened from. */
    @Override boolean back() {
        m.lists.open("setup");
        return true;
    }

    @Override public void tap(Item i, int button) {}
}
