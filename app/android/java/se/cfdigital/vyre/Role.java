package se.cfdigital.vyre;

import android.app.role.RoleManager;

/** Being the phone's browser. */
final class Role {
    static final int REQUEST = 100;

    private Role() {}

    static boolean held(Main m) {
        return m.getSystemService(RoleManager.class).isRoleHeld(RoleManager.ROLE_BROWSER);
    }

    static boolean possible(Main m) {
        return m.getSystemService(RoleManager.class).isRoleAvailable(RoleManager.ROLE_BROWSER);
    }

    static void ask(Main m) {
        m.startActivityForResult(m.getSystemService(RoleManager.class).createRequestRoleIntent(RoleManager.ROLE_BROWSER), REQUEST);
    }

    static void answered(Main m, int result) {}
}
