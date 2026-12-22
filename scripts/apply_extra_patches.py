#!/usr/bin/env python3
"""Additional patches (run after apply_patches.py):
  - .cn: empty connection-config bootstrap on first getConfigs query (executor thread).
  - Watch App: swallow DEVELOPER_ERROR (ApiException status 10) in OneGoogle failure mapper.
  - Watch App: Play Integrity PIA token request -> fake success token (no Play Store call).
    NOTE: moved classes go to smali_classes5 because original classes3.dex uses
    method_ids_size=65535 and classes2 is also at the 65536 limit.
"""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patchlib import find_smali, find_method, replace_method, move_to_dex

PROJ = Path(__file__).resolve().parents[1]
WEAROS = PROJ / "work" / "wearos"
WATCH = PROJ / "work" / "watch"

# --- .cn: ConfigBootstrap helper ---
(WEAROS / "smali" / "pwcn").mkdir(parents=True, exist_ok=True)
(WEAROS / "smali" / "pwcn" / "ConfigBootstrap.smali").write_text(
    """.class public final Lpwcn/ConfigBootstrap;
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
""",
    encoding="utf-8",
)

hot = find_smali(WEAROS, anchors=["getConfigs: exception during processing"], fallback="smali/hot.smali", desc="CN hot")
s = hot.read_text()
if "ConfigBootstrap" not in s:
    start, end, sig = find_method(
        s,
        anchors=["getConfigs: exception during processing"],
        signature=".method public final a()V",
        desc="CN hot.a",
    )
    block = s[start:end]
    m = re.search(r"(?m)^[ \t]*\.locals[ \t]+\d+[ \t]*$", block)
    assert m, "hot.a .locals not found"
    pos = start + m.end()
    insertion = "\n\n    iget-object v0, p0, Lhot;->e:Lhpo;\n    invoke-static {v0}, Lpwcn/ConfigBootstrap;->ensureConfig(Lhpo;)V"
    hot.write_text(s[:pos] + insertion + s[pos:], encoding="utf-8")
    print(f"[+] CN/hot.a ConfigBootstrap hook ({hot.name})")

# --- Watch App: move tyz to classes5 (classes3 method_ids already 65535), add helper + hook ---
try:
    tyz_path = find_smali(
        WATCH,
        anchors=["$cid:I", "Laeay;", "Laecj;"],
        fallback="smali_classes5/tyz.smali",
        desc="Watch tyz",
    )
except RuntimeError:
    for fb in ("smali_classes3/tyz.smali", "smali_classes5/tyz.smali"):
        cand = WATCH / fb
        if cand.exists():
            tyz_path = cand
            break
    else:
        raise
tyz_c5 = move_to_dex(tyz_path, WATCH, "smali_classes5", desc="Watch tyz")

old_helper = WATCH / "smali_classes3" / "pwcn" / "DevErrorGuard.smali"
if old_helper.exists():
    old_helper.unlink()

(WATCH / "smali_classes5" / "pwcn").mkdir(parents=True, exist_ok=True)
(WATCH / "smali_classes5" / "pwcn" / "DevErrorGuard.smali").write_text(
    """.class public final Lpwcn/DevErrorGuard;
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
""",
    encoding="utf-8",
)

s = tyz_c5.read_text()
if "DevErrorGuard" not in s:
    old = """.method public final a(Ljava/lang/Object;)Laecj;
    .locals 2

    .line 1
    iget p0, p0, Ltyz;->$cid:I"""
    new = """.method public final a(Ljava/lang/Object;)Laecj;
    .locals 2

    instance-of v0, p1, Ljava/lang/Throwable;
    if-eqz v0, :cond_pwcn_dev_guard
    check-cast p1, Ljava/lang/Throwable;
    invoke-static {p1}, Lpwcn/DevErrorGuard;->intercept(Ljava/lang/Throwable;)Z
    move-result v0
    if-eqz v0, :cond_pwcn_dev_guard
    sget-object v0, Laecf;->a:Laecj;
    return-object v0
    :cond_pwcn_dev_guard

    .line 1
    iget p0, p0, Ltyz;->$cid:I"""
    assert old in s, "tyz.a anchor not found"
    s = s.replace(old, new, 1)
    tyz_c5.write_text(s, encoding="utf-8")

