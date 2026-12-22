# Полный перечень патчей

Документ описывает **каждый** патч финальной сборки (`.cn` `c9b95dc9...`,
Watch App `54d068...`), зачем он нужен, что было до него, по каким строкам/якорям
искать аналог в новой версии APK. Ссылки на методы даны для версий:

- `.cn`: `com.google.android.wearable.app.cn`, `2.68.201.724051215.le`, vc `765295463`
- Watch: `com.google.android.apps.wear.companion`, `5.2.0.1030635967`, vc `331805907`

Обозначения:
- **Файл** — путь в декодированном apktool-дереве (`work/wearos` / `work/watch`).
- **Патч** — что именно изменено; готовые добавленные smali-классы лежат в
  `patches/smali/`.
- **Зачем** — наблюдаемая причина/лог/симптом, который это исправляет.
- **Якорь** — строка/метод для поиска в новой версии через `grep`/jadx.

---

## 0. Общие соглашения и подпись

- Оба APK подписаны одним PKCS12-ключом (в этой сборке alias `pixelwatch-cn`;
  файл ключа и пароль хранятся вне репозитория).
- SHA-1 сертификата этой сборки: `b9a1e0a45fd7631730639f0c8a35616e120da9c2`.
  **При пересборке своим ключом** замените это значение в `scripts/apply_patches.py`
  (`OUR_SHA1`) и в `AppKeyPatcher.smali`.
- Официальные AppKey (используются для часы-транспорта):
  - Watch App official SHA-1: `78f631ae7d905e163085a790049b875db65cab52`
  - `.cn` official SHA-1: `a197f9212f2fed64f0ff9c2a4edf24b9c8801c8c`
  - GMS official AppKey: `com.google.android.gms` +
    `38918a453d07199354f8b19af05ec6562ced5788` (строка из `hml.a`/GMS).
- `.cn` после переподписи теряет общий `sharedUserId=com.google.uid.shared` с
  GMS. Это причина большинства обходов ниже (старт Activity GMS, провайдеры
  аккаунтов, account matching, AppKey).
- Лимит `method_ids` 65535 в `classes3.dex`/`classes2.dex` Watch App: новые
  классы/ссылки переносятся в `smali_classes5` через `moveto_dex`.
- Ресурсы оригинальных APK не пересобираются: в оригинальный zip подменяются
  только `classes*.dex` и бинарный `AndroidManifest.xml`.

---

## 1. Патчи `.cn` (`com.google.android.wearable.app.cn`)

### 1.1 `dmk.a([Ljava/lang/Object;)Ljava/lang/Object;` — self-signature check → success

- **Файл:** `smali/dmk.smali`
- **Что было:** проверка SHA-1 сертификата своего APK против встроенного
  `a197f921...` и отказ/предупреждение «incompatible companion».
- **Патч:** метод возвращает `Integer.valueOf(1)` (успех) всегда.
- **Зачем:** `.cn` переподписан нашим ключом; self-check не должен блокировать
  работу. В отличие от пересчёта SHA1 под новый ключ, константа «всегда успех»
  не ломается при обновлении ключа/пакета.
- **Якорь для поиска:** строки/логи о `incompatible` / `signature` / массив
  `Object[]` вокруг `a197f921`; в новой версии искать класс, который ссылается на
  строку официального SHA1 `a197f9212f2fed64f0ff9c2a4edf24b9c8801c8c` и возвращает
  `Integer`/`Boolean` в `Object`.

### 1.2 `gtg.b(Ljava/lang/String;)Z` и `gtg.c()Z`

- **Файл:** `smali/gtg.smali`
- **Что было:** `b(String)` проверяет подпись пакета по встроенным
  ClockWork-сертификатам; `c()` проверяет, что вызывающий — Google Play Services /
  доверенный UID (используется в WearableLS listener callbacks).
- **Патч:** оба метода `return true`.
- **Зачем:**
  - `b` — `.cn` отклонял переподписанный Watch App (`inbound caller check`).
  - `c` — `.cn` собственный UID должен принимать data item/callback'и
    (`WearableLS: Caller is not GooglePlayServices; caller UID: ...`).
- **Якорь:** строка `WearSignatureVerifier`; методы `b(Ljava/lang/String;)Z` и
  `c()Z` в классе-верификаторе.

### 1.3 `ewu.g(Ljava/lang/String;)Z`, `ewu.h(I)Z` — Google signature check

- **Файл:** `smali/ewu.smali`
- **Что было:** проверка Google-подписи пакета/UID через GMS, при неудаче
  `SecurityException: GoogleCertificatesRslt: not allowed`.
- **Патч:** оба метода `return true`.
- **Зачем:** binder-вызовы от переподписанного Watch App иначе падали с
  `GoogleCertificatesRslt` до логики `.cn`.
- **Якорь:** строка `GoogleCertificatesRslt`/`not allowed`/класс `ewu`; методы
  `g(String)`, `h(int)`.

### 1.4 `hpo.aS()V`, `hpo.aT()V` — caller/OEM companion checks

- **Файл:** `smali/hpo.smali`
- **Что было:** проверка вызывающего пакета и OEM companion allowlist
  (`OemCompanionVerifier` + `ewu.e`).
- **Патч:** оба метода `return-void` (no-op).
- **Зачем:** `SecurityException` при `getConfigs` и других binder-вызовах от
  Watch App; Watch App не является OEM companion из allowlist.
- **Якорь:** строки `OemCompanionVerifier`, `AllowListed OEM companion` или
  `is not authorized` в `hpo`/`hfv`.

### 1.5 `hzx.O()Z` — PhoneSwitchingFeature → true

- **Файл:** `smali/hzx.smali`
- **Что было:** фича `PhoneSwitchingFeature.enablePhoneSwitching` из
  Phenotype/remote-конфига (в наших логах всегда false).
- **Патч:** `return true`.
- **Зачем:** снимает `4014 FEATURE_DISABLED`, запрет `putConfig` и
  phone-switching handshake; без этого transfer/миграция не проходят.
- **Якорь:** строка `PhoneSwitchingFeature.enablePhoneSwitching` (в `apply_patches`
  ищется ближайший `invoke-static ()Z`); fallback `smali/hzx.smali`, метод `O()Z`.

