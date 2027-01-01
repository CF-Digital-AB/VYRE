package se.cfdigital.vyre;

import android.app.Activity;
import android.app.role.RoleManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.SystemClock;
import android.provider.Settings;
import android.widget.Toast;

/** Being the phone's browser. */
final class Role {
    static final int REQUEST = 100;
    private static long asked;

    private Role() {}

    static boolean held(Main m) {
        RoleManager r = m.getSystemService(RoleManager.class);
        return r != null && r.isRoleHeld(RoleManager.ROLE_BROWSER);
    }

    static boolean possible(Main m) {
        RoleManager r = m.getSystemService(RoleManager.class);
        return r != null && r.isRoleAvailable(RoleManager.ROLE_BROWSER);
    }

    static void ask(Main m) {
        if (!possible(m) || held(m)) {
            settings(m);
            return;
        }
        asked = SystemClock.uptimeMillis();
        try {
            m.startActivityForResult(m.getSystemService(RoleManager.class).createRequestRoleIntent(RoleManager.ROLE_BROWSER), REQUEST);
        } catch (ActivityNotFoundException e) {
            settings(m);
        }
    }

    static void answered(Main m, int result) {
        if (held(m)) m.root.note(m.core.say("VYRE är nu din standardwebbläsare"), null, null);
        // Android says no at once and shows nothing when the user has said no before.
        else if (result == Activity.RESULT_CANCELED && SystemClock.uptimeMillis() - asked < 500) settings(m);
        m.role();
    }

    /** Android's own list of default apps, with a word about where to go in it. */
    private static void settings(Main m) {
        try {
            m.startActivity(new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS));
            if (!held(m)) Toast.makeText(m, m.core.say("Välj Webbläsarapp och sedan VYRE"), Toast.LENGTH_LONG).show();
        } catch (ActivityNotFoundException e) {
            android.util.Log.w("VYRE", "No settings for default apps");
        }
    }
}