# --- Watch App: Play Integrity PIA token request -> fake success token ---
kjd_src = find_smali(
    WATCH,
    anchors=["PIALocalDataSource"],
    fallback="smali_classes2/kjd.smali",
    desc="Watch kjd PIA",
)
kjd_path = move_to_dex(kjd_src, WATCH, "smali_classes5", desc="Watch kjd PIA")
kjd_text = kjd_path.read_text(encoding="utf-8")
if "pwcn-integrity-bypass" not in kjd_text:
    replace_method(
        kjd_path,
        [
            "    .locals 1",
            '    const-string p1, "pwcn-integrity-bypass"',
            "    return-object p1",
        ],
        anchors=["Request Integrity token failed with error: "],
        signature=".method public final a(Ljava/lang/String;Laidf;)Ljava/lang/Object;",
        desc="Watch/kjd.a Play Integrity bypass -> fake success token",
    )


# --- .cn: allow .cn own UID in WearableLS listener callbacks (gtg.c -> true) ---
gtg_path = find_smali(WEAROS, anchors=["WearSignatureVerifier"], fallback="smali/gtg.smali", desc="CN gtg")
gtg_text = gtg_path.read_text(encoding="utf-8")
if "CN/gtg.c" not in gtg_text:
    replace_method(
        gtg_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        signature=".method public final c()Z",
        desc="CN/gtg.c cn-mode signature check -> true",
    )

# --- .cn/.watch: force DataItemSyncEnabled=true on every ConnectionConfiguration ---
def force_bool_field(path, old_line, new_line, marker, desc):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if marker in text:
        return
    if text.count(old_line) != 1:
        raise RuntimeError(f"{desc}: expected 1 occurrence of {old_line!r}, found {text.count(old_line)}")
    p.write_text(text.replace(old_line, new_line, 1), encoding="utf-8")
    print(f"[+] {desc} ({p.name})")

# .cn internal config
force_bool_field(
    WEAROS / "smali" / "gnx.smali",
    "    iput-boolean p14, p0, Lgnx;->n:Z",
    "    const/4 p14, 0x1\n    iput-boolean p14, p0, Lgnx;->n:Z",
    "PWCN_FORCE_DATAITEM_SYNC",
    "CN/gnx.<init> DataItemSyncEnabled -> true",
)
# .cn parcelable config
force_bool_field(
    WEAROS / "smali" / "com" / "google" / "android" / "gms" / "wearable" / "ConnectionConfiguration.smali",
    "    iput-boolean p14, p0, Lcom/google/android/gms/wearable/ConnectionConfiguration;->n:Z",
    "    const/4 p14, 0x1\n    iput-boolean p14, p0, Lcom/google/android/gms/wearable/ConnectionConfiguration;->n:Z",
    "PWCN_FORCE_DATAITEM_SYNC",
    "CN/ConnectionConfiguration.<init> DataItemSyncEnabled -> true",
)

# Watch App parcelable config
force_bool_field(
    WATCH / "smali_classes3" / "com" / "google" / "android" / "gms" / "wearable" / "ConnectionConfiguration.smali",
    "    iput-boolean p14, p0, Lcom/google/android/gms/wearable/ConnectionConfiguration;->n:Z",
    "    const/4 p14, 0x1\n    iput-boolean p14, p0, Lcom/google/android/gms/wearable/ConnectionConfiguration;->n:Z",
    "PWCN_FORCE_DATAITEM_SYNC",
    "Watch/ConnectionConfiguration.<init> DataItemSyncEnabled -> true",
)