### 1.6 `gtu.a(String package, String digest)` + `pwcn/AppKeyPatcher`

- **Файл:** `smali/gtu.smali`, `smali/pwcn/AppKeyPatcher.smali`
- **Что было:** AppKey = (packageName, digest нашего сертификата) при отправке
  сообщений на часы; часы сверяют AppKey и молча дропают несовпадающие.
- **Патч:**
  - `gtu.a` в начале подменяет digest через
    `AppKeyPatcher.rewrite(package, digest)`:
    - если digest == `b9a1e0a4...` и package ==
      `com.google.android.apps.wear.companion` → `78f631ae...`;
    - если package `.cn` или `com.google.android.wearable.app` → `a197f921...`;
    - иначе без изменений.
  - `AppKeyPatcher.restoreKey(path, key)`: если path начинается с `/restore/`,
    возвращает `hml.a` (GMS AppKey `com.google.android.gms` + `38918a...`).
  - `AppKeyPatcher.incomingKey(path, key)`: если path начинается с `/restore/`,
    возвращает `hml.b` (`.cn` AppKey).
- **Хуки:**
  - `smali/hpo.smali::ay(...)` — перед `new-instance Lhnl;`:
    `invoke-static {v4, v7}, Lpwcn/AppKeyPatcher;->restoreKey(Ljava/lang/String;Lgtu;)Lgtu; move-result-object v7`
    (`v4` = path, `v7` = AppKey).
  - `smali/hbg.smali::e(...)` — в ветке `:cond_2e` (входящие RPC):
    `invoke-static {v6, v4}, Lpwcn/AppKeyPatcher;->incomingKey(Ljava/lang/String;Lgtu;)Lgtu; move-result-object v4`
    (`v6` = path, `v4` = AppKey).
- **Зачем:** ключевая находка restore: `/restore/*` запросы должны идти с GMS
  AppKey, чтобы часы маршрутизировали их в
  `RestoreWearListenerChimeraService`, а ответы/ивенты на `/restore/*` — с
  AppKey `.cn`. После этого `/restore/start_restore` дошёл до часов за ~0.4 с.
- **Якорь:** `signatureDigest is null or empty` (в `gtu`), класс `gtu` метод
  `a(String,String)Lgtu`; строки `sendRequest:` / `MessageOptions` в `hpo.ay`;
  `RPCs from node` / ветка `:cond_2e` в `hbg.e`.

### 1.7 `hbr.C(...)` + `pwcn/MigrationUtil.hasMigratingConfig`

- **Файл:** `smali/hbr.smali`, `smali/pwcn/MigrationUtil.smali`
- **Что было:** handshake сравнивает локальный `config.m` (`isMigrating`) с
  `isMigrating` из сообщения часов (`Lhiv.k`); при mismatch:
  `Migration status mismatch between watch and phone` / `-6`.
- **Патч:** в начале `hbr.C(Lktn;Lgnx;Lgtn;)Lhiv;`:
  ```smali
  iget-object v4, v1, Lhbr;->I:Lapx;
  invoke-virtual {v4}, Lapx;->E()Ljava/util/List;
  move-result-object v4
  invoke-static {v4}, Lpwcn/MigrationUtil;->hasMigratingConfig(Ljava/util/List;)Z
  move-result v4
  if-eqz v4, :cond_pwcn_no_mig
  const/4 v4, 1
  iput-boolean v4, v2, Lgnx;->m:Z
  :cond_pwcn_no_mig
  ```
  `MigrationUtil.hasMigratingConfig` проходит по `List<gnx>` и возвращает true,
  если у любого `gnx.m == true` (то есть в таблице есть migration-config Type=5).
- **Зачем:** `PhoneSwitchingSetupStep` создаёт config Type=5 с `isMigrating=true`
  и отправляет его в `.cn`; только в окне существования такого config локальный
  `m` форсируется, поэтому обычные переподключения (Type=1) не ломаются.
- **Якорь:** строка `Phone switching feature is disabled, but config has isMigrating
  flag set` в `hbr`; сигнатура `.method ... C(Lktn;Lgnx;Lgtn;)Lhiv;`; поле `m:Z`
  у `gnx` (Parcelable ConnectionConfiguration).

### 1.8 `hbr` — пропуск запуска `AccountMatchingActivity` (loading UI)

- **Файл:** `smali/hbr.smali` (ветка `hzx.O()` после handshake, около строки
  14479 в финальном дереве).
- **Что было:**
  ```smali
  invoke-static {v13, v2, v6}, Lhdd;->t(...)Landroid/content/Intent;
  move-result-object v2
  const/high16 v6, 0x10000000
  invoke-virtual {v2, v6}, Landroid/content/Intent;->addFlags(I)Landroid/content/Intent;
  invoke-virtual {v0, v2}, Landroid/content/Context;->startActivity(Landroid/content/Intent;)V
  ```
  `hdd.t` строит Intent на
  `com.google.android.gms/.wearable.node.accountmatching.ui.AccountMatchingActivity`
  (loading_fragment).
- **Патч:** вызов `startActivity` заменён на
  `nop # PWCN_SKIP_ACCOUNT_MATCH_LOADING_UI` (остальные инструкции можно
  оставить; важно не вызывать `startActivity`).
- **Зачем:** после переподписи `.cn` потерял общий UID с GMS, поэтому
  `startActivity` бросал:
  `Permission Denial: starting Intent { cmp=com.google.android.gms/.wearable.node.accountmatching.ui.AccountMatchingActivity } from ProcessRecord{... u0a292:com.google.android.gms.persistent}`.
  Исключение обрывало цикл до `hctVar.g()`/`hcvVar.a()` — `.cn` бесконечно
  переподключался (`Unexpected runtime exception ... Sleeping for 1.0 seconds to
  retry connection`). Без вызова Activity протокол account matching отрабатывает
  сам: `AccountMatchCtlr blockForMatching() end`,
  `Connection continuing unconditionally after account matching`,
  `Accounts Matched`, `onMigrationSucceeded`.
- **Якорь:** `hdd.t("loading_fragment", ...)` и соседний
  `startActivity`; строка `loading_fragment`; класс `hdd` (метод `t`).

