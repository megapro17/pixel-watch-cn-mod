import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

public final class PwcnKeyReceiver extends BroadcastReceiver {
    public void onReceive(Context context, Intent intent) {
        try {
            if (intent == null) return;
            String node = intent.getStringExtra("node");
            byte[] data = intent.getByteArrayExtra("data");
            Log.i(PwcnRestoreController.TAG, "broadcast " + intent.getAction() + " node=" + node + " bytes=" + PwcnRestoreController.hex(data));
            if (PwcnRestoreController.ACTION_KEY.equals(intent.getAction())) {
                PwcnRestoreController.onKeyRecoveryResult(data);
            }
        } catch (Throwable t) {
            Log.e(PwcnRestoreController.TAG, "receiver failed", t);
        }
    }
}
