.class public final Lpwcn/MigrationUtil;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static hasMigratingConfig(Ljava/util/List;)Z
    .locals 3
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object p0
    :loop
    invoke-interface {p0}, Ljava/util/Iterator;->hasNext()Z
    move-result v0
    if-eqz v0, :loop_end
    invoke-interface {p0}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Lgnx;
    iget-boolean v1, v0, Lgnx;->m:Z
    if-eqz v1, :loop
    const/4 v0, 0x1
    return v0
    :loop_end
    const/4 v0, 0x0
    return v0
.end method