### 1.9 `jvq.q()` / `jvq.p()` — account enumeration через AccountManager

- **Файл:** `smali_classes2/jvq.smali`
- **Что было:** `q()` вызывал `Lepi;->l(Context;)[Account;` (GMS auth
  ContentProvider), `p()` делал 3 попытки `Lepi;->c()` для account id.
- **Патч:**
  - `q()`: `AccountManager.get(v0).getAccountsByType("com.google")`.
  - `p()`: сразу 0 попыток (account id = null, сопоставление идёт по имени).
- **Зачем:** GMS ContentProvider отклоняет переподписанный `.cn`
  (`GoogleCertificatesRslt: not allowed`); без списка аккаунтов не работает
  account matching/миграция.
- **Якорь:** строки `AccountMatchRecordPrvdr`, `Get accounts failed.`;
  класс `jvq`, методы `q()V`, `p()Lioq;`.

### 1.10 `kjy.b()Z` — getRestoreSupported → true

- **Файл:** `smali_classes2/kjy.smali`
- **Что было:** `hmn` (`getRestoreSupported`) читает Phenotype
  `RestoreFeature__support_restore_on_watch` (default false).
- **Патч:** `return true` (маркер `PWCN_RESTORE_SUPPORTED`).
- **Зачем:** иначе Watch App получает `getRestoreSupported=false` и
  `RestoreSetupStep: Skipped: Restore is disabled` (restore не предлагается).
- **Якорь:** строка `RestoreFeature__support_restore_on_watch` в `kjy`/Phenotype;
  метод `b()Z`.

### 1.11 `hot.a()V` + `pwcn/ConfigBootstrap.ensureConfig(hpo)`

- **Файл:** `smali/hot.smali`, `smali/pwcn/ConfigBootstrap.smali`
- **Что было:** `getConfigs` возвращает пустой список, если таблица
  `connectionConfigurations` пуста (после чистой установки/сброса).
- **Патч:** в начале `hot.a()` после `.locals` вставлено:
  ```smali
  iget-object v0, p0, Lhot;->e:Lhpo;
  invoke-static {v0}, Lpwcn/ConfigBootstrap;->ensureConfig(Lhpo;)V
  ```
  `ConfigBootstrap.ensureConfig`:
  - если `hpo.j` (`hfv`) null или таблица `hpo.j.o.E()` не пуста — выход;
  - берёт `BluetoothManager`/`getBondedDevices()`, первый bonded-девайс;
  - строит `gnw` (`ConnectionConfiguration.Builder`): name/address из девайса,
    `i(1)`, `h(1)`, `c(true)`, `j = hpo.f.b` (packageName), собирает `gnx`;
  - пишет `Lapx;->F(gnx)` и уведомляет `hfv.c(gnx)`; выполняется на executor-
    потоке `getConfigs`, не на binder-потоке (важно: binder-поток нельзя блокировать
    обращением к BT/DB).
- **Зачем:** пустая таблица конфигов → `WatchConnectionStep` не находит часы /
  `WearInit: Found 0 configs`.
- **Ограничение:** bootstrap выбирает первый bonded BT-девайс; на устройстве с
  несколькими bonded-устройствами может выбрать не часы. Сейчас это fallback,
  после успешного pairing конфиг создаётся штатно.
- **Якорь:** строка `getConfigs: exception during processing`; класс `hot`,
  метод `a()V`.

### 1.12 `gnx.<init>` и `.cn ConnectionConfiguration.<init>` — DataItemSyncEnabled=true

- **Файлы:**
  - `smali/gnx.smali`: перед `iput-boolean p14, p0, Lgnx;->n:Z` вставлено
    `const/4 p14, 0x1`;
  - `smali/com/google/android/gms/wearable/ConnectionConfiguration.smali`:
    аналогично для `Lcom/google/android/gms/wearable/ConnectionConfiguration;->n:Z`.
- **Маркер:** `PWCN_FORCE_DATAITEM_SYNC`.
- **Зачем:** setup создавал config с `DataItemSyncEnabled=false`; CN minimal flow
  не доходил до resume data item sync (`DataClientReader: No DataItem was found`,
  `WatchFacesCommunicator: No watch faces found`, бесконечный спиннер циферблата).
  Принудительное `true` включает синхронизацию data items (циферблаты, батарея,
  screen info, restore RPC).
- **Якорь:** строки `DataItemSyncEnabled` в `ConnectionConfiguration.toString()` /
  `gnx`; конструктор с `iput-boolean p14`.

### 1.13 `LauncherActivity.onCreate` — убрать китайский диалог, редирект, guard

- **Файл:** `smali/com/google/android/clockwork/companion/launcher/LauncherActivity.smali`
- **Что было:** при первом запуске показывает китайский диалог «权限使用规则»
  (`le_permission_declaration_*`); иначе запускает CN setup wizard.
- **Патч (три части):**
  1. Пропуск диалога: сразу вызывается ветка `g(Bundle)` («согласен»).
  2. `onCreate` редиректит на
     `com.google.android.apps.wear.companion/.core.application.RootActivity`
     и вызывает `finish()` — иконка Wear OS открывает Pixel Watch App, CN wizard
     не запускается случайно; `.cn` остаётся фоновым сервисом.
  3. Финальный guard: если `getIntent().getAction()` равен `"pwcn.UNSTOP"`, то
     `finish(); return-void;` без редиректа.
- **Зачем guard:** Watch App `CnStarter` стартует этот Activity, чтобы вывести
  `.cn` из stopped state; без guard Activity снова редиректила бы в Watch App
  (петля/лишний запуск). С action `pwcn.UNSTOP` она просто завершается.
- **Якорь:** `PREF_HAS_ACCEPTED_LE_PERMISSION_DECLARATION`, класс
  `LauncherActivity`, строки `le_permission_declaration`, `com.android.setupwizard`
  или `com.google.android.wearable.app.cn.LAUNCH_PERSISTENT_NOTIFICATION`.

### 1.14 `gni` (WearBackupService) — динамический listener + broadcast key_recovery_result

