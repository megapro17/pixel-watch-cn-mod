# Прямой restore RPC (reverse-engineering GMS)

Раздел описывает restore-протокол между телефоном и часами, который был
восстановлен по smali `gms-base.apk` (GMS 26.49.34) и проверен на живых часах
частично. Он нужен, если GMS `RestoreFlowActivity` блокируется проверкой
сертификата переподписанного Watch App.

## 1. Почему GMS RestoreFlowActivity не подходит

В GMS (`classes13.dex`, `com.google.android.gms.wearable.backup.phone`) есть
`RestoreFlowActivity` (Chimera-класс `RestoreFlowChimeraActivity`) с action
`com.google.android.gms.wearable.RESTORE_FLOW`. Вызов из Watch App:
`xhy.a(Loq;Labdp;)` запускал этот Activity. При переподписанном Watch App GMS
проверяет SHA-1 сертификата вызывающего по allowlist OEM companion и пишет:

```
WearBackup: [RestoreFlowActivity] Caller not verified as companion app, finishing.
[RestoreSetupStep] Restore session, Resuming: false, Result: RESTORE_ABORTED
```

Allowlist строится `dwjl`/`koxo`/`koxr`/`koxp`/`jvwy` (`WearableOemCompanionFeature__oem_companion_allow_list`);
каждая запись `jvwx` содержит package SHA-256 и SHA-1 сертификатов (официальные
`78f631ae7d905e163085a790049b875db65cab52` и
`089de470ca283db2d5747091cc9955757a506e39`). Наш cert
SHA-1 нашего переподписанного APK не совпадает — локально это не обойти (GMS не патчится).

## 2. Wearable RPC транспорт

Сообщения Watch App→`.cn`→watch идут через GMS Wearable MessageClient (`tbl` в
Watch App; `.cn` `IWearableService`). В GMS (`hfbe`/`hfbc`):

- `aH(Lhfay; String path; String node; byte[] data)` — tx `0x3a` (58) = sendMessage;
- `aG(...MessageOptions)` — tx `0x3b` (59);
- `aI(...MessageOptions)` — tx `0x3c` (60) = sendRequest.

В `.cn` `grq` switch:
- 58 → `ax` → `ay(..., new MessageOptions(0))` (`hpo.ay` sendRequest);
- 59 → `aw` (sendMessage);
- 60 → `ay(..., MessageOptions)`.

Watch App `tbl`:
- `tbl.D` → `ssi` cid10 → tx 58 (`tcw`/IWearableService);
- `tbl.E` → `syt` cid4 → tx 60;
- `tbl.B` → `ssi` cid8 → tx 12.

## 3. Watch-side GMS restore service

`com.google.android.gms.wearable.backup.wear.RestoreWearListenerChimeraService`
(класс `heew` и др.) обрабатывает пути сообщений/RPC:

| Path | Назначение | Request/Response protobuf |
|---|---|---|
| `/restore/get_devices` | список backup-устройств аккаунта | `hhhd {b:int, c:accountName, d:bool}` → `hhhg {b:int, c:repeated bcvn, d:int}` |
| `/restore/start_key_recovery` | запуск восстановления ключа | `hhhz {b:bcvn raw, c:accountName, d:minPinDigits, e:useSettingsLskfInput}` → `hhic` / `hhib` |
| `/restore/key_recovery_result` | результат key recovery | `hhic {b:enum code, c:lock_screen_set}`; `hhib`: `2→SUCCESS`, `1→UNKNOWN`, `3→VAULT_LOCKED` |
| `/restore/start_restore` | старт restore | `hhjc {b:token(long), c:accountName, d:requireCharging, e:fastAppReinstall}` → `hhjf {b:ok(bool), c:status}` |
| `/restore/ready_to_restore` | наблюдение готовности | — |
| `/restore/restore_finished` | завершение restore | — |
| `/restore/abort_key_recovery` | отмена | — |
| `/restore/restore_ongoing` | индикатор процесса | — |
| `/restore/skip_restore` | пропуск | `hhjm` |
| `/restore/start_backup_now` | запуск бэкапа | — |

