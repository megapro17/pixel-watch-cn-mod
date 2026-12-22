# Troubleshooting: логи → причины → решение

Таблица составлена по реальным логам устройств. Не все логи означают ошибку
мода: часть — следствие переподписи/CN ROM.

## 1. Установка/запуск

| Лог/симптом | Причина | Что делать |
|---|---|---|
| `INSTALL_FAILED_ABORTED: User rejected permissions` | На CN ROM установка через adb показывает системный диалог подтверждения | Подтвердить диалог на экране (или UI-автоматизацией: `uiautomator dump` + `input tap`); проверить, что экран разблокирован |
| `Failed to load profile ... base.apk.prof: The profile does not match the APK` | Старый dexopt-профиль после пересборки dex | Безвредно; установка прошла. Проверить sha256 установленного APK |
| `NoClassDefFoundError: Lpwcn/RestoreRpcProbe` / `Invalid or truncated dex file ... classes5.dex` | Битый `classes5.dex` (ошибка smali или stale dex) | Удалить `work/watch/build/apk/classes*.dex`, исправить smali/BUILD, пересобрать, проверить magic `64 65 78 0a` |
| `Failed to find provider info ...prefs` / `FATAL EXCEPTION ... EphemeralProcessProvider` при запуске `.cn` | Особенность запуска `.cn` после модификации/пересборки контейнера | Не запускать `.cn` UI как основной; он нужен как фоновый сервис. Watch App сам поднимает его через `CnStarter` |
| `ChimeraApkLoader: Config is out of date ... ContainerApk has been modified` | Пересобранный `.cn` APK | Ожидаемо; на работу сервиса после прогрева не влияет (проверено) |

## 2. WearableService/транспорт

| Лог/симптом | Причина | Решение |
|---|---|---|
| `Wear is not available on this device: UNSUPPORTED_PLATFORM` | GMS WearableService отключён на CN ROM | Watch App должен идти в `.cn` CN-режим (`tfg.b=true`, `aajv.b=true`) |
| `GmsClient: unable to connect to service: com.google.android.gms.wearable.BIND on com.google.android.wearable.app.cn` | `.cn` не запущен/stopped; Watch App стартовал раньше | Запустить `.cn`/дать `CnStarter` стартовать service; в финальном билде Watch App делает это сам из `RootActivity` |
| `Wearable.API is not available ... API_UNAVAILABLE` | То же, GMS-клиент не забиндился к `.cn` | Проверить, что `.cn` не force-stopped; проверить `CnStarter` и `LauncherActivity` action `pwcn.UNSTOP` |
| `RPCs to node '...' are not allowed for '...'` | `hfv.n`/allowlist не пропускает RPC | Проверить AppKey/`hfv`/`gtg`/`ewu`/`hpo` патчи |
| `Mismatched certificate: AppKey[...]` (на часах) | Неверный AppKey | Проверить `AppKeyPatcher.rewrite`/`restoreKey`/`incomingKey` и SHA1 в `OUR_SHA1` |
| `rzu: 10: SecurityException: GoogleCertificatesRslt: not allowed` | GMS проверяет подпись | Патчи `rsi`, `vyl`, `DevErrorGuard`, `.cn` `gtg/ewu/hpo` |
| `PhotoSyncStartListener: WatchSetupStatus ... is not FINISHED` | Setup status не сохранился как FINISHED | UI-карточка убрана `ojz`; для фотосинка — отдельный патч источника статуса (не сделан) |

## 3. Setup/аккаунт

| Лог/симптом | Причина | Решение |
|---|---|---|
| `[ExpressSignInListener] Account <id> does not exist` | `requestGoogleAccountsAccess` вернул NEED_PERMISSION | `rsi.a` → TRUE |
| `[GoogleAuthUtil] error status:NEED_PERMISSION with method:requestGoogleAccountsAccess` | GMS auth | То же |
| `W/PWCN: Intercepted DEVELOPER_ERROR (status 10) in failure handler` | Сработал `DevErrorGuard` | Нормально; значит ошибка перехвачена |
| Спиннер после выбора аккаунта | `vyl.b()`/GMS account features падает | Патч `vyl.b` → пустой успешный features |
| `Unsupported step aawv` (на старых билдах) | CN setup flow/несовместимый шаг | Использовать global flow `aauq.a` (`FlowPolicy.useGlobalFlow()=false`) + ToS off |
| `RestoreSetupStep: Skipped: Restore is disabled` | `getRestoreSupported=false` (Phenotype) | `.cn kjy.b=true` |
| `Caller not verified as companion app, finishing.` / `RESTORE_ABORTED` | GMS `RestoreFlowActivity` проверяет SHA-1 | Прямой RPC (см. `RESTORE_RPC.md`) или restore на глобальном аппарате + transfer |
| `accountName in start_restore request not found` / status=3 | На часах нет Google-аккаунта | Сделать restore/account transfer на глобальном аппарате, затем transfer |
| `[AccountWatchLinkManager] gaiaAccountName is null` | Аккаунт ещё не загружен/не привязан | Подождать/выбрать аккаунт в bottom sheet «Продолжить»; проверить `rsk/rtp` |

