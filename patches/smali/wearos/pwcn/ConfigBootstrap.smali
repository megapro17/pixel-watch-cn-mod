.class public final Lpwcn/ConfigBootstrap;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static ensureConfig(Lhpo;)V
    .locals 9
    if-nez p0, :cond_0
    return-void
    :cond_0
    iget-object v0, p0, Lhpo;->j:Lhfv;
    if-nez v0, :cond_1
    return-void
    :cond_1
    iget-object v1, v0, Lhfv;->o:Lapx;
    invoke-virtual {v1}, Lapx;->E()Ljava/util/List;
    move-result-object v2
    invoke-interface {v2}, Ljava/util/List;->isEmpty()Z
    move-result v2
    if-nez v2, :cond_2
    return-void
    :cond_2
    iget-object v2, v0, Lhfv;->a:Landroid/content/Context;
    const-string v3, "bluetooth"
    invoke-virtual {v2, v3}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Landroid/bluetooth/BluetoothManager;
    if-nez v2, :cond_3
    return-void
    :cond_3
    invoke-virtual {v2}, Landroid/bluetooth/BluetoothManager;->getAdapter()Landroid/bluetooth/BluetoothAdapter;
    move-result-object v2
    if-nez v2, :cond_4
    return-void
    :cond_4
    :try_start_0
    invoke-virtual {v2}, Landroid/bluetooth/BluetoothAdapter;->getBondedDevices()Ljava/util/Set;
    move-result-object v2
    :try_end_0
    .catch Ljava/lang/SecurityException; {:try_start_0 .. :try_end_0} :catch_0
    if-nez v2, :cond_5
    return-void
    :cond_5
    invoke-interface {v2}, Ljava/util/Set;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :cond_ret
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Landroid/bluetooth/BluetoothDevice;
    if-nez v3, :cond_6
    goto :loop
    :cond_6
    invoke-virtual {v3}, Landroid/bluetooth/BluetoothDevice;->getAddress()Ljava/lang/String;
    move-result-object v4
    if-nez v4, :cond_7
    return-void
    :cond_7
    invoke-virtual {v3}, Landroid/bluetooth/BluetoothDevice;->getName()Ljava/lang/String;
    move-result-object v5
    if-nez v5, :cond_8
    move-object v5, v4
    :cond_8
    invoke-static {}, Lgnx;->a()Lgnw;
    move-result-object v6
    iput-object v5, v6, Lgnw;->a:Ljava/lang/String;
    iput-object v4, v6, Lgnw;->b:Ljava/lang/String;
    const/4 v7, 0x1
    invoke-virtual {v6, v7}, Lgnw;->i(I)V
    invoke-virtual {v6, v7}, Lgnw;->h(I)V
    invoke-virtual {v6, v7}, Lgnw;->c(Z)V
    iget-object v7, p0, Lhpo;->f:Lgtu;
    if-eqz v7, :cond_9
    iget-object v7, v7, Lgtu;->b:Ljava/lang/String;
    iput-object v7, v6, Lgnw;->j:Ljava/lang/String;
    :cond_9
    invoke-virtual {v6}, Lgnw;->a()Lgnx;
    move-result-object v6
    invoke-virtual {v1, v6}, Lapx;->F(Lgnx;)V
    invoke-virtual {v0, v6}, Lhfv;->c(Lgnx;)V
    return-void
    :catch_0
    return-void
    :cond_ret
    return-void
.end method
