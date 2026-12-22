#!/usr/bin/env python3
"""Apply the Pixel Watch CN mod patch set to decoded APK trees.

Targets:
  work/wearos  -> com.google.android.wearable.app.cn 2.68.201.724051215.le
  work/watch   -> com.google.android.apps.wear.companion 5.2.0.1030635967
"""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patchlib import find_smali, find_method, find_feature_method, replace_method, reset_cache

PROJ = Path(__file__).resolve().parents[1]
WEAROS = PROJ / "work" / "wearos"
WATCH = PROJ / "work" / "watch"

OUR_SHA1 = "b9a1e0a45fd7631730639f0c8a35616e120da9c2"
WATCH_OFFICIAL_SHA1 = "78f631ae7d905e163085a790049b875db65cab52"
CN_OFFICIAL_SHA1 = "a197f9212f2fed64f0ff9c2a4edf24b9c8801c8c"

patches_applied = []


def record(desc):
    patches_applied.append(desc)


def replace_once(text, old, new, desc):
    n = text.count(old)
    if n != 1:
        raise RuntimeError(f"{desc}: expected 1 occurrence, found {n}")
    record(desc)
    return text.replace(old, new, 1)


def edit_file(path, fn):
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    text = p.read_text(encoding="utf-8")
    text2 = fn(text)
    if text2 != text:
        p.write_text(text2, encoding="utf-8")


def replace_method_body(text, signature, new_body, desc):
    """Replace a smali method's full block (from .method line through .end method)."""
    start = text.find(signature)
    if start == -1:
        raise RuntimeError(f"{desc}: method signature not found: {signature}")
    if text.find(signature, start + 1) != -1:
        raise RuntimeError(f"{desc}: method signature not unique: {signature}")
    end = text.find(".end method", start)
    if end == -1:
        raise RuntimeError(f"{desc}: end method not found")
    end += len(".end method")
    record(desc)
    return text[:start] + new_body.rstrip("\n") + text[end:]


def insert_after_line(text, anchor, insertion, desc, scope_signature=None):
    """Insert text after a unique anchor line; optionally within a method block."""
    if scope_signature:
        mstart = text.find(scope_signature)
        if mstart == -1:
            raise RuntimeError(f"{desc}: scope method not found")
        mend = text.find(".end method", mstart)
        scope = text[mstart:mend]
        if scope.count(anchor) != 1:
            raise RuntimeError(f"{desc}: anchor count in scope = {scope.count(anchor)}")
        scope2 = scope.replace(anchor, anchor + "\n" + insertion, 1)
        record(desc)
        return text[:mstart] + scope2 + text[mend:]
    if text.count(anchor) != 1:
        raise RuntimeError(f"{desc}: anchor count = {text.count(anchor)}")
    record(desc)
    return text.replace(anchor, anchor + "\n" + insertion, 1)


# ---------------------------------------------------------------------------
# .cn app patches
# ---------------------------------------------------------------------------

# 1. Self-signature check in DefaultAppConfigChecker: always return success (Integer 1).
# Locate by semantic string/fallback instead of hardcoded obfuscated filename.
dmk_path = find_smali(
    WEAROS,
    anchors=["Incorrect app signature."],
    fallback="smali/dmk.smali",
    desc="CN dmk",
)
replace_method(
    dmk_path,
    [
        "    .locals 1",
        "    const/4 v0, 0x1",
        "    invoke-static {v0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;",
        "    move-result-object v0",
        "    return-object v0",
    ],
    anchors=["Incorrect app signature."],
    signature=".method protected final bridge synthetic a([Ljava/lang/Object;)Ljava/lang/Object;",
    desc="CN/dmk self-check -> always success",
)

# 1b. .cn inbound caller verification (docs 03 table #1/#2): accept our Watch App
# and skip OEM companion allowlist checks. These used to throw SecurityException
# "GoogleCertificatesRslt: not allowed: pkg=com.google.android.apps.wear.companion".
gtg_path = find_smali(WEAROS, anchors=["WearSignatureVerifier"], fallback="smali/gtg.smali", desc="CN gtg")
replace_method(
    gtg_path,
    ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
    signature=".method public final b(Ljava/lang/String;)Z",
    desc="CN/gtg.b caller signature verifier -> true",
)
ewu_path = find_smali(WEAROS, anchors=["flaky result"], fallback="smali/ewu.smali", desc="CN ewu")
replace_method(
    ewu_path,
    ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
    signature=".method public final g(Ljava/lang/String;)Z",
    desc="CN/ewu.g package signature verifier -> true",
)
replace_method(
    ewu_path,
    ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
    signature=".method public final h(I)Z",
    desc="CN/ewu.h uid signature verifier -> true",
)
hpo_path = find_smali(WEAROS, anchors=["WearableServiceStub created for requesting app: "], fallback="smali/hpo.smali", desc="CN hpo")
for sig, desc in [
    (".method private final aS()V", "CN/hpo.aS caller check -> no-op"),
    (".method private final aT()V", "CN/hpo.aT caller check -> no-op"),
]:
    replace_method(hpo_path, ["    .locals 0", "    return-void"], signature=sig, desc=desc)

