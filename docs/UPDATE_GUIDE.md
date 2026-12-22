# Как перенести патчи на новую версию APK

Цель: обновить мод под новый `com.google.android.wearable.app.cn` или
`com.google.android.apps.wear.companion`, не повторяя reverse-engineering с нуля.
Документ специально перечисляет **якоря** (строки, методы, маркеры), по которым
ищутся патчи в новых версиях, и порядок проверки.

## 0. Золотые правила

1. **Никогда не пересобирать ресурсы** (`aapt2 link`), только dex + бинарный
   `AndroidManifest.xml`; иначе Google resources ломаются.
2. **Сохранять тот же ключ подписи** — иначе обновление поверх не встанет и
   потеряются данные/аккаунт. Ключ/пароль хранятся вне репозитория и должны быть
   забэкаплены (менеджер паролей + 2 холодных носителя).
3. **После изменения ключа/сертификата** обновить `OUR_SHA1` в
   `scripts/apply_patches.py` и константу в `AppKeyPatcher.smali` (для этой
   сборки `b9a1e0a45fd7631730639f0c8a35616e120da9c2`).
4. **Проверять dex после каждой сборки:** magic `64 65 78 0a`; при ошибке smali
   apktool может оставить старый/битый dex.
5. **Не доверять именам классов** — R8 переименовывает их между версиями.
   Ориентироваться на строки/логи/структуру, описанные в `docs/PATCHES.md`.
6. **Проверять обе стороны:** изменения в `.cn` и Watch App должны быть
   согласованы (AppKey, flow, DataItemSyncEnabled, restore-пути).

## 1. Подготовка деревьев

```bash
# декодировать новые оригинальные APK
apktool d -f original/WearOS_China_<new>.apk -o work/wearos-new
apktool d -f original/GooglePixelWatch_<new>.apk -o work/watch-new
```

Рекомендуется держать `work/wearos`/`work/watch` как минимум с финальными
пропатченными деревьями, чтобы сравнивать diff при обновлении:

```bash
diff -ru work/wearos-old/smali work/wearos-new/smali | head
```

Для поиска по новому APK использовать jadx (декомпиляция в `jadx-out`) и/или
`grep -R` по smali. Команды поиска якорей:

```bash
grep -RIn 'нужная строка' work/wearos-new/smali* work/watch-new/smali* | head
# затем открыть класс в jadx / smali рядом
```

## 2. Карта поиска патчей (anchor cheat-sheet)

### 2.1 `.cn`

| Патч | Строка/лог-якорь | Что искать в новом дереве |
|---|---|---|
| self-signature always success | `a197f9212f2fed64f0ff9c2a4edf24b9c8801c8c` (официальный SHA1 `.cn`), `incompatible` | класс, сравнивающий digest со встроенным SHA1 и возвращающий `Integer`/success |
| caller signature `gtg.b` / `gtg.c` | `WearSignatureVerifier` | класс с методами `b(String)Z`, `c()Z`; вернуть true |
| Google cert check `ewu.g/h` | `GoogleCertificatesRslt`, `not allowed` | класс проверки подписи пакета/UID; методы `g(String)`, `h(int)` |
| `hpo.aS/aT` no-op | `OemCompanionVerifier`, `AllowListed OEM companion` | методы проверки вызывающего/OEM companion доступа в `hpo`/`hfv` |
| PhoneSwitchingFeature | `PhoneSwitchingFeature.enablePhoneSwitching` | ближайший `invoke-static ()Z`, вернуть true; fallback `hzx.O()Z` |
| AppKey rewrite | `signatureDigest is null or empty` | класс `gtu`, метод `(String,String)->AppKey`; подменить digest |
| `restoreKey` / `incomingKey` | `sendRequest: `, `MessageOptions`, `new-instance Lhnl`; входящие `:cond_2e` (`RPCs from node`) | хуки в `hpo.ay` и `hbg.e`; пути `/restore/` |
| migration window | `Phone switching feature is disabled, but config has isMigrating flag set` | `hbr.C(Lktn;Lgnx;Lgtn;)Lhiv;`, поле `m:Z` у config |
| skip AccountMatchingActivity UI | `loading_fragment`, `AccountMatchingActivity` | в `hbr` вызов `startActivity` после `hdd.t("loading_fragment",...)` → `nop` |
| account enumeration | `AccountMatchRecordPrvdr`, `Get accounts failed.` | `jvq.q()`, `jvq.p()` → AccountManager |
| restore supported | `RestoreFeature__support_restore_on_watch` | `kjy.b()Z` → true |
| config bootstrap | `getConfigs: exception during processing` | `hot.a()` + helper `ConfigBootstrap` (или аналог) |
| Chinese permission dialog / redirect | `PREF_HAS_ACCEPTED_LE_PERMISSION_DECLARATION`, `le_permission_declaration`, `LauncherActivity` | `LauncherActivity.onCreate`; добавить action guard `pwcn.UNSTOP` |
| DataItemSyncEnabled `.cn` | `DataItemSyncEnabled`, `iput-boolean p14 ... ->n:Z` | `gnx.<init>` и `ConnectionConfiguration.<init>` |
| gni dynamic listener | `/restore/restore_finished`, `WearableChimeraService`, `onRequest`, `RestoreCompletedEventParcelable` | класс `WearBackupService` (gni); добавить listener/broadcast |
| dynamic listener call | `sendRequest: ` в `hpo.ay` | вставить `registerResultListener(nodeId)` в начало `ay` |
| manifest GET_ACCOUNTS | — | добавить `GET_ACCOUNTS` в `AndroidManifest.xml` |

