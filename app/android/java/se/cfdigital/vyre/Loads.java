package se.cfdigital.vyre;

import java.util.List;

/** Files that are being fetched or have been, through Android's DownloadManager. */
final class Loads {
    static final int RUNNING = 0, DONE = 1, FAILED = 2, STOPPED = 3, MISSING = 4;

    /** One row of the list. */
    static final class One {
        long id, got, size, when;
        int state;
        String name = "", host = "", type = "";
    }

    private Loads() {}

    /** Newest first. */
    static List<One> all(Main m) {
        return List.of();
    }

    static void open(Main m, long id) {}
    static void stop(Main m, long id) {}
    static void again(Main m, long id) {}
    static void share(Main m, long id) {}

    /** Takes it off the list, and the file as well if `file`. */
    static void remove(Main m, long id, boolean file) {}
}
