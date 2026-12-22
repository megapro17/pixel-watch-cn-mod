import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.IntentFilter;
import android.util.Log;
import com.google.android.gms.wearable.MessageOptions;
import java.io.ByteArrayOutputStream;
import java.lang.reflect.Method;

public final class PwcnRestoreController {
    static final String TAG = "PwcnRestore";
    static final String ACTION_KEY = "pwcn.KEY_RECOVERY_RESULT";
    static xia sXia;
    static aijs sContinuation;
    static String sNodeId;
    static String sAccount;
    static boolean sRequireCharging;
    static byte[] sBackupRaw;
    static long sBackupToken;
    static boolean sReceiverRegistered;
    static BroadcastReceiver sReceiver;

    public static void begin(xia x, aijs cont, String accountName, boolean requireCharging) {
        try {
            sXia = x;
            sContinuation = cont;
            sNodeId = x == null ? null : x.b;
            sAccount = accountName;
            sRequireCharging = requireCharging;
            sBackupRaw = null;
            sBackupToken = 0;
            Log.i(TAG, "begin node=" + sNodeId + " account=" + sAccount + " charging=" + sRequireCharging);
            registerReceiver();
            sendGetDevices();
        } catch (Throwable t) {
            Log.e(TAG, "begin failed", t);
        }
    }

    static Context ctx() {
        return pwcn.RestoreRpcProbe.sContext;
    }

    static void registerReceiver() {
        if (sReceiverRegistered) return;
        Context c = ctx();
        if (c == null) { Log.e(TAG, "no context for receiver"); return; }
        sReceiver = new PwcnKeyReceiver();
        IntentFilter f = new IntentFilter(ACTION_KEY);
        try {
            Method m = Context.class.getMethod("registerReceiver", BroadcastReceiver.class, IntentFilter.class, int.class);
            m.invoke(c, sReceiver, f, Integer.valueOf(2)); // RECEIVER_EXPORTED
        } catch (Throwable t) {
            try { c.registerReceiver(sReceiver, f); } catch (Throwable t2) { Log.e(TAG, "registerReceiver failed", t2); return; }
        }
        sReceiverRegistered = true;
        Log.i(TAG, "receiver registered");
    }

    static byte[] utf8(String s) {
        try { return s.getBytes("UTF-8"); } catch (Throwable t) { return s.getBytes(); }
    }

    static void writeVarint(ByteArrayOutputStream out, long v) {
        while ((v & ~0x7fL) != 0) {
            out.write((int) ((v & 0x7fL) | 0x80L));
            v >>>= 7;
        }
        out.write((int) v);
    }

    static long readVarint(byte[] b, int[] pos) {
        long result = 0;
        int shift = 0;
        while (pos[0] < b.length && shift < 64) {
            int x = b[pos[0]++] & 0xff;
            result |= ((long) (x & 0x7f)) << shift;
            if ((x & 0x80) == 0) return result;
            shift += 7;
        }
        return result;
    }

    static byte[] getDevicesPayload(String account) {
        try {
            byte[] a = utf8(account);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            out.write(0x0a);
            writeVarint(out, a.length);
            out.write(a);
            out.write(0x10);
            out.write(0x01);
            return out.toByteArray();
        } catch (Throwable t) { throw new RuntimeException(t); }
    }

    static int sGetDevicesAttempts = 0;
    static void sendGetDevices() {
        try {
            Context c = ctx();
            if (c == null || sNodeId == null) { Log.e(TAG, "sendGetDevices missing ctx/node"); return; }
            sGetDevicesAttempts++;
            tbl client = new tbl(c, rzz.a);
            byte[] payload = getDevicesPayload(sAccount);
            Log.i(TAG, "get_devices -> node=" + sNodeId + " try=" + sGetDevicesAttempts + " payload=" + hex(payload));
            suv future = client.D(sNodeId, "/restore/get_devices", payload);
            future.l(new PwcnRestoreCallback(1));
            if (sGetDevicesAttempts < 3) {
                new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(new Runnable() {
                    public void run() {
                        if (sBackupRaw == null) sendGetDevices();
                    }
                }, 12000);
            }
        } catch (Throwable t) { Log.e(TAG, "sendGetDevices failed", t); }
    }

