package se.cfdigital.vyre;

import android.view.KeyEvent;
import android.view.KeyboardShortcutGroup;
import android.view.KeyboardShortcutInfo;
import java.util.ArrayList;
import java.util.List;

/** A keyboard with keys. The same shortcuts as on the desktop, before the page gets them. */
final class Keys {
    private static final int CTRL = KeyEvent.META_CTRL_ON, SHIFT = KeyEvent.META_SHIFT_ON, ALT = KeyEvent.META_ALT_ON;

    private Keys() {}

    /** True when the key was VYRE's. Letting go of it says nothing to the page either. */
    static boolean press(Main m, KeyEvent e) {
        int code = e.getKeyCode(), how = e.getMetaState() & (CTRL | SHIFT | ALT);
        boolean ctrl = (how & CTRL) != 0, shift = (how & SHIFT) != 0, alt = (how & ALT) != 0, down = e.getAction() == KeyEvent.ACTION_DOWN;
        if (code == KeyEvent.KEYCODE_ESCAPE) {
            // Pages use it too, so it is only taken when there is something to close.
            if (m.root.clean()) return false;
            return !down || e.getRepeatCount() > 0 || m.root.back();
        }
        Runnable act = act(m, code, ctrl, shift, alt);
        if (act == null) return false;
        // A question has to be answered first.
        if (down && (e.getRepeatCount() == 0 || code == KeyEvent.KEYCODE_TAB) && m.root.sheet() == null) act.run();
        return true;
    }

    private static Runnable act(Main m, int code, boolean ctrl, boolean shift, boolean alt) {
        String id = m.tab.get("id");
        boolean page = m.pages.front() != null;
        if (ctrl && !alt) {
            if (code >= KeyEvent.KEYCODE_1 && code <= KeyEvent.KEYCODE_9) return () -> number(m, code - KeyEvent.KEYCODE_1);
            switch (code) {
                case KeyEvent.KEYCODE_T: return shift ? () -> m.core.turn("reopen") : () -> m.lists.newTab(false);
                case KeyEvent.KEYCODE_N: return () -> m.lists.newTab(shift);
                case KeyEvent.KEYCODE_W: return () -> m.core.turn(Core.line("close", id));
                case KeyEvent.KEYCODE_TAB: return () -> beside(m, shift);
                case KeyEvent.KEYCODE_L: return () -> m.lists.edit(m.tab.getOrDefault("url", ""));
                case KeyEvent.KEYCODE_F: return page ? () -> m.root.screen(new Find(m)) : null;
                case KeyEvent.KEYCODE_R: return () -> m.core.turn(Core.line("reload", id));
                case KeyEvent.KEYCODE_D: return () -> m.core.turn(Core.line("mark", id));
                case KeyEvent.KEYCODE_H: return () -> m.lists.open("past");
                case KeyEvent.KEYCODE_J: return () -> m.lists.open("loads");
                case KeyEvent.KEYCODE_P: return page ? () -> m.pages.print() : null;
                case KeyEvent.KEYCODE_COMMA: return () -> m.lists.open("setup");
                default: return null;
            }
        }
        if (alt && !ctrl) {
            if (code == KeyEvent.KEYCODE_DPAD_LEFT) return m::back;
            return code == KeyEvent.KEYCODE_DPAD_RIGHT ? () -> m.core.turn(Core.line("forward", id)) : null;
        }
        switch (code) {
            case KeyEvent.KEYCODE_F5: return () -> m.core.turn(Core.line("reload", id));
            case KeyEvent.KEYCODE_FORWARD: return () -> m.core.turn(Core.line("forward", id));
            case KeyEvent.KEYCODE_REFRESH: return () -> m.core.turn(Core.line("reload", id));
            case KeyEvent.KEYCODE_SEARCH: return () -> m.lists.edit("");
            case KeyEvent.KEYCODE_MENU: return () -> Menu.open(m);
            case KeyEvent.KEYCODE_F6: return () -> {
                if (m.root.dock.hasFocus()) m.pages.view().requestFocus();
                else {
                    m.root.unfold();
                    m.root.dock.enter();
                }
            };
            case KeyEvent.KEYCODE_F11: return () -> m.root.wide();
            default: return null;
        }
    }

    /** The neighbour, and round again from the ends. */
    private static void beside(Main m, boolean back) {
        String next = m.tab.getOrDefault(back ? "prev" : "next", "");
        if (next.isEmpty()) {
            List<String> all = tabs(m);
            if (all.size() < 2) return;
            next = all.get(back ? all.size() - 1 : 0);
        }
        m.root.screen(null);
        m.core.turn(Core.line("show", next));
    }

    private static void number(Main m, int n) {
        List<String> all = tabs(m);
        if (n == 8) n = all.size() - 1;
        if (n < 0 || n >= all.size()) return;
        m.root.screen(null);
        m.core.turn(Core.line("show", all.get(n)));
    }

    private static List<String> tabs(Main m) {
        List<String> out = new ArrayList<>();
        for (String[] p : m.core.rows("tabs", Main.is(m.tab, "private") ? 1 : 0, "")) if (p[0].equals("tab")) out.add(p[1]);
        return out;
    }

    /** What Android shows when the search key is held. */
    static void list(Main m, List<KeyboardShortcutGroup> data) {
        List<KeyboardShortcutInfo> k = new ArrayList<>();
        k.add(new KeyboardShortcutInfo(m.core.say("Ny flik"), KeyEvent.KEYCODE_T, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Ny privat flik"), KeyEvent.KEYCODE_N, CTRL | SHIFT));
        k.add(new KeyboardShortcutInfo(m.core.say("Stäng fliken"), KeyEvent.KEYCODE_W, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Öppna stängd flik igen"), KeyEvent.KEYCODE_T, CTRL | SHIFT));
        k.add(new KeyboardShortcutInfo(m.core.say("Nästa flik"), KeyEvent.KEYCODE_TAB, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Föregående flik"), KeyEvent.KEYCODE_TAB, CTRL | SHIFT));
        k.add(new KeyboardShortcutInfo(m.core.say("Adress"), KeyEvent.KEYCODE_L, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Hitta på sidan"), KeyEvent.KEYCODE_F, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Ladda om"), KeyEvent.KEYCODE_R, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Tillbaka"), KeyEvent.KEYCODE_DPAD_LEFT, ALT));
        k.add(new KeyboardShortcutInfo(m.core.say("Framåt"), KeyEvent.KEYCODE_DPAD_RIGHT, ALT));
        k.add(new KeyboardShortcutInfo(m.core.say("Spara"), KeyEvent.KEYCODE_D, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Historik"), KeyEvent.KEYCODE_H, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Nedladdningar"), KeyEvent.KEYCODE_J, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Skriv ut"), KeyEvent.KEYCODE_P, CTRL));
        k.add(new KeyboardShortcutInfo(m.core.say("Inställningar"), KeyEvent.KEYCODE_COMMA, CTRL));
        data.add(new KeyboardShortcutGroup("VYRE", k));
    }
}