## 4. Phone switching / transfer

| Лог/ошибка | Причина | Решение |
|---|---|---|
| `Migration status mismatch between watch and phone` / `isMigrating state mismatch` | Локальный config.m=false, часы шлют true | `.cn hzx.O=true`, `hbr.C` + `MigrationUtil` (config Type=5) |
| `Connection attempted from incorrect client` | То же/mismatch handshake | То же |
| `ERROR_BLUETOOTH_BOND_FAILED` / `HCI_ERR_AUTH_FAILURE` | Не подтвердили passkey на телефоне/часах в пределах ~6 сек | Нажать «Подключить» на телефоне и «Подтвердить» на часах быстро (SSP timeout ~6.9 с) |
| `Failed to find device: user_rejected` / `User denied CDM association` | Не подтвердили CDM-диалог разрешений | На диалоге CDM прокрутить вниз и нажать «Разрешить» |
| `Permission Denial: starting Intent { ... AccountMatchingActivity }` + бесконечный retry | `.cn` потерял shared UID с GMS; Activity exported=false | В `.cn hbr` заменить `startActivity` на `nop` (§1.8 PATCHES) |
| `onMigrationSucceeded` не наступает | Смотри предыдущие строки (mismatch/account matching/Activity) | Проверить `Wear_Transport`/`AccountMatchCtlr` |
| После transfer UI: `FACTORY_RESET_WATCH` / «Часы не подключены» | `hasSetupFailed=true` в `ShowSetupPromptCard` | `ojz` → COMPLETED |
| После force-stop обоих и запуска Watch App открывается мастер настройки | `.cn` не запущен + `RootViewModel` увидел `Paired watch=false` | `CnStarter` + `jgi.c` always reset setup-flow |
| После запуска `.cn` ничего не происходит / приложение не найдено | Возможен системный запрос CN ROM «Открывать всегда» | Выдать разрешение один раз |

## 5. Полезные команды

```bash
# текущий фокус/UI
adb shell 'dumpsys window | grep -E "mCurrentFocus|mFocusedApp"'
adb shell 'uiautomator dump /sdcard/ui.xml >/dev/null 2>&1; cat /sdcard/ui.xml'

# логи нужных тегов
adb logcat -d -v time | grep -aE 'WearableService|WearableConn|Wear_Transport|WearCompanion|WearSetup|WearInit|Pwcn|FATAL|AndroidRuntime'

# проверить, что .cn сервис поднялся
adb shell 'ps -A | grep -E "wearable.app.cn|wear.companion"'
adb shell 'dumpsys activity services com.google.android.wearable.app.cn | grep -E "ServiceRecord|app="'

# проверить установленные версии/хеши
adb shell 'pm path com.google.android.wearable.app.cn'
adb shell 'pm path com.google.android.apps.wear.companion'
```

## 6. Ожидаемые «безвредные» сообщения

- `PackageVerificationRslt: not allowed: pkg=com.google.android.apps.wear.companion...`
  — GMS не доверяет переподписанному пакету; мод обходит нужные места, остальные
  фоновые логи можно игнорировать.
- `GIL rzu: 31002: Caller is restricted` — Clearcut/аналитика GMS.
- `SmartDevice ... callingPackage ... is not authorized` — GMS DirectTransfer
  отклоняет переподписанный Watch App; для transfer/аккаунта используется обход
  или глобальный аппарат.
- `Failed to find provider info for <BT MAC>` — безвредно (Android provider).
- `PhotoSyncStartListener ... not FINISHED` — см. ограничения.