    static void sendStartKeyRecovery() {
        try {
            Context c = ctx();
            if (c == null || sNodeId == null || sBackupRaw == null) { Log.e(TAG, "sendStartKeyRecovery missing data"); return; }
            byte[] a = utf8(sAccount);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            out.write(0x0a);
            writeVarint(out, sBackupRaw.length);
            out.write(sBackupRaw);
            out.write(0x12);
            writeVarint(out, a.length);
            out.write(a);
            out.write(0x18);
            out.write(0x04); // minimum_pin_digits default 4
            out.write(0x20);
            out.write(0x00); // useSettingsLskfInput = false
            byte[] payload = out.toByteArray();
            Log.i(TAG, "start_key_recovery -> node=" + sNodeId + " payload=" + hex(payload));
            tbl client = new tbl(c, rzz.a);
            suv future = client.D(sNodeId, "/restore/start_key_recovery", payload);
            future.l(new PwcnRestoreCallback(2));
        } catch (Throwable t) { Log.e(TAG, "sendStartKeyRecovery failed", t); }
    }

    static void sendStartRestore() {
        try {
            Context c = ctx();
            if (c == null || sNodeId == null) { Log.e(TAG, "sendStartRestore missing ctx/node"); return; }
            byte[] a = utf8(sAccount);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            out.write(0x08);
            writeVarint(out, sBackupToken);
            out.write(0x12);
            writeVarint(out, a.length);
            out.write(a);
            out.write(0x18);
            out.write(sRequireCharging ? 0x01 : 0x00);
            out.write(0x20);
            out.write(0x00); // fast app reinstall false
            byte[] payload = out.toByteArray();
            Log.i(TAG, "start_restore -> node=" + sNodeId + " token=" + sBackupToken + " payload=" + hex(payload));
            tbl client = new tbl(c, rzz.a);
            suv future = client.E(sNodeId, "/restore/start_restore", payload, new MessageOptions(1));
            future.l(new PwcnRestoreCallback(3));
        } catch (Throwable t) { Log.e(TAG, "sendStartRestore failed", t); }
    }

    static void parseGetDevices(byte[] data) {
        int[] pos = {0};
        byte[] raw = null;
        int err = 0;
        while (pos[0] < data.length) {
            long tag = readVarint(data, pos);
            int field = (int) (tag >>> 3);
            int wire = (int) (tag & 7);
            if (wire == 0) {
                long v = readVarint(data, pos);
                if (field == 2) err = (int) v;
            } else if (wire == 2) {
                long len = readVarint(data, pos);
                int l = (int) len;
                if (pos[0] + l > data.length) break;
                if (field == 1 && raw == null) {
                    raw = new byte[l];
                    System.arraycopy(data, pos[0], raw, 0, l);
                }
                pos[0] += l;
            } else if (wire == 5) {
                pos[0] += 4;
            } else if (wire == 1) {
                pos[0] += 8;
            } else {
                break;
            }
        }
        Log.i(TAG, "get_devices parsed rawLen=" + (raw == null ? -1 : raw.length) + " err=" + err);
        if (raw == null) { Log.e(TAG, "no backup device in response"); return; }
        sBackupRaw = raw;
        int[] p = {0};
        long token = 0;
        while (p[0] < raw.length) {
            long tag = readVarint(raw, p);
            int field = (int) (tag >>> 3);
            int wire = (int) (tag & 7);
            if (wire == 0) {
                long v = readVarint(raw, p);
                if (field == 8) token = v;
                Log.d(TAG, "device field " + field + " varint=" + v);
            } else if (wire == 2) {
                long len = readVarint(raw, p);
                int l = (int) len;
                if (field == 13) {
                    try {
                        byte[] nm = new byte[l];
                        System.arraycopy(raw, p[0], nm, 0, l);
                        Log.i(TAG, "device name=" + new String(nm, "UTF-8"));
                    } catch (Throwable ignored) {}
                } else {
                    Log.d(TAG, "device field " + field + " bytes len=" + l);
                }
                if (posSafe(p[0], l, raw.length)) p[0] += l; else break;
            } else if (wire == 5) {
                p[0] += 4;
            } else if (wire == 1) {
                p[0] += 8;
            } else {
                break;
            }
        }
        sBackupToken = token;
        Log.i(TAG, "backup token=" + token + " raw=" + hex(raw));
        sendStartKeyRecovery();
    }