# Watch App builder swi.c(boolean) -> always true
swi_path = WATCH / "smali_classes3" / "swi.smali"
swi_text = swi_path.read_text(encoding="utf-8")
if "PWCN_FORCE_DATAITEM_SYNC" not in swi_text:
    replace_method(
        swi_path,
        [
            "    .locals 2",
            "    const/4 p1, 0x1",
            "    iput-boolean p1, p0, Lswi;->q:Z",
            "    iget-short v0, p0, Lswi;->l:S",
            "    or-int/lit16 v0, v0, 0x80",
            "    int-to-short v0, v0",
            "    iput-short v0, p0, Lswi;->l:S",
            "    return-void",
        ],
        signature=".method public final c(Z)V",
        desc="Watch/swi.c DataItemSyncEnabled -> true",
    )
    swi_path.write_text(swi_path.read_text(encoding="utf-8").replace(".method public final c(Z)V", ".method public final c(Z)V\n    # PWCN_FORCE_DATAITEM_SYNC", 1), encoding="utf-8")

# --- Watch App: full setup flow + fake Google account transfer + restore ---
# Keep aajv.b() true for the normal app UI (CN app mode / home screen), and force
# only the setup-flow builder (aaua) to select the global full step list.
aajv_path = find_smali(WATCH, anchors=["Could not find CN package"], fallback="smali_classes3/aajv.smali", desc="Watch aajv")
aajv_text = aajv_path.read_text(encoding="utf-8")
if "PWCN_KEEP_CN_APP_MODE" not in aajv_text:
    replace_method(
        aajv_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        anchors=["isGooglePlayServicesAvailable: "],
        signature=".method public final b()Z",
        desc="Watch/aajv.b CN/GMS-feature gate -> true (keep CN app mode)",
    )
    aajv_path.write_text(aajv_path.read_text(encoding="utf-8").replace(".method public final b()Z", ".method public final b()Z\n    # PWCN_KEEP_CN_APP_MODE", 1), encoding="utf-8")

# Force setup flow builder aaua to use global full flow (aauq.a, includes GOOGLE_ACCOUNTS + RESTORE).
aaua_src = find_smali(WATCH, anchors=["Missing connection params for tethered case."], fallback="smali_classes3/aaua.smali", desc="Watch aaua")
aaua_path = move_to_dex(aaua_src, WATCH, "smali_classes5", desc="Watch aaua")
aaua_text = aaua_path.read_text(encoding="utf-8")
if "Lpwcn/FlowPolicy" not in aaua_text:
    needle = "invoke-interface {v4}, Laaju;->b()Z"
    n = aaua_text.count(needle)
    if n != 3:
        raise RuntimeError(f"Watch/aaua: expected 3 Laaju.b calls, found {n}")
    aaua_text = aaua_text.replace(needle, "invoke-static {}, Lpwcn/FlowPolicy;->useGlobalFlow()Z")
    aaua_path.write_text(aaua_text, encoding="utf-8")
    print(f"[+] Watch/aaua setup flow -> global full flow ({aaua_path.name})")

(helper_dir := (WATCH / "smali_classes5" / "pwcn")).mkdir(parents=True, exist_ok=True)
(helper_dir / "FlowPolicy.smali").write_text(
    """.class public final Lpwcn/FlowPolicy;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static useGlobalFlow()Z
    .locals 1
    const/4 v0, 0x0
    return v0
.end method
""",
    encoding="utf-8",
)

# GoogleAccountsSetupStep must be available, otherwise accountsTransferred stays empty and restore is skipped.
aavz_src = find_smali(WATCH, anchors=["GoogleAccountsSetupStep(available="], fallback="smali_classes3/aavz.smali", desc="Watch aavz")
aavz_path = move_to_dex(aavz_src, WATCH, "smali_classes5", desc="Watch aavz")
aavz_text = aavz_path.read_text(encoding="utf-8")
if "PWCN_ACCOUNT_BYPASS" not in aavz_text:
    replace_method(
        aavz_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        signature=".method public final e()Z",
        desc="Watch/aavz.e GoogleAccounts step -> available",
    )
    # Fake successful account transfer: no GMS SmartDevice DirectTransfer (rejected for re-signed app).
    replace_method(
        aavz_path,
        [
            "    .locals 1",
            "    invoke-static {p0, p1}, Lpwcn/AccountTransferBypass;->complete(Laavz;Labdw;)V",
            "    return-void",
        ],
        signature=".method public final o(Labdw;)V",
        desc="Watch/aavz.o fake account transfer completion",
    )
    aavz_path.write_text(aavz_path.read_text(encoding="utf-8").replace(".method public final o(Labdw;)V", ".method public final o(Labdw;)V\n    # PWCN_ACCOUNT_BYPASS", 1), encoding="utf-8")