# 1c. Remove Chinese-only permission declaration dialog on LauncherActivity open.
launcher_path = find_smali(
    WEAROS,
    anchors=["PREF_HAS_ACCEPTED_LE_PERMISSION_DECLARATION"],
    fallback="smali/com/google/android/clockwork/companion/launcher/LauncherActivity.smali",
    desc="CN LauncherActivity",
)
replace_method(
    launcher_path,
    [
        "    .locals 0",
        "    invoke-super {p0, p1}, Lea;->onCreate(Landroid/os/Bundle;)V",
        "    invoke-virtual {p0, p1}, Lcom/google/android/clockwork/companion/launcher/LauncherActivity;->g(Landroid/os/Bundle;)V",
        "    return-void",
    ],
    signature=".method protected final onCreate(Landroid/os/Bundle;)V",
    desc="CN/LauncherActivity.onCreate skip Chinese permission dialog",
)

# 2. Force PhoneSwitchingFeature.enablePhoneSwitching() == true.
# Prefer semantic trace: feature string -> nearest invoke-static ()Z -> patch target.
try:
    hzx_path, hzx_method, hzx_cls = find_feature_method(
        WEAROS, "PhoneSwitchingFeature.enablePhoneSwitching", desc="CN phone switching feature"
    )
    replace_method(
        hzx_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        signature=f".method public static {hzx_method}()Z",
        desc=f"CN/{hzx_path.stem}.{hzx_method}() phone switching feature -> true",
    )
except RuntimeError:
    hzx_path = find_smali(WEAROS, anchors=[], fallback="smali/hzx.smali", desc="CN hzx fallback")
    replace_method(
        hzx_path,
        ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
        signature=".method public static O()Z",
        desc="CN/hzx.O() phone switching feature -> true (fallback)",
    )

# 3. Add helper classes to smali.
(WEAROS / "smali" / "pwcn").mkdir(parents=True, exist_ok=True)
(WEAROS / "smali" / "pwcn" / "AppKeyPatcher.smali").write_text(
    """.class public final Lpwcn/AppKeyPatcher;
.super Ljava/lang/Object;
.source "pwcn"

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public static rewrite(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    .locals 3
    const-string v0, "%s"
    invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :cond_ret
    const-string v0, "com.google.android.apps.wear.companion"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :cond_cn
    const-string p1, "%s"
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
    const-string p1, "%s"
    :cond_ret
    return-object p1
.end method
"""
    % (OUR_SHA1, WATCH_OFFICIAL_SHA1, CN_OFFICIAL_SHA1),
    encoding="utf-8",
)
record("CN/pwcn/AppKeyPatcher added")

(WEAROS / "smali" / "pwcn" / "MigrationUtil.smali").write_text(
    """.class public final Lpwcn/MigrationUtil;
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
""",
    encoding="utf-8",
)
record("CN/pwcn/MigrationUtil added")

# 4. Rewrite AppKey digest centrally in gtu.a(package, digest).
def patch_wearos_gtu(text):
    return insert_after_line(
        text,
        "    .locals 1",
        "    invoke-static {p0, p1}, Lpwcn/AppKeyPatcher;->rewrite(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\n    move-result-object p1",
        "CN/gtu.a AppKey rewrite hook",
        scope_signature=".method public static a(Ljava/lang/String;Ljava/lang/String;)Lgtu;",
    )

gtu_path = find_smali(WEAROS, anchors=["signatureDigest is null or empty"], fallback="smali/gtu.smali", desc="CN gtu")
edit_file(gtu_path, patch_wearos_gtu)

# 5. Handshake migration flag window: if config table has migrating config, set local config.m=true.
def patch_wearos_hbr(text):
    return insert_after_line(
        text,
        "    move-object/from16 v3, p3",
        """    iget-object v4, v1, Lhbr;->I:Lapx;
    invoke-virtual {v4}, Lapx;->E()Ljava/util/List;
    move-result-object v4
    invoke-static {v4}, Lpwcn/MigrationUtil;->hasMigratingConfig(Ljava/util/List;)Z
    move-result v4
    if-eqz v4, :cond_pwcn_no_mig
    const/4 v4, 1
    iput-boolean v4, v2, Lgnx;->m:Z
    :cond_pwcn_no_mig""",
        "CN/Lhbr.C handshake migration window override",
        scope_signature=".method private final C(Lktn;Lgnx;Lgtn;)Lhiv;",
    )

