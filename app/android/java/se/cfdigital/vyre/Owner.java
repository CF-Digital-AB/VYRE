package se.cfdigital.vyre;

import java.util.Map;

/** Whoever fills a list with rows, and is asked what they do. */
interface Owner {
    /** 0 is the row itself, then its buttons from 1. */
    void tap(Item i, int button);

    /** Held and let go without having moved, or the right button of a mouse. */
    default void hold(Item i) {}

    /** Swept out of the list, or Delete on a keyboard. */
    default void swiped(Item i) {}

    /** What a screen reader says it is. */
    default String name(Item i) {
        return i.second.isEmpty() ? i.title : i.title + ", " + i.second;
    }

    /** What is so just now, or null. */
    default String state(Item i) {
        return null;
    }

    /** What a screen reader offers besides tapping. */
    default Map<String, Runnable> extras(Item i) {
        return Map.of();
    }

    // --------------------------------------------------------------- A row on its way to another place

    /** It has been lifted from the list. */
    default void lifted(Item i) {}

    /** Whether it can stand before the row with the number `below`, which is the count of rows for the end. */
    default boolean fits(Item i, int below) {
        return true;
    }

    /** Whether it can be put into `onto` by letting go over it. */
    default boolean takes(Item i, Item onto) {
        return false;
    }

    /** It has been held over `onto` for a while. */
    default void waits(Item i, Item onto) {}

    /** The colour of the folder it would come into, or 0. */
    default int into(Item i, int above, int below, boolean low) {
        return 0;
    }

    /** Let go between two rows, or over `onto` when that is not null. */
    default void dropped(Item i, int above, int below, boolean low, Item onto) {}

    /** The drag is over, whether it was let go or called off. Comes after `dropped`. */
    default void landed(Item i) {}
}