### 2.2 Watch App

| Патч | Строка/лог-якорь | Что искать в новом дереве |
|---|---|---|
| `aajv.a` version check | `Could not find CN package`, `cn version` | `a()Z` → true |
| `aajv.b` CN mode | `isGooglePlayServicesAvailable:` | `b()Z` → true |
| `tfg.b` CN signature | `Test-keys`, `WearSignatureVerifier` | `b()Z` → true |
| `ihc.a` self sig | `AppSignatureModel` | `a()Liha;` → RELEASE enum |
| `aeor.by` phone switching | `Phone Switching feature check call failed!` | метод `by(Laidf;)Object` → Boolean.TRUE |
| ToS skip | `TermsOfServiceSetupStepRestricted`, `TermsOfServiceSetupStep`, `SecondaryTermsOfServiceSetupStep` | `e()Z` → false |
| account transfer bypass | `GoogleAccountsSetupStep(available=`, `accountsTransferred` | `aavz.e()Z` → true, `aavz.o()` → `AccountTransferBypass.complete` |
| account enumeration | `Accounts ContentProvider failed:`, `Get accounts failed.` | `rsk.f`, `rtp.b` → AccountManager |
| global flow | `Missing connection params for tethered case.` | `aaua.a()`; три вызова `Laaju;->b()Z` → `FlowPolicy.useGlobalFlow()` false |
| DataItemSyncEnabled Watch | `DataItemSyncEnabled`, `swi.c(Z)` | `ConnectionConfiguration.<init>` + `swi.c` |
| Play Integrity fake | `PIALocalDataSource`, `Request Integrity token failed with error: ` | `kjd.a(String,Laidf)` → fake token |
| DEVELOPER_ERROR guard | `DEVELOPER_ERROR` / `ApiException` | failure mapper (`tyz.a`) + helper `DevErrorGuard` |
| requestGoogleAccountsAccess | `requestGoogleAccountsAccess` | метод на `IBinder` → Boolean.TRUE |
| account features empty | `AccountFeatures` | `vyl.b()` → `Laict.ab(Laiby.a)` |
| restore direct RPC | `RestoreFlowActivity`, `Caller not verified as companion app` | `xhy.a` → `PwcnRestoreController.begin`; helper-src |
| fake setup card off | `Mapping resumeData: `, `, hasSetupFailed: ` | `ojz.a` (lambda) → всегда COMPLETED (`Llxq;->c`) |
| always home on cold start | `Paired watch: `, `Reset setup flow` | `jgi.c(ZLaidf;)`: перед `if-eqz v4, :cond_e` force `v4=1` |
| CnStarter | `RootActivity` `onCreate`/`onResume`, `No bundle found for fast pair` | хуки `CnStarter.start`; helpers `patches/smali/watch/pwcn/CnStarter.smali` |
| manifest GET_ACCOUNTS | — | добавить permission |

