.class public final Lpwcn/DevErrorGuard;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static intercept(Ljava/lang/Throwable;)Z
    .locals 2
    :loop
    if-nez p0, :cond_0
    goto :false
    :cond_0
    instance-of v0, p0, Lrzu;
    if-eqz v0, :cond_1
    check-cast p0, Lrzu;
    invoke-virtual {p0}, Lrzu;->a()I
    move-result v0
    const/16 v1, 0xa
    if-ne v0, v1, :cond_1
    const-string v0, "PWCN"
    const-string v1, "Intercepted DEVELOPER_ERROR (status 10) in failure handler"
    invoke-static {v0, v1}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;)I
    const/4 v0, 0x1
    return v0
    :cond_1
    invoke-virtual {p0}, Ljava/lang/Throwable;->getCause()Ljava/lang/Throwable;
    move-result-object p0
    goto :loop
    :false
    const/4 v0, 0x0
    return v0
.end method