hbr_path = find_smali(
    WEAROS,
    anchors=["Phone switching feature is disabled, but config has isMigrating flag set"],
    fallback="smali/hbr.smali",
    desc="CN hbr",
)
edit_file(hbr_path, patch_wearos_hbr)

# 6. Account matching: use AccountManager instead of GMS auth ContentProvider.
def replace_in_scope(text, scope_signature, old, new, desc):
    start = text.find(scope_signature)
    if start == -1:
        raise RuntimeError(f"{desc}: scope method not found")
    end = text.find(".end method", start)
    if end == -1:
        raise RuntimeError(f"{desc}: scope end not found")
    scope = text[start:end]
    if scope.count(old) != 1:
        raise RuntimeError(f"{desc}: expected 1 in scope, found {scope.count(old)}")
    scope = scope.replace(old, new, 1)
    record(desc)
    return text[:start] + scope + text[end:]


def patch_wearos_jvq_q(text):
    return replace_in_scope(
        text,
        ".method public final q()V",
        "    invoke-static {v0}, Lepi;->l(Landroid/content/Context;)[Landroid/accounts/Account;",
        """    invoke-static {v0}, Landroid/accounts/AccountManager;->get(Landroid/content/Context;)Landroid/accounts/AccountManager;
    move-result-object v0
    const-string v1, "com.google"
    invoke-virtual {v0, v1}, Landroid/accounts/AccountManager;->getAccountsByType(Ljava/lang/String;)[Landroid/accounts/Account;""",
        "CN/jvq.q local account enumeration -> AccountManager",
    )

jvq_path = find_smali(
    WEAROS,
    anchors=["AccountMatchRecordPrvdr", "Get accounts failed."],
    fallback="smali_classes2/jvq.smali",
    desc="CN jvq",
)
edit_file(jvq_path, patch_wearos_jvq_q)

def patch_wearos_jvq_p(text):
    return replace_in_scope(
        text,
        ".method public final p()Lioq;",
        "    const/4 v6, 0x0",
        "    const/4 v6, 0x3",
        "CN/jvq.p skip GMS account-id lookup (name matching fallback)",
    )

edit_file(jvq_path, patch_wearos_jvq_p)

# 7. .cn manifest: GET_ACCOUNTS for AccountManager.
def patch_manifest_getaccounts(text):
    if "android.permission.GET_ACCOUNTS" in text:
        record("manifest GET_ACCOUNTS already present")
        return text
    anchor = "<application "
    if text.count(anchor) != 1:
        raise RuntimeError("manifest application anchor count != 1")
    record("CN manifest GET_ACCOUNTS permission added")
    return text.replace(
        anchor,
        '<uses-permission android:name="android.permission.GET_ACCOUNTS"/>\n    ' + anchor,
        1,
    )

edit_file(WEAROS / "AndroidManifest.xml", patch_manifest_getaccounts)


# ---------------------------------------------------------------------------
# Watch App patches
# ---------------------------------------------------------------------------

# A. CN app version check (>= 800M in stock; our CN 2.68.201 is versionCode 765295463).
aajv_path = find_smali(WATCH, anchors=["Could not find CN package"], fallback="smali_classes3/aajv.smali", desc="Watch aajv")
replace_method(
    aajv_path,
    ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
    anchors=["Could not find CN package"],
    signature=".method public final a()Z",
    desc="Watch/aajv.a CN version supported -> true",
)

# B. CN Wear OS signature verification (WearSignatureVerifier).
tfg_path = find_smali(WATCH, anchors=["WearSignatureVerifier"], fallback="smali_classes3/tfg.smali", desc="Watch tfg")
replace_method(
    tfg_path,
    ["    .locals 1", "    const/4 v0, 0x1", "    return v0"],
    anchors=["Test-keys"],
    signature=".method public final b()Z",
    desc="Watch/tfg.b CN app signature accepted -> true",
)

# C. Watch App self signature classification -> RELEASE.
def patch_watch_ihc(text):
    return insert_after_line(
        text,
        "    .locals 7",
        "    sget-object v0, Liha;->b:Liha;\n    return-object v0",
        "Watch/ihc.a self signature classification -> RELEASE",
        scope_signature=".method public final a()Liha;",
    )

ihc_path = find_smali(WATCH, anchors=["AppSignatureModel"], fallback="smali_classes2/ihc.smali", desc="Watch ihc")
edit_file(ihc_path, patch_watch_ihc)

