import android.content.Context;
import android.content.Intent;
import java.lang.reflect.Method;
import android.os.Looper;

public class SendByteBroadcast {
    public static void main(String[] args) throws Exception {
        Looper.prepare();
        Class<?> at = Class.forName("android.app.ActivityThread");
        Method sm = at.getMethod("systemMain");
        Object t = sm.invoke(null);
        Method gs = at.getMethod("getSystemContext");
        Context ctx = (Context) gs.invoke(t);
        Intent i = new Intent("pwcn.KEY_RECOVERY_RESULT");
        i.setPackage("com.google.android.apps.wear.companion");
        i.putExtra("data", new byte[]{(byte)0x08, (byte)0x01});
        if (args.length > 0) i.putExtra("node", args[0]);
        ctx.sendBroadcast(i);
        System.out.println("sent");
    }
}
