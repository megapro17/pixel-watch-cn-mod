# История и архитектура проекта

Документ фиксирует, **что именно было проверено**, какие ошибки возникали и
почему итоговая схема выглядит так. Все «Verified» пункты подтверждены логами
устройств/команд в рамках сессии; гипотезы помечены отдельно.

## 1. Устройства и окружение

| Устройство | Данные |
|---|---|
| Китайский аппарат (CN ROM) | Android 17, CN ROM (OriginOS/HyperOS/ColorOS), GMS 26.49.34; ADB по Wi‑Fi (порт может меняться), USB-порт может быть нестабилен |
| Wear OS часы (Pixel Watch) | Android 17; BT-адрес не приводится; после setup ADB обычно выключен |
| Глобальный аппарат (Global ROM) | Android 10 MIUI, bootloader unlocked; опционально root/test bench; использовался для официального restore и account transfer |
| Google-аккаунт | Любой существующий аккаунт; идентификаторы не приводятся |

Приложения:

- `com.google.android.wearable.app.cn` `2.68.201.724051215.le` (vc 765295463) —
  китайский Wear OS companion; содержит собственный стек GMS-классов и
  `sharedUserId=com.google.uid.shared` в оригинале.
- `com.google.android.apps.wear.companion` `5.2.0.1030635967` (vc 331805907) —
  Pixel Watch App (global/CN-режим).
- GMS `com.google.android.gms` 26.49.34 (vc 264934035).

Ключ мода: собственный PKCS12/RSA-ключ (хранится вне репозитория вместе с
паролем; бэкап обязателен). SHA-1 сертификата примера — в `PATCHES.md`.

## 2. Исходная проблема

На китайском аппарате с CN ROM:

1. **GMS WearableService отключён платформенно**:
   `Wear is not available on this device: UNSUPPORTED_PLATFORM` — любой вызов
   Wearable API из GMS-процесса или приложения, идущего в GMS, падает.
2. **`.cn` предоставляет альтернативный WearableService**, но проверяет
   вызывающего по подписи/пакету и ожидает, что companion подписан
   Google-сертификатом; переподпись ломает проверки.
3. **Часы проверяют AppKey** = (packageName, SHA-1 сертификата) для каждого
   сообщения; при несовпадении молча дропают.
4. **GMS SmartDevice DirectTransfer / RestoreFlowActivity / Auth API проверяют
   подпись вызывающего приложения** (package + SHA-1), поэтому переподписанный
   Watch App не может пользоваться частью GMS API.

Ранние попытки (до этого репозитория):

- официальные APK + оригинальный `.cn`: pairing доходит до CN setup, но падает
  на `Unsupported step aawv`/несовместимом flow; GMS DirectTransfer отклоняется;
- transfer «глобальный → китайский аппарат»: `Migration status mismatch` (`isMigrating` mismatch),
  `Connection attempted from incorrect client`;
- rootless решение требует десятков патчей в обоих APK; готовый LSPosed-модуль
  `PixelWatchCnEnabler` требует root.

## 3. Итоговая архитектура обхода

### 3.1 Транспорт

Watch App общается с часами **через `.cn`**, а не через GMS:

- Watch App принудительно переведён в CN-режим (`tfg.b=true`, `aajv.b=true`),
  его GMS-клиент биндится к `com.google.android.wearable.app.cn` сервису
  `com.google.android.gms.wearable.service.WearableService`.
- `.cn` переподписан нашим ключом; его inner GMS-стек работает в процессе
  `com.google.android.gms.persistent` (UID `.cn`), обслуживает binder-вызовы,
  config-store, data items, backup.
- AppKey'и переписываются на официальные, чтобы часы принимали сообщения;
  для `/restore/*` используются разные ключи в зависимости от направления
  (GMS AppKey для запросов к watch restore service, `.cn` AppKey для входящих
  событий).

### 3.2 Setup-flow

- Watch App в CN-режиме по умолчанию выбрал бы `aauq.b` (CN minimal, без
  restore/аккаунтов) — это ломало restore.
