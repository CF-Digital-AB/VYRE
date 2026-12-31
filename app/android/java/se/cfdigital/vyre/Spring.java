package se.cfdigital.vyre;

import android.view.Choreographer;

/** Moves a number to its end from where the finger let go, with the finger's speed, and never past it and back. */
final class Spring implements Choreographer.FrameCallback {
    interface Step {
        void at(float x);
    }

    private final float end, c1, c2, w;
    private final Step step;
    private final Runnable done;
    private long began;
    private boolean stopped;

    /** `speed` is per second and `seconds` how long it takes to answer: .30 for a sheet, .32 for a page. */
    Spring(float from, float end, float speed, float seconds, Step step, Runnable done) {
        this.end = end;
        this.step = step;
        this.done = done;
        w = (float) (2 * Math.PI / seconds);
        c1 = from - end;
        c2 = speed + w * c1;
        Choreographer.getInstance().postFrameCallback(this);
    }

    /** A finger has caught it. `done` is not run. */
    void stop() {
        stopped = true;
    }

    @Override public void doFrame(long now) {
        if (stopped) return;
        if (began == 0) began = now;
        float t = (now - began) / 1e9f, x = (float) ((c1 + c2 * t) * Math.exp(-w * t));
        if (t > .05f && Math.abs(x) < .5f || !android.animation.ValueAnimator.areAnimatorsEnabled()) {
            step.at(end);
            if (done != null) done.run();
            return;
        }
        step.at(end + x);
        Choreographer.getInstance().postFrameCallback(this);
    }
}
