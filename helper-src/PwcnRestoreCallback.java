import android.util.Log;

public final class PwcnRestoreCallback implements sup {
    final int stage;
    public PwcnRestoreCallback(int stage) { this.stage = stage; }
    public void a(suv f) {
        try {
            if (!f.j()) {
                Log.e(PwcnRestoreController.TAG, "stage=" + stage + " FAILED", f.e());
                return;
            }
            Object o = f.f();
            byte[] data = (o instanceof byte[]) ? (byte[]) o : null;
            Log.i(PwcnRestoreController.TAG, "stage=" + stage + " ok bytes=" + PwcnRestoreController.hex(data));
            if (data == null) return;
            if (stage == 1) {
                PwcnRestoreController.parseGetDevices(data);
            } else if (stage == 2) {
                Log.i(PwcnRestoreController.TAG, "start_key_recovery acknowledged; waiting for result broadcast");
            } else if (stage == 3) {
                PwcnRestoreController.parseStartRestoreResponse(data);
            }
        } catch (Throwable t) {
            Log.e(PwcnRestoreController.TAG, "callback stage=" + stage + " exception", t);
        }
    }
}
