.class public final Lpwcn/CnStarter;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static start(Landroid/content/Context;)V
    .locals 4
    if-nez p0, :cond_0
    return-void
    :cond_0
    :try_start_0
    new-instance v0, Landroid/content/Intent;
    const-string v1, "com.google.android.gms.wearable.BIND"
    invoke-direct {v0, v1}, Landroid/content/Intent;-><init>(Ljava/lang/String;)V
    new-instance v1, Landroid/content/ComponentName;
    const-string v2, "com.google.android.wearable.app.cn"
    const-string v3, "com.google.android.gms.wearable.service.WearableService"
    invoke-direct {v1, v2, v3}, Landroid/content/ComponentName;-><init>(Ljava/lang/String;Ljava/lang/String;)V
    invoke-virtual {v0, v1}, Landroid/content/Intent;->setComponent(Landroid/content/ComponentName;)Landroid/content/Intent;
    invoke-virtual {p0, v0}, Landroid/content/Context;->startService(Landroid/content/Intent;)Landroid/content/ComponentName;
    move-result-object v0
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0
    if-nez v0, :cond_ret
    invoke-static {p0}, Lpwcn/CnStarter;->startFallback(Landroid/content/Context;)V
    :cond_ret
    return-void
    :catch_0
    move-exception v0
    invoke-static {p0}, Lpwcn/CnStarter;->startFallback(Landroid/content/Context;)V
    return-void
.end method

.method public static startFallback(Landroid/content/Context;)V
    .locals 4
    if-nez p0, :cond_0
    return-void
    :cond_0
    :try_start_0
    new-instance v0, Landroid/content/Intent;
    invoke-direct {v0}, Landroid/content/Intent;-><init>()V
    new-instance v1, Landroid/content/ComponentName;
    const-string v2, "com.google.android.wearable.app.cn"
    const-string v3, "com.google.android.clockwork.companion.launcher.LauncherActivity"
    invoke-direct {v1, v2, v3}, Landroid/content/ComponentName;-><init>(Ljava/lang/String;Ljava/lang/String;)V
    invoke-virtual {v0, v1}, Landroid/content/Intent;->setComponent(Landroid/content/ComponentName;)Landroid/content/Intent;
    const-string v2, "pwcn.UNSTOP"
    invoke-virtual {v0, v2}, Landroid/content/Intent;->setAction(Ljava/lang/String;)Landroid/content/Intent;
    const/high16 v2, 0x10000000
    invoke-virtual {v0, v2}, Landroid/content/Intent;->addFlags(I)Landroid/content/Intent;
    invoke-virtual {p0, v0}, Landroid/content/Context;->startActivity(Landroid/content/Intent;)V
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    move-exception v0
    return-void
.end method

.method public static startAndWait(Landroid/content/Context;)V
    .locals 2
    invoke-static {p0}, Lpwcn/CnStarter;->start(Landroid/content/Context;)V
    const-wide/16 v0, 0xbb8
    :try_start_0
    invoke-static {v0, v1}, Ljava/lang/Thread;->sleep(J)V
    :try_end_0
    .catch Ljava/lang/InterruptedException; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    return-void
.end method

.method public static settle()V
    .locals 2
    const-wide/16 v0, 0x1194
    :try_start_0
    invoke-static {v0, v1}, Ljava/lang/Thread;->sleep(J)V
    :try_end_0
    .catch Ljava/lang/InterruptedException; {:try_start_0 .. :try_end_0} :catch_0
    return-void
    :catch_0
    return-void
.end method