- **Файл:** `smali/gni.smali`
- **Изменения:**
  1. **Конструктор `<init>(Lexm;Ljhs;)V`**: исправлен баг с перезаписанным
     регистром (использовать `Lexm` из поля `p0.g`, а не затёртый `p1`);
     поля `e`/`f` — HashMap, `d` — `gnf`, `c` — Set (см. финальный
     `patches/smali` не содержит gni, смотреть `scripts`/исходник дерева; при
     обновлении проверять, что конструктор не падает).
  2. Добавлено статическое поле:
     `public static pwcnResultListenerNode:Ljava/lang/String;`
  3. Добавлен метод
     `public static declared-synchronized registerResultListener(Ljava/lang/String;)V`:
     - если node уже зарегистрирован — выход;
     - строит два `IntentFilter` на action
       `com.google.android.gms.wearable.REQUEST_RECEIVED`, data scheme `wear`,
       authority=nodeId, paths `/restore/key_recovery_result` и
       `/restore/restore_finished` (через `Lgbs;->br(String,Uri,I)`);
     - создаёт listener через `Leto;->d(gni, Looper, "RequestListener")`,
       `Lfaw`, `Lglf(d=3)`, `Lepp(14)`, request code `0x5dd1`; вызывает
       `Lexm;->f(Lfax;)Lgkt;`;
     - логирует `PwcnCN: dynamic restore listener registered` или
       `dynamic listener failed`.
  4. В `onRequest(String node, String path, byte[] data)` добавлена ветка в
     начале: если `path == "/restore/key_recovery_result"`:
     - отправляет broadcast `pwcn.KEY_RECOVERY_RESULT` на пакет
       `com.google.android.apps.wear.companion` с extras `data` (byte[]) и
       `node` (String);
     - возвращает `gbs.R(new byte[0])`;
     - логирует `PwcnCN: key_recovery_result forwarded`.
     Остальная логика `/restore/restore_finished` сохранена.
- **Зачем:** watch-side GMS отправляет `key_recovery_result` на `.cn`;
  Watch App-хелперу нужно получить результат через broadcast. Без динамической
  регистрации на реальный nodeId входящие `/restore/*` не доставлялись.
- **Якорь:** `WearableChimeraService` поле `T:Lgni;`; класс `gni`, методы
  `onRequest`, `registerResultListener`; строки `/restore/restore_finished`,
  `/restore/key_recovery_result`, `RestoreCompletedEventParcelable`.

### 1.15 `hpo.ay` — динамическая регистрация listener + restoreAppKey

- **Файл:** `smali/hpo.smali`
- **Патч в начале `ay(Lgrl;String;String;[B;LMessageOptions;)V`:**
  ```smali
  if-eqz p2, :cond_pwcn_no_reg
  invoke-static {p2}, Lgni;->registerResultListener(Ljava/lang/String;)V
  :cond_pwcn_no_reg
  ```
  (`p2` — nodeId текущего запроса).
- **Патч перед `new-instance Lhnl;`:** вызов `AppKeyPatcher.restoreKey(v4, v7)`
  (см. §1.6).
- **Зачем:** при первом же RPC (например `/rpc/read_device_properties`) на
  реальный nodeId регистрируется listener; затем `/restore/start_restore`
  уходит с GMS AppKey.
- **Якорь:** строка `sendRequest: ` в `hpo.ay`; вызов `Lhnl;-><init>`.

### 1.16 `hbg.e` — incoming restore AppKey

- **Файл:** `smali/hbg.smali`
- **Патч:** в ветке `:cond_2e` (входящие сообщения/RPC) перед `monitor-enter`:
  `invoke-static {v6, v4}, Lpwcn/AppKeyPatcher;->incomingKey(Ljava/lang/String;Lgtu;)Lgtu; move-result-object v4`.
- **Зачем:** ответы/ивенты часов на `/restore/*` должны иметь AppKey `.cn`
  (`hml.b`), чтобы `.cn` listener их принимал.
- **Якорь:** строка `RPCs from node` / `deliverReceivedMessage`, метка `.cond_2e`.

### 1.17 `hpo` manifest permission `GET_ACCOUNTS`

- **Файл:** `AndroidManifest.xml` (декодированный/бинарный патч через
  `scripts/axml_add_permission.py`).
- **Патч:** добавлен `<uses-permission android:name="android.permission.GET_ACCOUNTS"/>`.
- **Зачем:** `AccountManager.getAccountsByType("com.google")` в `jvq`/Watch App.

---

## 2. Патчи Watch App (`com.google.android.apps.wear.companion`)

### 2.1 `aajv.a()Z` — версия `.cn` >= 800000000 → true

- **Файл:** `smali_classes3/aajv.smali`
- **Что было:** проверка `versionCode` установленного `.cn` >= 800000000.
- **Патч:** `a()Z` → `true`.
- **Зачем:** наш `.cn` versionCode `765295463` < порога; иначе Watch App
  считает CN-приложение несовместимым.
- **Якорь:** строки `Could not find CN package`, `cn version`.

### 2.2 `aajv.b()Z` — оставить CN-режим UI

- **Файл:** `smali_classes3/aajv.smali` (маркер `PWCN_KEEP_CN_APP_MODE`)
- **Что было:** `isGooglePlayServicesAvailable` / `com.google.android.feature.services_updater`.
- **Патч:** `b()Z` → `true`.
- **Зачем:** в CN-режиме Watch App работает с `.cn`; при `b()=false` GMS
  WearableService даёт `UNSUPPORTED_PLATFORM` и `RootActivity` показывает не тот
  экран. Полный setup-поток при этом форсируется отдельно в `aaua` (§2.10).
- **Якорь:** строка `isGooglePlayServicesAvailable:`.

### 2.3 `tfg.b()Z` — CN signature check → true

- **Файл:** `smali_classes3/tfg.smali`
- **Что было:** проверка подписи установленного `.cn` по встроенным
  ClockWork-cert.
- **Патч:** `return true`.
- **Зачем:** включить CN-режим при переподписанном `.cn`; иначе GMS-путь.
- **Якорь:** строка `Test-keys` / `WearSignatureVerifier` / className-проверка.

### 2.4 `ihc.a()Liha;` — self signature classification → RELEASE