    static boolean posSafe(int pos, int len, int total) {
        return pos >= 0 && len >= 0 && pos + len <= total;
    }

    static void onKeyRecoveryResult(byte[] data) {
        Log.i(TAG, "key_recovery_result bytes=" + hex(data));
        if (data == null) return;
        int[] pos = {0};
        int code = -1;
        while (pos[0] < data.length) {
            long tag = readVarint(data, pos);
            int field = (int) (tag >>> 3);
            int wire = (int) (tag & 7);
            if (wire == 0) {
                long v = readVarint(data, pos);
                if (field == 1) code = (int) v;
                if (field == 2) Log.i(TAG, "lock_screen_set=" + (v != 0));
            } else if (wire == 2) {
                long len = readVarint(data, pos);
                pos[0] += (int) len;
            } else if (wire == 5) {
                pos[0] += 4;
            } else if (wire == 1) {
                pos[0] += 8;
            } else {
                break;
            }
        }
        Log.i(TAG, "key_recovery_result code=" + code);
        if (code == 1) {
            sendStartRestore();
        } else {
            Log.e(TAG, "key recovery not success: " + code);
        }
    }

    static void parseStartRestoreResponse(byte[] data) {
        int[] pos = {0};
        boolean ok = false;
        int status = -1;
        while (pos[0] < data.length) {
            long tag = readVarint(data, pos);
            int field = (int) (tag >>> 3);
            int wire = (int) (tag & 7);
            if (wire == 0) {
                long v = readVarint(data, pos);
                if (field == 1) ok = (v != 0);
                if (field == 2) status = (int) v;
            } else if (wire == 2) {
                long len = readVarint(data, pos);
                pos[0] += (int) len;
            } else if (wire == 5) {
                pos[0] += 4;
            } else if (wire == 1) {
                pos[0] += 8;
            } else {
                break;
            }
        }
        Log.i(TAG, "start_restore response ok=" + ok + " status=" + status);
        if (ok) {
            completeSuccess();
        } else {
            Log.e(TAG, "start_restore failed status=" + status);
        }
    }

    static void completeSuccess() {
        Log.i(TAG, "completeSuccess");
        try {
            if (sXia != null) sXia.e = false;
        } catch (Throwable t) { Log.e(TAG, "xia.e set failed", t); }
        final aijs cont = sContinuation;
        sContinuation = null;
        if (cont == null) { Log.e(TAG, "no continuation"); return; }
        new android.os.Handler(android.os.Looper.getMainLooper()).post(new Runnable() {
            public void run() {
                try {
                    ((aidf) cont).w(xhq.a);
                    Log.i(TAG, "continuation resumed");
                } catch (Throwable t) {
                    Log.e(TAG, "resume failed", t);
                }
            }
        });
    }

    static String hex(byte[] b) {
        if (b == null) return "null";
        StringBuilder sb = new StringBuilder();
        int n = Math.min(b.length, 4096);
        for (int i = 0; i < n; i++) {
            int v = b[i] & 0xff;
            sb.append("0123456789abcdef".charAt(v >> 4));
            sb.append("0123456789abcdef".charAt(v & 0xf));
        }
        return "len=" + b.length + " " + sb.toString();
    }
}