## 3. Порядок обновления

1. **Сверить версии/классы.** Декодировать новые APK; проверить, что layout dex
   (`classes.dex`..`classesN.dex`) не изменился. Если Watch App добавил/убрал
   dex-файл, перенести `smali_classes5` helper'ы и `classes6.dex` в актуальный
   `classesN` (или пересобрать helper).
2. **Проверить лимиты method_ids.**
   ```bash
   # в контейнере с dex-инструментами / baksmali
   baksmali list classes work/watch/build/apk/classes3.dex 2>/dev/null | head
   ```
   Если `classes3.dex`/`classes2.dex` всё ещё на 65535 method_ids, любые новые
   ссылки ломают сборку dex:
   - переместить пропатченный класс в `smali_classes5` (`scripts/patchlib.move_to_dex`);
   - helper-классы держать в `classes5`/`classes6`.
3. **Применить базовые скрипты** (`apply_patches.py`, `apply_extra_patches.py`)
   и исправить упавшие якоря в `scripts/patchlib.py`/скриптах. Скрипты падают
   громко — это нормально; обновить fallback/якорь под новую обфускацию.
4. **Применить ручные патчи из `docs/PATCHES.md`** (restore/transfer/cold-start;
   список маркеров `PWCN_*` помогает проверить наличие). Готовые smali-хелперы
   лежат в `patches/smali/`:
   - `.cn`: `AppKeyPatcher.smali`, `ConfigBootstrap.smali`, `MigrationUtil.smali`;
   - Watch: `AccountTransferBypass.smali`, `DevErrorGuard.smali`,
     `FlowPolicy.smali`, `RestoreRpcProbe.smali`, `CnStarter.smali`.
5. **Проверить helper-src/stubs** под новую обфускацию:
   - `tbl`, `rzz`, `suv`, `sup`, `xia`, `aijs`, `aidf`, `xhq`, `pwcn.RestoreRpcProbe`
   - если изменились сигнатуры (например `tbl.D/E`), поправить заглушки и
     `PwcnRestoreController.java`, пересобрать `classes6.dex`.
6. **Собрать dex, проверить magic, repack, подписать тем же ключом.**
7. **Установить на устройство и проверить:**
   - `adb logcat` на отсутствие FATAL/`VerifyError` и наличие
     `WearableService onCreate`, `WearInit Found watch config`,
     `WearableConn Connected`;
   - UI: часы подключены, заряд/циферблаты, нет мастера настройки;
   - cold-start: `am force-stop` оба пакета → запустить только Watch App →
     через несколько секунд подключённые часы (без мастера настройки и без
     системного запроса, если разрешение «Открывать всегда» уже выдано).
8. **Обновить артефакты/документацию:**
   - зафиксировать новые SHA-256 APK в README/`artifact-sha256.txt`;
   - обновить `docs/PATCHES.md` (изменившиеся имена классов/якорей);
   - загрузить новые APK в GitHub Releases (не коммитить APK/ключи в git).

## 4. Проверка качества патчей (минимум)

- `jadx`/`baksmali` на финальных signed APK: убедиться, что все маркеры/методы
  присутствуют и методы возвращают ожидаемые значения.
- `aapt2 dump badging/permissions` на signed APK: versionCode/versionName,
  `GET_ACCOUNTS`, `minSdk/targetSdk`.
- `keytool -printcert -jarfile` — один и тот же сертификат у обоих APK.
- `sha256sum` на устройстве совпадает с локальным APK.
- Холодный старт и (при наличии) transfer/restore сценарий — по логам, не по
  внешнему виду (UI может показывать промежуточные состояния).

## 5. Чего НЕ делать

- Не пересобирать `resources.arsc`/`res` через `aapt2 link`.
- Не менять ключ подписи между обновлениями.
- Не удалять оригинальные APK и не коммитить их/ключи/пароли.
- Не пытаться обойти серверные проверки (Fitbit OAuth/Play Integrity) локальным
  патчем: это не работает и ломает доверие к документации.
- Не считать, что `hasSetupFailed=true` безвредно: оно вызывает ложные карточки
  и уведомления; патч `ojz` обязателен.
