package se.cfdigital.vyre;

/** Runs on the computer: javac Names.java Ward.java WardTest.java, java se.cfdigital.vyre.WardTest. */
final class WardTest {
    private static final String PAUSED = "https://paused.example/a", GUARDED = "https://guarded.example/b", OTHER = "https://frame.example/";
    private static int checks;

    private static void is(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static Ward on(String url, boolean guarded) {
        Ward w = new Ward();
        w.coming(url, guarded);
        w.begun(url, guarded);
        return w;
    }

    public static void main(String[] args) {
        is(new Ward().guards("") && new Ward().here(), "on from the beginning");

        Ward w = on(PAUSED, false);
        for (String from : new String[] {"", PAUSED, OTHER}) is(!w.guards(from) && w.page(from) == null, "one page alone decides for everything on it");

        // From a page with a pause to one without. What WebView says of the page before comes late.
        w.coming(GUARDED, true);
        is(w.guards("https://guarded.example/") && GUARDED.equals(w.page("https://guarded.example/")), "the first requests of the next page");
        is(!w.guards(PAUSED) && w.page(PAUSED) == null, "the last ones of the page before");
        is(w.guards("") && GUARDED.equals(w.page("")), "one that says nothing is from the page that comes");
        w.still();
        is(w.guards(GUARDED) && GUARDED.equals(w.page(GUARDED)), "the page before is ready, and the next one is still guarded");
        is(w.guards("") && w.guards(OTHER) && w.page("") == null, "and so is what nobody can tell");
        is(!w.guards(PAUSED), "but the pause is still there");
        is(!w.here(), "the page on show is the one before");
        w.begun(GUARDED + "#part", true);
        is(w.here() && w.guards("") && w.guards(PAUSED) && w.page(GUARDED) == null, "it has begun");

        // And back.
        w.coming(PAUSED, false);
        is(!w.guards("https://paused.example/") && !w.guards("") && w.guards(GUARDED), "the pause holds from the first request");
        w.still();
        is(!w.guards(PAUSED) && w.guards(GUARDED) && w.guards(""), "also when the page before is ready late");
        w.begun(PAUSED, false);
        is(!w.guards("") && !w.guards(GUARDED), "and alone again");

        // The page before says late that it has begun.
        w = on(GUARDED, true);
        w.coming(PAUSED, false);
        w.coming(GUARDED, true);
        w.begun(PAUSED, false);
        is(w.guards(GUARDED) && !w.guards(PAUSED) && w.guards(""), "a page that was left at once does not decide for the next");
        w.begun(GUARDED, true);
        is(w.guards("") && w.page("") == null, "then the next one begins");

        // A file, or an empty answer: no page came.
        w = on(PAUSED, false);
        w.coming("https://guarded.example/file.zip", true);
        w.still();
        is(!w.guards(PAUSED) && w.page(PAUSED) == null && !w.here(), "the page that stays keeps its pause");
        is(w.guards(OTHER), "a frame on it is guarded as long as nobody knows that no page comes");
        w.stays();
        is(!w.guards(OTHER) && !w.guards("") && w.page("") == null, "and has the pause again when it is known");

        // The page itself is asked for before the core can be.
        w = on(PAUSED, false);
        w.coming(GUARDED, true);
        w.asked(GUARDED, null);
        is(w.guards("") && w.guards(GUARDED) && !w.guards(PAUSED), "what was said of it holds, not the pause on the page before");
        w = on(PAUSED, false);
        w.asked(GUARDED, null);
        is(w.guards("") && w.guards(GUARDED), "on for a site that nobody has told about, as where a form goes");
        w.asked("https://paused.example/form", null);
        is(!w.guards("") && !w.guards(PAUSED), "the same site keeps its pause");
        w.asked(GUARDED, false);
        is(!w.guards(GUARDED), "and what is known is used");

        // Turned on and off, for a whole site.
        w = on(GUARDED, true);
        w.turn("https://guarded.example/elsewhere", false);
        is(!w.here() && !w.guards(""), "a pause");
        w.coming(PAUSED, false);
        w.turn(PAUSED, true);
        is(w.guards(PAUSED) && !w.guards(GUARDED), "on again for the page that comes, and not for the one on show");
        w.turn(OTHER, true);
        is(!w.here(), "another site is another matter");
        System.out.println("ok: which page a request is from, " + checks + " checks");
    }
}
