package se.cfdigital.vyre;

import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.accessibility.AccessibilityNodeInfo;
import java.util.ArrayList;
import java.util.List;

/** What a screen reader says about a view besides its name, and what it offers instead of gestures. */
final class Spoken extends View.AccessibilityDelegate {
    private final String kind;
    private final List<String> names = new ArrayList<>();
    private final List<Runnable> acts = new ArrayList<>();
    private Boolean checked;

    /** `kind` is the class that Android's own views of the same sort have, such as android.widget.Button. */
    private Spoken(String kind) {
        this.kind = kind;
    }

    static Spoken as(View v, String kind) {
        Spoken s = new Spoken(kind);
        v.setAccessibilityDelegate(s);
        return s;
    }

    /** The extra actions, for the tests. */
    List<String> names() {
        return names;
    }

    /** A switch, or one of several choices. */
    Spoken checked(boolean on) {
        checked = on;
        return this;
    }

    Spoken action(String name, Runnable act) {
        names.add(name);
        acts.add(act);
        return this;
    }

    /** What is so just now, such as Not secure. Android 10 has no place for it, so there it follows the name. */
    static void state(View v, String name, String state) {
        if (Build.VERSION.SDK_INT >= 30) {
            v.setContentDescription(name);
            v.setStateDescription(state);
        } else {
            v.setContentDescription(state == null ? name : name + ", " + state);
        }
    }

    // Numbers for actions of one's own have to look like resources of the app.
    private static final int FIRST = 0x7f7f0000;

    @Override public void onInitializeAccessibilityNodeInfo(View v, AccessibilityNodeInfo info) {
        super.onInitializeAccessibilityNodeInfo(v, info);
        info.setClassName(kind);
        if (checked != null) {
            info.setCheckable(true);
            info.setChecked(checked);
        }
        for (int i = 0; i < names.size(); i++) info.addAction(new AccessibilityNodeInfo.AccessibilityAction(FIRST + i, names.get(i)));
    }

    @Override public boolean performAccessibilityAction(View v, int action, Bundle more) {
        int i = action - FIRST;
        if (i < 0 || i >= acts.size()) return super.performAccessibilityAction(v, action, more);
        acts.get(i).run();
        return true;
    }
}
