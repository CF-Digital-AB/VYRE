package se.cfdigital.vyre;

/** Who gets what is written in the toolbar's field. */
interface Typed {
    void typed(String text);

    /** The Go key. */
    void go(String text);
}