- **Файл:** `smali_classes2/ihc.smali`
- **Что было:** классификация своей подписи (DEV/RELEASE) по отпечатку.
- **Патч:** возвращает `sget-object v0, Liha;->b:Liha;` (RELEASE).
- **Зачем:** переподписанный Watch App не должен считаться DEV-сборкой
  (иначе часть проверок/фич отключается).
- **Якорь:** `AppSignatureModel`, метод `a()Liha;`.

### 2.5 `aeor.by(Laidf;)` — phone switching feature → TRUE

- **Файл:** `smali_classes3/aeor.smali`
- **Что было:** GMS feature check `Phone Switching feature check call failed!`.
- **Патч:** сразу возвращает `Boolean.TRUE`.
- **Зачем:** разрешить discovery/phone switching на телефоне.
- **Якорь:** строка `Phone Switching feature check call failed!`.

### 2.6 ToS steps → unavailable (`e()Z` = false)

- **Файлы:** `smali_classes3/abeg.smali`, `abfg.smali`, `abff.smali`
- **Что было:** доступность unified ToS (`TermsOfServiceSetupStepRestricted`),
  legacy `TermsOfServiceSetupStep`, `SecondaryTermsOfServiceSetupStep`.
- **Патч:** `.method public final e()Z` возвращает `false`.
- **Зачем:** ToS API отдаёт `API_NOT_SUPPORTED`/`tx=96` для переподписанного
  приложения; шаг пропускается.
- **Якорь:** строки `TermsOfServiceSetupStepRestricted`, `TermsOfServiceSetupStep`,
  `SecondaryTermsOfServiceSetupStep`.

### 2.7 `aavz.e()Z` и `aavz.o(Labdw;)V` — GoogleAccounts step + fake transfer

- **Файл:** `smali_classes5/aavz.smali` (перенесён из `smali_classes3` из-за
  method_ids; маркер `PWCN_ACCOUNT_BYPASS`)
- **Что было:** `e()Z` = доступность шага (false при отсутствии GMS); `o()` =
  `SmartDevice DirectTransfer` (GMS отклоняет: `callingPackage ... is not
  authorized`).
- **Патч:**
  - `e()Z` → `true` (шаг `GOOGLE_ACCOUNTS` доступен).
  - `o(Labdw;)V` → `invoke-static {p0, p1}, Lpwcn/AccountTransferBypass;->complete(Laavz;Labdw;)V; return-void`.
  - `AccountTransferBypass.complete`: если `Labdw.a` (Account) null — вызывает
    `Laavz.i()` (skip); иначе добавляет `xeu(account)` в список, вызывает
    `aaze.u(true)`, `U(false)`, `v(list)`, создаёт `xgi(SUCCESS,1,list)` →
    `aapq` → `Laavz.p(aaby)`.
- **Зачем:** начальный setup на китайском аппарате не может использовать GMS DirectTransfer
  (проверка сертификата в GMS); fake success позволяет пройти шаг и заполняет
  `accountsTransferred` телефонным аккаунтом. **Важно:** это не добавляет
  аккаунт на часы; поэтому restore на китайском аппарате без аккаунта на часах
  невозможен (см. `docs/PROCESS.md`); для реального аккаунта используется restore
  на глобальном аппарате + transfer.
- **Якорь:** строки `GoogleAccountsSetupStep(available=`, `accountsTransferred`,
  класс `aavz`, поля `Laavz;->b:Laaze;`; `AccountTransferBypass` в
  `patches/smali/watch/pwcn/`.

### 2.8 `rtp.b(Context;)` и `rsk.f(Context;)` — AccountManager

- **Файлы:** `smali_classes3/rtp.smali`, `smali_classes3/rsk.smali`
- **Что было:** `GoogleAuthClient` / GMS `Accounts ContentProvider` → на
  переподписанном приложении `GoogleCertificatesRslt: not allowed`.
- **Патч:** оба возвращают
  `AccountManager.get(ctx).getAccountsByType("com.google")`.
- **Зачем:** OneGoogle/Express Sign-In должен видеть существующий Google-аккаунт
  телефона без повторного логина; `AccountWatchLinkManager`/`MainViewModel` получают аккаунт.
- **Якорь:** строки `Accounts ContentProvider failed:`, `Get accounts failed.`;
  классы `rsk`, `rtp`, методы `f(Context;)`, `b(Context;)`.

### 2.9 `gtg.c()Z` (Watch App) / `gtg` in `.cn` — CN listener callbacks

- **Файл:** `smali/gtg.smali` (Watch App; если класс присутствует) — `c()` →
  `return true` (в `.cn` см. §1.2; в `apply_extra_patches.py` патчится `.cn`
  `gtg.c` для собственного UID). Смысл: разрешить CN-режим/собственный UID в
  `WearableLS` callbacks.
- **Якорь:** `WearSignatureVerifier`.

### 2.10 `aaua` — full global setup flow

- **Файл:** `smali_classes5/aaua.smali` (перенесён из `smali_classes3`; маркер
  `Lpwcn/FlowPolicy`)
- **Что было:** `aaua.a()` выбирает `aauq.b` (CN minimal flow без
  GOOGLE_ACCOUNTS/RESTORE) при `Laaju.b()==true`.
- **Патч:** все 3 вызова `invoke-interface {v4}, Laaju;->b()Z` заменены на
  `invoke-static {}, Lpwcn/FlowPolicy;->useGlobalFlow()Z`, где
  `FlowPolicy.useGlobalFlow()` возвращает `false`. При false выбирается
  `aauq.a` — полный global flow:
  `WATCH_CONNECTION, PHONE_SWITCHING, GOOGLE_ACCOUNTS, GMS_CHECK_IN,
  SECONDARY_TERMS_OF_SERVICE, RESTORE, DAY_ZERO_OTA_IN_CORE, GOOGLE_ASSISTANT,
  LOCK_SCREEN, APP_INSTALL, CDM_PERMISSION_SYNC_CONSENT, CALENDAR/CONTACTS/PHONE/
  SMS_PERMISSION, NOTIFICATION_ACCESS, DAY_ZERO_OTA_UPDATE, DONE`.
- **Зачем:** нужен шаг `PHONE_SWITCHING` для transfer и `RESTORE` для restore;
  CN minimal flow их не содержит. `aauq.a` не содержит `WIFI_CONNECTION`
  (важное отличие от `aauq.c/d`).
