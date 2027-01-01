package se.cfdigital.vyre;

import android.annotation.TargetApi;
import android.window.BackEvent;
import android.window.OnBackAnimationCallback;

/** Back from Android 14 on: what it would close follows the finger before it is let go. */
@TargetApi(34)
final class Backs implements OnBackAnimationCallback {
    private final Main m;

    Backs(Main m) {
        this.m = m;
    }

    @Override public void onBackProgressed(BackEvent e) {
        m.root.lean(e.getProgress());
    }

    @Override public void onBackCancelled() {
        m.root.lean(0);
    }

    @Override public void onBackInvoked() {
        m.back();
    }
}
