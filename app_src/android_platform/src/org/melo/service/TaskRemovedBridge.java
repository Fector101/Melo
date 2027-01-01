package org.melo.service;

import android.util.Log;

/**
 * Java bridge that forwards Service.onTaskRemoved() to Python.
 *
 * Same listener pattern as org.android_notify.music.MediaSessionCallback:
 * Python registers a pyjnius implementation of TaskRemovedListener, and the
 * patched p4a service calls dispatch() from onTaskRemoved().
 */
public final class TaskRemovedBridge {

    private static final String TAG = "TaskRemovedBridge";

    public interface TaskRemovedListener {
        void onTaskRemoved();
    }

    private static volatile TaskRemovedListener listener;

    private TaskRemovedBridge() {
    }

    public static void setListener(TaskRemovedListener newListener) {
        listener = newListener;
    }

    public static void dispatch() {
        TaskRemovedListener current = listener;
        if (current == null) {
            Log.w(TAG, "Ignoring onTaskRemoved; no active listener");
            return;
        }
        try {
            current.onTaskRemoved();
        } catch (Throwable e) {
            Log.e(TAG, "TaskRemoved listener failed", e);
        }
    }
}
