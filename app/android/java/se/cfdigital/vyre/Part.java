package se.cfdigital.vyre;

/** What can take an order from the core and draws something the core knows. See Main.order. */
interface Part {
    /** p[0] is the order's name. True when it was for this part. */
    boolean order(String[] p);

    /**
     * Something has changed. From the core: app, page, bar, tabs, marks, past or setup. From Java:
     * faces when a site's picture has come, and loads for the list of files.
     */
    void draw(String what);
}