- `aaua` переключён на `aauq.a` (global full flow, включает `PHONE_SWITCHING`,
  `GOOGLE_ACCOUNTS`, `RESTORE`, permissions, OTA). ToS-шаги отключены (`e()=
  false`), т.к. их API недоступен.
- `DataItemSyncEnabled=true` принудительно в обоих приложениях, чтобы
  циферблаты/батарея/состояние синхронизировались сразу.
- `.cn` ConfigBootstrap на случай пустой таблицы connection configs.

### 3.3 Аккаунт и OneGoogle

- GMS `Accounts ContentProvider`/`GoogleAuthUtil.requestGoogleAccountsAccess`
  отклоняют переподписанное приложение (`GoogleCertificatesRslt: not
  allowed`, `NEED_PERMISSION`, `DEVELOPER_ERROR`).
- Заменено:
  - `jvq.q/p`, `rsk.f`, `rtp.b` → `AccountManager.getAccountsByType("com.google")`;
  - `rsi.a` → `Boolean.TRUE` (обход `requestGoogleAccountsAccess`);
  - `vyl.b` → пустой успешный `AccountFeatures`;
  - `tyz.a` + `DevErrorGuard` → перехват `DEVELOPER_ERROR` (status 10).
- После этого Express Sign-In видит Google-аккаунт телефона и привязывает часы к
  аккаунту.

### 3.4 Восстановление из бэкапа (restore)

Два подхода:

1. **Официальный путь через GMS `RestoreFlowActivity`** — не работает для
   переподписанного Watch App: GMS проверяет SHA-1 сертификата (allowlist OEM
   companion) и пишет `Caller not verified as companion app, finishing.`
   → `RESTORE_ABORTED`.
   - **Обход:** прямой RPC из Watch App через `tbl` (`MessageClient`) + `.cn`,
     см. `docs/RESTORE_RPC.md` и `helper-src/`.
   - Проверено: `/restore/start_restore` доходит до часов за ~0.4 с, часы
     отвечают `08001003` (`status=3`), т.к. на часах нет Google-аккаунта.
2. **Рабочий путь для живого устройства:** сделать restore на **глобальном
   аппарате** официальным приложением (там real account transfer + GMS
   SmartSetup работают), затем выполнить **phone switching / transfer** на
   китайский аппарат. Часы переходят на китайский аппарат уже с аккаунтом и
   восстановленными данными.

### 3.5 Phone switching (глобальный → китайский аппарат)

Проверенные шаги:

1. На глобальном аппарате официальный Pixel Watch App: `Система → Перенос →
   Начать перенос` (Bluetooth не выключать).
2. На китайском аппарате Watch App: CDM discovery → выбираем часы → системный
   диалог разрешений CDM (`Разрешить...`, нужно прокрутить вниз) → Bluetooth
   pairing passkey (`Подключить` на телефоне + `Подтвердить` на часах в пределах
   ~6 сек; SSP timeout ~6.9 с, иначе `HCI_ERR_AUTH_FAILURE`).
3. `.cn`:
   - `PhoneSwitchingSetupStep` создаёт config Type=5 (`swi.i(5)`, `d(true)`);
   - `hbr.C` + `MigrationUtil` выставляет `m=true`, handshake проходит
     (`enablePhoneSwitching: true`, `Connection handshake complete`,
     `Control plane transport connected`);
   - account matching: `AccountMatchCtlr blockForMatching()` → watch отвечает
     списком аккаунтов → `Connection continuing unconditionally after account
     matching`, `Accounts Matched`, `onMigrationSucceeded`, `Connected`;
   - без патча `hbr` запуск `AccountMatchingActivity` из GMS падал
     `Permission Denial` из-за потери shared UID; после nop `startActivity`
     протокол отработал.
4. Watch App: `ExitSetupManager` получает finish OOBE; аккаунт привязывается
   (`AccountWatchLinkManager: Linked watch to account: peerId=e906f044,
   accountHash=<hash>`); данные синхронизируются (заряд, список циферблатов,
   `hasWatchFaceDrawable=true`).

### 3.6 Ложные состояния UI после перезапуска/выгрузки

