package se.cfdigital.vyre;

/**
 * Which page a request comes from, and whether Shield is on there. The first requests of a page can
 * come before WebView has said that it has begun, and the last ones of the page before it after that.
 * For any thread. Knows nothing of Android, see WardTest.
 */
final class Ward {
    /** The page on show, and the one on its way or null. */
    private String at = "", to;
    private boolean on = true, then;
    /** Nothing loads as far as we have been told, so the one on its way may never come. */
    private boolean still;

    /** This page has taken the place of the one before. */
    synchronized void begun(String url, boolean guarded) {
        at = url;
        on = guarded;
        if (to != null && Names.page(to).equals(Names.page(url))) to = null;
        else still = true;
    }

    synchronized void coming(String url, boolean guarded) {
        to = url;
        then = guarded;
        still = false;
    }

    /**
     * The page itself is asked for. `guarded` is null when that cannot be known at once. Then what was said
     * when it began to come holds, or what holds for the same site now, and otherwise Shield is on.
     */
    synchronized void asked(String url, Boolean guarded) {
        String site = Names.host(url);
        if (guarded != null) coming(url, guarded);
        else if (to == null || !Names.host(to).equals(site)) coming(url, !Names.host(at).equals(site) || on);
        else coming(url, then);
    }

    /**
     * Nothing loads any more. It may be the page before that is told about, just after the next one has
     * been asked for, and so that one is not forgotten.
     */
    synchronized void still() {
        still = true;
    }

    /** No page comes: it was a file, or the user chose to stay. */
    synchronized void stays() {
        to = null;
    }

    /** Shield has been turned on or off for the site of this address. */
    synchronized void turn(String url, boolean guarded) {
        String site = Names.host(url);
        if (Names.host(at).equals(site)) on = guarded;
        if (to != null && Names.host(to).equals(site)) then = guarded;
    }

    /** Whether it is on for the page on show. */
    synchronized boolean here() {
        return on;
    }

    /** The page on its way if the request is from there, otherwise null. `from` is what the request says of its page, or empty. */
    synchronized String page(String from) {
        int who = who(from);
        return who > 0 || who == 0 && !still ? to : null;
    }

    /** Whether Shield is on for a request. It is when nobody can tell which of two pages asks, and nothing loads. */
    synchronized boolean guards(String from) {
        int who = who(from);
        return who < 0 ? on : who > 0 || !still ? then : on || then;
    }

    /** -1: the page on show. 1: the one on its way. 0: it cannot be told. */
    private int who(String from) {
        if (to == null) return -1;
        String site = Names.host(from);
        boolean old = site.equals(Names.host(at)), next = site.equals(Names.host(to));
        return site.isEmpty() || old == next ? 0 : next ? 1 : -1;
    }
}