- **Якорь:** строка `Missing connection params for tethered case.`, метод `a()`,
  3 вызова `Laaju;->b()Z`.

### 2.11 DataItemSyncEnabled=true в Watch App

- **Файлы:**
  - `smali_classes3/com/google/android/gms/wearable/ConnectionConfiguration.smali`:
    `const/4 p14, 0x1` перед `iput-boolean p14, ..., ->n:Z`;
  - `smali_classes3/swi.smali::c(Z)V`: тело заменено на
    `const/4 p1,0x1; iput-boolean p1,p0,Lswi;->q:Z; iget-short v0,p0,Lswi;->l:S;
    or-int/lit16 v0,v0,0x80; int-to-short v0,v0; iput-short v0,p0,Lswi;->l:S;
    return-void` (маркер `PWCN_FORCE_DATAITEM_SYNC`).
- **Зачем:** то же, что §1.12: без data item sync Watch App не получает
  циферблаты/батарею/часть состояния и бесконечно крутит спиннер.
- **Якорь:** `DataItemSyncEnabled`, класс `swi` метод `c(Z)V`, поле `q:Z`.

### 2.12 `kjd.a(String,Laidf;)` — Play Integrity fake token

- **Файл:** `smali_classes5/kjd.smali` (перенесён из `smali_classes2`)
- **Что было:** `PIALocalDataSource` вызывает Play Store
  `requestIntegrityToken`, на переподписанном APK — ошибка.
- **Патч:** метод сразу возвращает строку `"pwcn-integrity-bypass"` (маркер).
- **Зачем:** не дать локальным сценариям упасть на Play Integrity. **Это
  локальный фейк:** серверная проверка (Fitbit/eSIM) его не принимает.
- **Якорь:** строка `PIALocalDataSource`, `Request Integrity token failed with error: `.

### 2.13 `tyz.a(Object)Laecj;` + `pwcn/DevErrorGuard.intercept`

- **Файл:** `smali_classes5/tyz.smali` (перенесён из `smali_classes3`),
  `smali_classes5/pwcn/DevErrorGuard.smali`
- **Что было:** failure mapper для `Lrzu`/`ApiException` пробрасывает ошибки;
  GMS после переподписи отдаёт `DEVELOPER_ERROR` (status `0xa`).
- **Патч:** в начале `tyz.a`:
  ```smali
  instance-of v0, p1, Ljava/lang/Throwable;
  if-eqz v0, :cond_pwcn_dev_guard
  check-cast p1, Ljava/lang/Throwable;
  invoke-static {p1}, Lpwcn/DevErrorGuard;->intercept(Ljava/lang/Throwable;)Z
  move-result v0
  if-eqz v0, :cond_pwcn_dev_guard
  sget-object v0, Laecf;->a:Laecj;
  return-object v0
  :cond_pwcn_dev_guard
  ```
  `DevErrorGuard.intercept(Throwable)`: обходит cause-цепочку, ищет `Lrzu` с
  `a()I == 0xa`, логирует `PWCN: Intercepted DEVELOPER_ERROR (status 10) in
  failure handler` и возвращает true.
- **Зачем:** Express Sign-In падал на GMS `DEVELOPER_ERROR` из-за невалидной
  подписи; теперь ошибка превращается в успешный immediate future.
- **Ограничение:** перехват только в `tyz.a` и только `Lrzu` в cause-цепочке;
  другие места/обёртки не покрыты.
- **Якорь:** строка `DEVELOPER_ERROR`, класс `tyz`/`kjd`, `ApiException`.

### 2.14 `rsi.a(Landroid/os/IBinder;)Ljava/lang/Object;` — requestGoogleAccountsAccess bypass

- **Файл:** `smali_classes3/rsi.smali` (маркер `PWCN_ACCOUNT_ACCESS_BYPASS`)
- **Что было:** `GoogleAuthUtil.requestGoogleAccountsAccess` → GMS возвращает
  `NEED_PERMISSION`; далее `UserRecoverableAuthException: NeedPermission` и
  `ExpressSignInListener: Account ... does not exist. Register for set action.`
- **Патч:** `a(IBinder)` → `Boolean.TRUE` (bridge synthetic метод).
- **Зачем:** разрешить OneGoogle/Express Sign-In выбрать существующий аккаунт без
  отдельного consent-экрана GMS.
- **Якорь:** строка `requestGoogleAccountsAccess`.

### 2.15 `vyl.b()` — account features empty

- **Файл:** `smali_classes3/vyl.smali` (маркер `PWCN_ACCOUNT_FEATURES_EMPTY`)
- **Что было:** запрос account features у GMS после выбора аккаунта; на
  переподписанном APK падал `DEVELOPER_ERROR` и вход зависал на спиннере.
- **Патч:** тело метода заменено на:
  ```smali
  .locals 0
  # PWCN_ACCOUNT_FEATURES_EMPTY
  sget-object p0, Laiby;->a:Laiby;
  invoke-static {p0}, Lacxt;->ab(Ljava/lang/Object;)Laecj;
  move-result-object p0
  return-object p0
  ```
- **Зачем:** вернуть пустой успешный `AccountFeatures` (`Laiby.a`) — после этого
  логи `ExpressSignInListener: Account exists. Continue with: <id>`,
  `Setting current account`, `Successfully set OneGoogle selectedAccount`,
  `Linked watch to account`.
- **Якорь:** класс `vyl`, метод `b()Laecj;`, строка `AccountFeatures`.

### 2.16 Прямой restore RPC (`helper-src` + `xhy` + `RestoreRpcProbe`)

- **Файлы:**
  - `smali_classes3/xhy.smali` — метод `a(Loq;Labdp;)V` заменён на вызов
    `PwcnRestoreController.begin(xia, aijs, String accountName, boolean requireCharging)`
    (класс-хелпер в `classes6.dex`);
  - `smali_classes5/pwcn/RestoreRpcProbe.smali` — статическое поле
    `sContext:Landroid/content/Context;` + `start(Context)` сохраняет контекст;
    `startForStep(Labdt;)V` — no-op (вызов остаётся из `abdt.smali`);
  - `smali_classes2/com/google/android/apps/wear/companion/core/application/DenaliApplication.smali`
    — в `onCreate` (два места) вызов `RestoreRpcProbe.start(Context)`;
  - `classes6.dex` — Java-хелперы из `helper-src/`:
    `PwcnRestoreController`, `PwcnRestoreCallback`, `PwcnKeyReceiver`,
    `pwcn.RestoreRpcProbe` stub.
