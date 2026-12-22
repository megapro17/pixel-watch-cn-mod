.class public final Lpwcn/AccountTransferBypass;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static complete(Laavz;Labdw;)V
    .locals 5
    iget-object v0, p1, Labdw;->a:Landroid/accounts/Account;
    if-nez v0, :cond_account
    invoke-virtual {p0}, Laavz;->i()V
    return-void
    :cond_account
    iget-object v1, p0, Laavz;->b:Laaze;
    new-instance v2, Ljava/util/ArrayList;
    invoke-direct {v2}, Ljava/util/ArrayList;-><init>()V
    new-instance v3, Lxeu;
    invoke-direct {v3, v0}, Lxeu;-><init>(Landroid/accounts/Account;)V
    invoke-virtual {v2, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    const/4 v3, 0x1
    invoke-interface {v1, v3}, Laaze;->u(Z)V
    const/4 v3, 0x0
    invoke-interface {v1, v3}, Laaze;->U(Z)V
    invoke-interface {v1, v2}, Laaze;->v(Ljava/util/List;)V
    new-instance v1, Lxgi;
    sget-object v3, Lxet;->a:Lxet;
    const/4 v4, 0x1
    invoke-direct {v1, v3, v4, v2}, Lxgi;-><init>(Lxet;ILjava/util/List;)V
    new-instance v2, Laapq;
    invoke-direct {v2, v1}, Laapq;-><init>(Lxgi;)V
    invoke-virtual {p0, v2}, Laavz;->p(Laaby;)V
    return-void
.end method
