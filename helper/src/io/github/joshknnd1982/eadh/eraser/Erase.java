package io.github.joshknnd1982.eadh.eraser;

import android.app.admin.DevicePolicyManager;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;

/**
 * The PC sends "erase" or "leave" here, with adb's am broadcast. The answer goes back to the PC as the result of the broadcast.
 * leave: give the right to erase back, so that this app can be uninstalled again.
 */
public class Erase extends BroadcastReceiver {
    static final int DONE = 11, REFUSED = 12;

    @Override
    public void onReceive(Context context, Intent intent) {
        DevicePolicyManager manager = (DevicePolicyManager) context.getSystemService(Context.DEVICE_POLICY_SERVICE);
        ComponentName admin = new ComponentName(context, Admin.class);
        String what = intent.getStringExtra("do");
        try {
            if (manager == null || !manager.isAdminActive(admin)) {
                setResult(REFUSED, "not a device admin", null);
            } else if ("leave".equals(what)) {
                manager.removeActiveAdmin(admin);
                setResult(DONE, "left", null);
            } else if ("erase".equals(what)) {
                setResult(DONE, "erasing", null);
                manager.wipeData(intent.getBooleanExtra("card", false) ? DevicePolicyManager.WIPE_EXTERNAL_STORAGE : 0);
            } else {
                setResult(REFUSED, "unknown request", null);
            }
        } catch (RuntimeException e) {
            setResult(REFUSED, e.toString(), null);
        }
    }
}