`bcvn` (backup device) — protobuf из `hhhg.c`; в коде контроллера читаются:
- field 8 (varint) → token;
- field 13 (string) → имя устройства.

`get_devices` request в `hhhd`: field 1 (`c`, wire 2) = accountName, field 2
(`d`, varint) = bool (в тесте отправляли `10 01`).

`start_restore` request `hhjc`: в тесте отправляли
`08 00` token=0, `12 <len> account`, `18 00` requireCharging=false,
`20 00` fastAppReinstall=false.

`start_key_recovery` request `hhhz`: field1 raw bcvn, field2 account, field3
minPinDigits=4, field4 useSettingsLskfInput=false.

## 4. Watch-side обработка start_restore (важный вывод)

В `RestoreWearListenerChimeraService` (smali около строки 9735) логика:

1. `heez.a(context, accountName)` — ищет `Account` на часах;
2. `heez.a` → `bedq.a(context)` → `AccountManager` (`com.google`) или
   `djbd.b(context).p("com.google")`;
3. если аккаунт не найден — пишет `accountName in start_restore request not
   found`, вызывает `heew.a(path)` (отправляет `/restore/restore_finished`) и
   возвращает `hhjf` с `status=3`.

**Проверено на живых часах:** после исправления AppKey `/restore/start_restore`
дошёл до часов, часы ответили `08001003` (`ok=false, status=3`) —
`E PwcnRestore: start_restore failed status=3`. Значит, RPC-путь рабочий; для
реального restore нужен Google-аккаунт **на часах** (его переносит GMS
SmartDevice DirectTransfer, который недоступен переподписанному Watch App).
Поэтому рабочий практический путь — restore на глобальном аппарате +
phone switching.

## 5. Реализация в моде

- **`.cn`**:
  - `gni.smali` (`WearBackupService`) — добавлен dynamic listener на реальный
    nodeId (`registerResultListener`) для `/restore/key_recovery_result` и
    `/restore/restore_finished`; `onRequest` для `/restore/key_recovery_result`
    шлёт broadcast `pwcn.KEY_RECOVERY_RESULT` на Watch App.
  - `hpo.ay` в начале вызывает `gni.registerResultListener(nodeId)`, а перед
    `hnl` — `AppKeyPatcher.restoreKey(path, appKey)` (GMS AppKey для `/restore/*`).
  - `hbg.e` — `AppKeyPatcher.incomingKey(path, appKey)` (`.cn` AppKey для
    входящих `/restore/*`).
- **Watch App**:
  - `xhy.a` заменён на `PwcnRestoreController.begin(xia, aijs, account, charging)`;
  - `classes6.dex` содержит Java-хелперы из `helper-src/`;
  - `PwcnRestoreController` отправляет `tbl.D` (`/restore/get_devices`,
    `/restore/start_key_recovery`) и `tbl.E` (`/restore/start_restore`,
    `MessageOptions(1)`), слушает broadcast `pwcn.KEY_RECOVERY_RESULT`;
  - `PwcnKeyReceiver` принимает broadcast и продолжает цепочку.

## 6. Известные расхождения/что проверить

- `PwcnRestoreController.onKeyRecoveryResult`: сейчас `if (code == 1)` считается
  успехом, но `hhib` маппит успех как `2`. Для реального restore нужно
  исправить на `2` (или проверять оба, но по GMS `2=SUCCESS`).
- `start_restore`/`key_recovery_result` protobuf-поля проверены по smali/
  дампам, но end-to-end с существующим аккаунтом на часах не проверены.
- `MessageOptions(1)` — по коду GMS `start_restore` использует options=1;
  проверить на новой версии при обновлении.
- Wi‑Fi sync: в глобальном flow `aauq.a` нет шага `WIFI_CONNECTION`; на
  глобальном аппарате restore flow предлагал Wi‑Fi (`WifiConnectionModel:
  Syncing Wifi network: <SSID>`). Прямой контроллер Wi‑Fi не синхронизирует — при необходимости
  реализовать отдельно (или полагаться на BT-прокси).
- GMS restore использует watch-side `BackupManager`/`RestoreSession`; без
  аккаунта/токена на часах restore не стартует независимо от RPC.