# Helper in roomy smali_classes5.
helper_dir = WATCH / "smali_classes5" / "pwcn"
helper_dir.mkdir(parents=True, exist_ok=True)
(helper_dir / "AccountTransferBypass.smali").write_text(
    """.class public final Lpwcn/AccountTransferBypass;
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
""",
    encoding="utf-8",
)
# --- .cn: report getRestoreSupported=true (Phenotype flag RestoreFeature__support_restore_on_watch is off) ---
kjy_path = WEAROS / "smali_classes2" / "kjy.smali"
kjy_text = kjy_path.read_text(encoding="utf-8")
if "PWCN_RESTORE_SUPPORTED" not in kjy_text:
    replace_method(
        kjy_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        signature=".method public static b()Z",
        desc="CN/kjy.b getRestoreSupported -> true",
    )
    kjy_path.write_text(kjy_path.read_text(encoding="utf-8").replace(".method public static b()Z", ".method public static b()Z\n    # PWCN_RESTORE_SUPPORTED", 1), encoding="utf-8")

# --- Watch App: bypass GoogleAuthUtil.requestGoogleAccountsAccess returning NEED_PERMISSION ---
rsi_path = find_smali(
    WATCH,
    anchors=["requestGoogleAccountsAccess"],
    fallback="smali_classes3/rsi.smali",
    desc="Watch rsi requestGoogleAccountsAccess",
)
rsi_text = rsi_path.read_text(encoding="utf-8")
if "PWCN_ACCOUNT_ACCESS_BYPASS" not in rsi_text:
    replace_method(
        rsi_path,
        [
            "    .locals 1",
            "    sget-object v0, Ljava/lang/Boolean;->TRUE:Ljava/lang/Boolean;",
            "    return-object v0",
        ],
        anchors=["requestGoogleAccountsAccess"],
        signature=".method public final bridge synthetic a(Landroid/os/IBinder;)Ljava/lang/Object;",
        desc="Watch/rsi.a requestGoogleAccountsAccess -> true",
    )
    rsi_path.write_text(rsi_path.read_text(encoding="utf-8").replace(".method public final bridge synthetic a(Landroid/os/IBinder;)Ljava/lang/Object;", ".method public final bridge synthetic a(Landroid/os/IBinder;)Ljava/lang/Object;\n    # PWCN_ACCOUNT_ACCESS_BYPASS", 1), encoding="utf-8")

# --- .cn: redirect LauncherActivity to Pixel Watch App (do not start CN setup wizard) ---
launcher_path = find_smali(
    WEAROS,
    anchors=[".class public Lcom/google/android/clockwork/companion/launcher/LauncherActivity;"],
    fallback="smali/com/google/android/clockwork/companion/launcher/LauncherActivity.smali",
    desc="CN LauncherActivity",
)
replace_method(
    launcher_path,
    [
        "    .locals 3",
        "    invoke-super {p0, p1}, Lea;->onCreate(Landroid/os/Bundle;)V",
        "    new-instance v0, Landroid/content/Intent;",
        "    invoke-direct {v0}, Landroid/content/Intent;-><init>()V",
        "    new-instance v1, Landroid/content/ComponentName;",
        '    const-string v2, "com.google.android.apps.wear.companion"',
        '    const-string p1, "com.google.android.apps.wear.companion.core.application.RootActivity"',
        "    invoke-direct {v1, v2, p1}, Landroid/content/ComponentName;-><init>(Ljava/lang/String;Ljava/lang/String;)V",
        "    invoke-virtual {v0, v1}, Landroid/content/Intent;->setComponent(Landroid/content/ComponentName;)Landroid/content/Intent;",
        "    invoke-virtual {p0, v0}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V",
        "    invoke-virtual {p0}, Landroid/app/Activity;->finish()V",
        "    return-void",
    ],
    signature=".method protected final onCreate(Landroid/os/Bundle;)V",
    desc="CN/LauncherActivity.onCreate redirect to Pixel Watch App",
)

print("extra patches applied (restore/dataitem extension)")