- **Что делает контроллер (состояние на момент финального билда):**
  - регистрирует dynamic receiver `PwcnKeyReceiver` на `pwcn.KEY_RECOVERY_RESULT`
    (RECEIVER_EXPORTED=2; fallback 2-arg);
  - отправляет `hhhd` payload на `/restore/get_devices` через `tbl.D` (AppKey GMS);
    retry до 3 раз с задержкой 12 с;
  - парсит `hhhg`/`bcvn`: token (field 8), name (field 13);
  - отправляет `hhhz` (`perform/start_key_recovery`) на `/restore/start_key_recovery`;
  - при broadcast `key_recovery_result` парсит `hhic`/`hhib` code; при успехе
    отправляет `hhjc` на `/restore/start_restore` через `tbl.E` с
    `MessageOptions(1)`;
  - при успехе устанавливает `sXia.e = false` и вызывает `((aidf) sContinuation).w(xhq.a)`.
- **Зачем:** GMS `RestoreFlowActivity` проверяет SHA-1 сертификата вызывающего
  (allowlist) и отклоняет переподписанный Watch App
  (`Caller not verified as companion app`). Прямой RPC через `.cn` обходит это;
  на живом тесте `/restore/start_restore` дошёл до часов и получил ответ
  `08001003` (`status=3`: на часах нет Google-аккаунта — см. `PROCESS.md`).
- **Известные баги/ограничения:** путь key recovery проверен по GMS-строкам
  (`/restore/start_key_recovery`), но проверка успешного кода в хелпере
  `code==1`, тогда как `hhib` маппит `2 → SUCCESS`, `1 → UNKNOWN`,
  `3 → VAULT_LOCKED`; при необходимости поправить на `code==2`. Также нужно
  учитывать Wi‑Fi sync перед restore (в полном flow `aauq.a` нет WIFI_CONNECTION).
- **Якорь:** строка `RestoreFlowActivity` / `Caller not verified as companion
  app`; класс `xhy` метод `a(Loq;Labdp;)V`; `RestoreRpcProbe` в
  `DenaliApplication`; строки `/restore/get_devices`.

### 2.17 `ojz.a(...)` — убрать ложную карточку «Часы не подключены»

- **Файл:** `smali_classes2/ojz.smali`
- **Что было:** лямбда (`cid=1`) маппит `ResumeSetupData`/`hasSetupFailed` в
  `lxq.a` (RESUMABLE), `lxq.b` (FAILED), `lxq.c` (COMPLETED). При
  `hasSetupFailed=true` возвращался `lxq.b`, и `[ShowSetupPromptCard]`
  показывал `FACTORY_RESET_WATCH` («Часы не подключены / Часы ещё не готовы/Сбросить
  настройки часов») даже при подключённых часах.
- **Патч:** в методе `a(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;`
  ветка `:cond_1` заменена на:
  ```smali
  :cond_1
  # PWCN_FORCE_SETUP_STATUS_COMPLETED
  sget-object p0, Llxq;->c:Llxq;
  goto :goto_1
  ```
  (всегда COMPLETED).
- **Зачем:** после force-stop/перезапуска Watch App сохранённый
  `hasSetupFailed=true` больше не вызывает ложный экран сброса часов.
- **Якорь:** строки `Mapping resumeData: `, `, hasSetupFailed: `, класс `ojz`,
  enum `lxq` (`RESUMABLE`, `FAILED`, `COMPLETED`).

### 2.18 `jgi.c(ZLaidf;)` — всегда сбрасывать setup-flow при холодном старте

- **Файл:** `smali_classes2/jgi.smali`
- **Что было:** `c()` (RootViewModel) при `Paired watch: false` (когда `.cn`
  ещё не успел отдать конфиг) возвращает `jgt.b` — Watch App открывает мастер
  настройки/экран «Ваши часы — ваши правила / Настроить часы», даже если часы
  уже настроены и появятся через 0.2 с.
- **Патч:** перед проверкой:
  ```smali
  :cond_c
  # PWCN_ALWAYS_RESET_SETUP_FLOW
  const/4 v4, 1
  if-eqz v4, :cond_e
  ```
  в результате всегда выполняется `Reset setup flow` и возвращается `jgt.a`
  (главный экран/сброс setup-flow), а не `jgt.b` (setup).
- **Зачем:** исправлен баг холодного запуска после выгрузки обоих приложений:
  приложение больше не предлагает «заново настроить часы»; когда `WearInit`
  получает конфиг, UI сам обновляется на экран подключённых часов
  («Подключено», заряд, «Циферблаты», «Настройки»).
- **Якорь:** строки `Paired watch: `, `Is setup completed: `, `Reset setup flow`,
  класс `jgi`, метод `c(ZLaidf;)Ljava/lang/Object;`, метка `:cond_c`.

### 2.19 `CnStarter` + хуки `RootActivity` — автоподъём `.cn` после выгрузки

- **Файлы:**
  - `smali_classes5/pwcn/CnStarter.smali` (`patches/smali/watch/pwcn/CnStarter.smali`);
  - `smali_classes2/com/google/android/apps/wear/companion/core/application/DenaliApplication.smali`:
    - в `onCreate` (два места, рядом с `RestoreRpcProbe.start(Context)`) —
      `invoke-static {v0}, Lpwcn/CnStarter;->start(Landroid/content/Context;)V`;
    - это запускает `.cn` максимально рано, ещё до инициализации UI;
  - `smali_classes2/com/google/android/apps/wear/companion/core/application/RootActivity.smali`:
    - в `onCreate` после `invoke-super` — `invoke-static {p0}, Lpwcn/CnStarter;->start(Landroid/content/Context;)V`;
    - в `onResume` после `invoke-super` — тот же вызов.
