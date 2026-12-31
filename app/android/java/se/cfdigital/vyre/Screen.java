package se.cfdigital.vyre;

import android.view.View;

/**
 * Something that takes the page's place or the toolbar's: the overview, editing the address, find,
 * history, settings. Root shows one at a time. Everything here is called on the main thread.
 */
abstract class Screen {
    final Main m;

    Screen(Main m) {
        this.m = m;
    }

    /** Lies over the page, from the top edge to the toolbar. Null leaves the page to be seen. */
    abstract View view();

    /** What a screen reader says when it opens. */
    abstract String name();

    /** Gives the toolbar its contents: one call to Dock.tabs, field, own or chosen. */
    abstract void dock(Dock d);

    /** The row of folders is shown above the toolbar. */
    boolean strip() {
        return false;
    }

    /** Drawn in the colours of private tabs. When the answer changes, call m.draw("bar"). */
    boolean secret() {
        return Main.is(m.tab, "private");
    }

    /** Back: true if something inside it closed, such as a selection. False closes the whole screen. */
    boolean back() {
        return false;
    }

    /** The menu button: adds its own rows and says true, or false for the menu of the page. */
    boolean menu(Sheet s) {
        return false;
    }

    /** Something has changed, see Part.draw. */
    void draw(String what) {}

    /** The keyboard has closed by itself. */
    void keyboardClosed() {}

    /** It has been taken away. */
    void closed() {}
}
