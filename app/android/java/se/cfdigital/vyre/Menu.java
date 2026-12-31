package se.cfdigital.vyre;

/** The sheet of the menu button. */
final class Menu {
    private Menu() {}

    /** The menu of the page, or the one of the screen that is open. */
    static void open(Main m) {
        Sheet s = new Sheet(m, m.core.say("Meny"));
        if (m.root.screen() != null && m.root.screen().menu(s)) {
            s.show();
            return;
        }
        String id = m.tab.get("id");
        s.row(R.drawable.i_settings, m.core.say("Inställningar"), null, () -> m.lists.open("setup"));
        s.row(R.drawable.i_history, m.core.say("Historik"), null, () -> m.lists.open("past"));
        s.row(R.drawable.i_private, m.core.say("Ny privat flik"), null, () -> m.lists.newTab(true));
        if (Main.is(m.tab, "forward")) s.row(R.drawable.i_forward, m.core.say("Framåt"), null, () -> m.core.turn(Core.line("forward", id)));
        s.show();
    }

    /** Hold on the tabs button: the last used tabs. */
    static void quick(Main m) {}
}