- **Что делает `CnStarter.start(Context)`:**
  1. Пытается `startService` на `com.google.android.wearable.app.cn` /
     `com.google.android.gms.wearable.service.WearableService` с action
     `com.google.android.gms.wearable.BIND` (чтобы разбудить `.cn` без Activity).
  2. Если `startService` вернул null/бросил исключение — fallback:
     `startActivity` на `com.google.android.wearable.app.cn` /
     `com.google.android.clockwork.companion.launcher.LauncherActivity` с action
     `pwcn.UNSTOP` и `FLAG_ACTIVITY_NEW_TASK` (см. §1.13 guard; если разрешение
     «Открывать всегда» на CN ROM не выдано, система может показать запрос
     «Google Pixel Watch запрашивает разрешение на открытие Wear OS by Google» —
     выбрать «Открывать всегда» один раз).
  3. Все исключения ловятся (`catch Throwable`).
- **Зачем:** когда пользователь выгружает оба приложения и запускает только
  Pixel Watch, `.cn` находится в stopped/неактивном состоянии; без启动
  `GmsClient` не может забиндиться (`API_UNAVAILABLE`), Watch App показывает
  «предлагает настроить часы» и шлёт уведомление. `CnStarter` поднимает `.cn`
  автоматически; после этого `WearInit` находит config Type=5 и часы подключаются.
- **Проверено:** cold-start `am force-stop` обоих пакетов + запуск RootActivity →
  через ~1–3 с `.cn` service стартует, RootViewModel сбрасывает setup-flow, UI
  показывает подключённые часы и карточки.
- **Якорь:** `.method protected final onResume()V`, `.method public final
  onCreate(Landroid/os/Bundle;)V` в `RootActivity`; строки `No bundle found for
  fast pair`, `Maybe start fast pairing`.

### 2.20 Watch App manifest `GET_ACCOUNTS`

- Добавлен `<uses-permission android:name="android.permission.GET_ACCOUNTS"/>`.
- Нужен для `AccountManager` в `rsk`/`rtp`/`rsi`.

---

## 3. Сводная таблица «симптом → патч(и)»

| Симптом / лог | Причина | Патчи |
|---|---|---|
| `WearableService: ... UNSUPPORTED_PLATFORM` | GMS WearableService выключен на CN ROM | Watch: `tfg.b=true`, `aajv.b=true`, CN-mode; `.cn` servicing |
| `GmsClient: unable to connect ... com.google.android.wearable.app.cn` при запуске | `.cn` stopped/не запущен | `LauncherActivity` guard + `CnStarter`/`RootActivity` |
| `GoogleCertificatesRslt: not allowed` / `PackageVerificationRslt` | переподпись APK | `.cn gtg/ewu/hpo`, Watch `rsk/rtp/rsi`, `DevErrorGuard` |
| `Mismatched certificate: AppKey[...]` / RPC timeout | AppKey не совпадает | `gtu` + `AppKeyPatcher` (`rewrite`, `restoreKey`, `incomingKey`) |
| `DataClientReader: No DataItem` / спиннер циферблата | `DataItemSyncEnabled=false` | `.cn gnx/ConnectionConfiguration`, Watch `ConnectionConfiguration/swi.c` |
| `Restore is disabled` / `RestoreSetupStep skipped` | Phenotype restore flag/`getRestoreSupported=false` | `.cn kjy.b=true` |
| `Caller not verified as companion app` (GMS RestoreFlowActivity) | SHA-1 сертификата не в allowlist | прямой RPC (`xhy`+helper) или restore на глобальном аппарате + transfer |
| `Unable to start AccountMatchingActivity` / белый цикл retry | потерян shared UID с GMS | `.cn hbr` nop `startActivity` |
| `Migration status mismatch` / `isMigrating state mismatch` | config Type=5/m flag | `.cn hzx.O=true`, `hbr.C` + `MigrationUtil` |
| `HTTP 4014 FEATURE_DISABLED` | PhoneSwitchingFeature выключен | `.cn hzx.O=true`, Watch `aeor.by=true` |
| `DEVELOPER_ERROR` на входе в аккаунт | GMS проверка подписи/фич | Watch `tyz.a`/`DevErrorGuard`, `rsi.a`, `vyl.b` |
| `Account <id> does not exist` / зависание входа | `requestGoogleAccountsAccess` NEED_PERMISSION | `rsi.a` → TRUE |
| Ложная карточка «Часы не подключены» / `FACTORY_RESET_WATCH` | `hasSetupFailed=true` в `ShowSetupPromptCard` | `ojz.a` → COMPLETED |
| После выгрузки обоих приложений Watch App предлагает настроить часы | `.cn` не запущен + RootViewModel увидел `Paired watch=false` | `CnStarter` + `jgi.c` always reset setup-flow |
| `Permission Denial: ... AccountMatchingActivity` | Activity GMS exported=false и нет shared UID | `.cn hbr` nop `startActivity` |
| `GoogleAuthUtil NEED_PERMISSION` / `DEVELOPER_ERROR` при логине | GMS auth | `rsi.a`, `vyl.b`, `DevErrorGuard` |

---

## 4. Что НЕ пропатчено и почему

- **GMS на телефоне и часах**: без root/подписи Google нельзя. Все обходы —
  только в переподписанных `.cn` и Watch App.
- **Fitbit OAuth**: сервер проверяет package/SHA-1 в Google API Console →
  `UnregisteredOnApiConsole`; локально не обходится (и не должно).
- **Play Integrity**: `kjd.a` возвращает локальный фейковый токен; серверные
  проверки не пройдут.
- **`PhotoSyncStartListener`/`WatchSetupStatus`**: `WatchSetupStatus` для
  `e906f044` остаётся `not FINISHED` в логах; UI-карточка отключена патчем
  `ojz`, но фотосинк/часть проверок могут считать setup незавершённым. Не
  проверялось; при необходимости патчить источник `WatchSetupStatus` или
  заполнить запись в локальной БД Watch App.
- **Wi‑Fi sync при прямом RPC restore**: в `aauq.a` нет шага WIFI_CONNECTION;
  при использовании прямого restore-контроллера на часах без Wi‑Fi/аккаунта это
  может потребовать отдельной обработки.