- После force-stop/перезапуска Watch App показывал карточку «Часы не
  подключены / Часы ещё не готовы»: `ShowSetupPromptCard` видел
  `hasSetupFailed=true` → `lxq.b` (FAILED) → `FACTORY_RESET_WATCH`. Исправлено
  `ojz` → всегда `COMPLETED`.
- После выгрузки **обоих** приложений и запуска только Pixel Watch:
  `.cn` не запущен → `GmsClient: unable to connect ... API_UNAVAILABLE`;
  `WearInit` не находит config → `RootViewModel` считает `Paired watch: false`
  и открывает welcome/setup; синхронно приходит уведомление «настроить часы».
  - `CnStarter` в `DenaliApplication.onCreate` (ранний старт, до UI) и
    `RootActivity.onCreate`/`onResume` стартует `.cn`
    (`startService`; fallback `startActivity` LauncherActivity с action
    `pwcn.UNSTOP`, которая в `.cn` просто `finish()`);
  - `jgi.c` всегда сбрасывает setup-flow (`jgt.a`), поэтому даже если конфиг
    ещё не успел прийти, приложение остаётся на главном экране, а затем
    обновляется на «Подключено» после появления watch config.
  - Проверено cold-start с `am force-stop` обоих пакетов и после перезагрузки
    устройства (запуск только Watch App первым): UI показывает подключённые
    часы, заряд, `Циферблаты`, `Настройки`; persistent-процесс не падает.

## 4. Ключевые открытия reverse-engineering

- **AppKey**: package+SHA1; для v3-подписи runtime может использовать
  lineage-предка; нужные официальные SHA1 приведены в `PATCHES.md`.
- **GMS Wearable binder protocol**:
  - `hfbe` (`IWearableService`): `aH` tx 58 `sendMessage`, `aG` tx 59, `aI` tx 60;
  - `.cn` `grq` switch: 58→`ax`, 59→`aw`, 60→`ay`;
  - Watch App `tbl.D` → tx 58, `tbl.E` → tx 60, `tbl.B` → tx 12.
- **Restore RPC** (`docs/RESTORE_RPC.md`): `/restore/get_devices`,
  `/restore/start_key_recovery`, `/restore/start_restore`,
  `/restore/key_recovery_result`, `/restore/restore_finished`,
  `/restore/ready_to_restore`, `/restore/skip_restore`,
  `/restore/abort_key_recovery`.
- **Почему restore на часах требует аккаунт**: watch-side
  `RestoreWearListenerChimeraService` → `heez.a(context, accountName)` →
  `bedq.a(context)` → `AccountManager` accounts; без аккаунта
  `start_restore` возвращает status=3 `accountName in start_restore request not
  found`.
- **Почему account matching требует запуска Activity**: `hbr` сначала вызывает
  `hdd.t("loading_fragment", ...)` → `AccountMatchingActivity` в GMS; при
  потере shared UID `.cn` получает `Permission Denial` (Activity exported=false).
  Сам протокол account matching общается сообщениями `ACCOUNT_MATCHING` через
  транспорт `.cn` и может завершиться без Activity.

## 5. Ограничения/нерешённые вопросы

- Прямой restore RPC не доведён до конца на часах без аккаунта (сейчас
  используется restore на глобальном аппарате + transfer). Если аккаунт на часах уже есть, проверить
  end-to-end (в т.ч. code==2 vs 1, Wi‑Fi sync).
- `WatchSetupStatus` в логах всё ещё `not FINISHED`; UI-карточка убрана
  патчем, но часть фоновых проверок может считать setup незавершённым.
- Fitbit/eSIM/Play Integrity — серверные ограничения.
- На CN ROM возможны убийства `.cn` системными энергосейверами: whitelist
  `deviceidle`/standby bucket и разрешение «Без ограничений» в настройках
  батареи; после перезагрузки/выгрузки `.cn` помогает `CnStarter`.
- После установки/обновления `.cn` Watch App сам его будит (`CnStarter`), но
  если `.cn` был force-stopped и разрешение «Открывать всегда» не выдано,
  возможен системный запрос на открытие Wear OS — один раз нажать
  «Открывать всегда».
