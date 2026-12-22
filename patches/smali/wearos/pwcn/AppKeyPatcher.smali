.class public final Lpwcn/AppKeyPatcher;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static rewrite(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    .locals 3
    const-string v0, "b9a1e0a45fd7631730639f0c8a35616e120da9c2"
    invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :cond_ret
    const-string v0, "com.google.android.apps.wear.companion"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :cond_cn
    const-string p1, "78f631ae7d905e163085a790049b875db65cab52"
    return-object p1
    :cond_cn
    const-string v0, "com.google.android.wearable.app.cn"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-nez v0, :cond_cn_official
    const-string v0, "com.google.android.wearable.app"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :cond_ret
    :cond_cn_official
    const-string p1, "a197f9212f2fed64f0ff9c2a4edf24b9c8801c8c"
    :cond_ret
    return-object p1
.end method

.method public static restoreKey(Ljava/lang/String;Lgtu;)Lgtu;
    .locals 2
    if-eqz p0, :cond_ret
    const-string v0, "/restore/"
    invoke-virtual {p0, v0}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v0
    if-eqz v0, :cond_ret
    sget-object p1, Lhml;->a:Lgtu;
    :cond_ret
    return-object p1
.end method

.method public static incomingKey(Ljava/lang/String;Lgtu;)Lgtu;
    .locals 2
    if-eqz p0, :cond_ret
    const-string v0, "/restore/"
    invoke-virtual {p0, v0}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v0
    if-eqz v0, :cond_ret
    sget-object p1, Lhml;->b:Lgtu;
    :cond_ret
    return-object p1
.end method