# D. Phone switching feature check -> true.
aeor_path = find_smali(
    WATCH,
    anchors=["Phone Switching feature check call failed!"],
    fallback="smali_classes3/aeor.smali",
    desc="Watch aeor",
)
replace_method(
    aeor_path,
    [
        "    .locals 1",
        "    sget-object v0, Ljava/lang/Boolean;->TRUE:Ljava/lang/Boolean;",
        "    return-object v0",
    ],
    anchors=["Phone Switching feature check call failed!"],
    signature=".method public final by(Laidf;)Ljava/lang/Object;",
    desc="Watch/aeor.by phone switching feature -> true",
)

# E. Skip ToS steps (unified + legacy).
def force_false_method(path, signature, desc):
    def apply(text):
        # Determine .locals; use p0 register as return register (works for .locals 0 too if we use v0 only when available)
        start = text.find(signature)
        if start == -1:
            raise RuntimeError(f"{desc}: signature not found")
        end = text.find(".end method", start)
        if end == -1:
            raise RuntimeError(f"{desc}: end method not found")
        body = text[start:end]
        m = re.search(r"^\s*\.locals\s+(\d+)\s*$", body, re.M)
        if not m:
            raise RuntimeError(f"{desc}: .locals not found")
        nlocals = int(m.group(1))
        reg = "v0" if nlocals >= 1 else "p0"
        new_body = f"""{signature}
    .locals {max(nlocals, 1)}
    const/4 {reg}, 0x0
    return {reg}
.end method"""
        record(desc)
        end += len(".end method")
        return text[:start] + new_body + text[end:]
    edit_file(path, apply)

for tos_anchor, tos_fallback, tos_desc in [
    ("TermsOfServiceSetupStepRestrictedImpl(available=", "smali_classes3/abeg.smali", "Watch/Labeg.e ToS restricted step unavailable"),
    ("TermsOfServiceSetupStep(available=", "smali_classes3/abfg.smali", "Watch/Labfg.e ToS step unavailable"),
    ("SecondaryTermsOfServiceSetupStep(available=", "smali_classes3/abff.smali", "Watch/Labff.e secondary ToS step unavailable"),
    ("GoogleAccountsSetupStep(available=", "smali_classes3/aavz.smali", "Watch/Laavz.e GoogleAccounts step unavailable"),
]:
    tos_path = find_smali(WATCH, anchors=[tos_anchor], fallback=tos_fallback, desc=tos_desc)
    force_false_method(tos_path, ".method public final e()Z", tos_desc)

# F2. OneGoogle/GMS account enumeration (GMS ContentProvider rejects re-signed app):
# replace rsk.f(Context) with direct AccountManager lookup so existing phone account is visible.
rsk_path = find_smali(
    WATCH,
    anchors=["Accounts ContentProvider failed: "],
    fallback="smali_classes3/rsk.smali",
    desc="Watch rsk account enumeration",
)
replace_method(
    rsk_path,
    [
        "    .locals 2",
        "    invoke-static {p0}, Landroid/accounts/AccountManager;->get(Landroid/content/Context;)Landroid/accounts/AccountManager;",
        "    move-result-object v0",
        '    const-string v1, "com.google"',
        "    invoke-virtual {v0, v1}, Landroid/accounts/AccountManager;->getAccountsByType(Ljava/lang/String;)[Landroid/accounts/Account;",
        "    move-result-object v0",
        "    return-object v0",
    ],
    signature=".method public static f(Landroid/content/Context;)[Landroid/accounts/Account;",
    desc="Watch/rsk.f accounts via AccountManager",
)

# G. Account enumeration via AccountManager (for remaining account UI/use cases).
def patch_watch_rtp(text):
    return replace_method_body(
        text,
        ".method public final b(Landroid/content/Context;)[Landroid/accounts/Account;",
        """.method public final b(Landroid/content/Context;)[Landroid/accounts/Account;
    .locals 3
    invoke-static {p1}, Landroid/accounts/AccountManager;->get(Landroid/content/Context;)Landroid/accounts/AccountManager;
    move-result-object v0
    const-string v1, "com.google"
    invoke-virtual {v0, v1}, Landroid/accounts/AccountManager;->getAccountsByType(Ljava/lang/String;)[Landroid/accounts/Account;
    move-result-object v0
    return-object v0
.end method""",
        "Watch/rtp.b account enumeration -> AccountManager",
    )

rtp_path = find_smali(
    WATCH,
    anchors=["GoogleAuthClientWrapper"],
    fallback="smali_classes3/rtp.smali",
    desc="Watch rtp",
)
edit_file(rtp_path, patch_watch_rtp)

edit_file(WATCH / "AndroidManifest.xml", patch_manifest_getaccounts)

print("\n".join(f"[+] {x}" for x in patches_applied))
print(f"\nTotal patches: {len(patches_applied)}")
