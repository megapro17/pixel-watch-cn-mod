# Pixel Watch CN mod — rootless мод Pixel Watch App + Wear OS China для китайских прошивок

Проект позволяет без root использовать часы **Wear OS (Pixel Watch)** на
китайском аппарате (CN ROM: OriginOS/HyperOS/ColorOS и др.) с китайской версией приложения
`com.google.android.wearable.app.cn` вместо недоступного GMS WearableService.

Основано на исследованиях `chenrunjiang/pixel-watch-cn` (docs 01–04) и идеях
`XZto502/PixelWatchCnEnabler`; Fitbit Bridge (docs 05) в этот билд не входит.

> ⚠️ **Ключевой факт:** APK переподписаны **собственным ключом**. Официальные
> обновления из Play Store поверх них не установятся. Ключ `keys/pixelwatch-cn.p12`
> и пароль из `keys/credentials.txt` — обязательный секрет для всех будущих
> обновлений мода; в репозиторий они не входят. Пароль/ключ необходимо хранить
> в менеджере паролей и на двух холодных носителях.

## Готовые APK (Release v1.0.0)

| Приложение | Пакет | Версия | SHA-256 |
|---|---|---|---|
| Wear OS by Google (CN) | `com.google.android.wearable.app.cn` | `2.68.201.724051215.le` (vc `765295463`) | `c9b95dc9abe5428638ad56fc06e1bbe958bc208f292879f80826b7ae25a8df2a` |
| Google Pixel Watch | `com.google.android.apps.wear.companion` | `5.2.0.1030635967` (vc `331805907`) | `d5124c13c06ffb229b1f188eba530b0e5cc91046a8f29efd3c40c131a1c4b67c` |

Оба APK подписаны одним PKCS12-ключом сгенерированным локально ключом (alias `pixelwatch-cn`):

- SHA-1: `B9:A1:E0:A4:5F:D7:63:17:30:63:9F:0C:8A:35:61:6E:12:0D:A9:C2`
- SHA-256: `75:E9:A2:79:A7:1B:11:B7:33:23:C0:8F:50:A5:F3:D9:99:6E:14:19:54:D0:0A:EC:F9:86:D8:C4:C4:0D:3F:B5`

Финальные APK загружаются в GitHub Releases (в git они не коммитятся).

## Документация

- [`docs/PATCHES.md`](docs/PATCHES.md) — **полный перечень всех патчей**:
  файл, метод, что было/стало, зачем нужен, по каким строкам/якорям искать при
  обновлении версии APK.
- [`docs/PROCESS.md`](docs/PROCESS.md) — хронология проекта, найденные причины
  блокировок, архитектура обхода, что проверено на реальных устройствах.
- [`docs/RESTORE_RPC.md`](docs/RESTORE_RPC.md) — reverse-engineering restore
  протокола GMS и реализация прямого restore-RPC через `.cn` + Watch App.
- [`docs/BUILD.md`](docs/BUILD.md) — сборка dex, repack без пересборки ресурсов,
  подпись, сборка helper `classes6.dex`, установка на CN ROM, проверка хешей.
- [`docs/UPDATE_GUIDE.md`](docs/UPDATE_GUIDE.md) — пошаговое руководство для
  следующей модели/разработчика: как перенести патчи на новую версию APK и не
  потратить токены на повторное исследование.
- [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) — таблица ошибок из логов
  и их причин/решений.
- [`docs/CREDITS.md`](docs/CREDITS.md) — источники и вдохновение.
- [`docs/IMPROVEMENTS.md`](docs/IMPROVEMENTS.md) — что ещё можно улучшить в патчах и приоритеты.

## Состав репозитория

```
README.md
docs/                         подробная документация
helper-src/                   Java-хелперы для classes6.dex (прямой restore RPC)
patches/smali/                готовые smali-хелперы pwcn/* (для справки/копирования)
scripts/
  patchlib.py                 семантический поиск классов/методов + move_to_dex
  apply_patches.py            базовые патчи .cn + Watch App
  apply_extra_patches.py      дополнительные патчи (restore/data item/ToS/и т.д.)
  axml_add_permission.py      добавление GET_ACCOUNTS в бинарный AndroidManifest
  normalize_resources.py      нормализация resources.arsc при необходимости
  repack_apk.py               замена только dex + AndroidManifest в оригинальном APK
```

Полный список ручных патчей (финальная стадия restore/transfer/cold-start)
описан в `docs/PATCHES.md`; `apply_patches.py` + `apply_extra_patches.py`
покрывают базовую часть, а финальные правки внесены в smali-деревья и
задокументированы построчно. В `patches/smali/` лежат готовые добавленные
классы, которые можно копировать в декодированное дерево.

## Что умеет мод (проверено на реальных устройствах)

- Pixel Watch App работает в CN-режиме через `.cn` вместо `GMS WearableService`
  (`UNSUPPORTED_PLATFORM` обойдён).
- Первичная настройка на **глобальном аппарате** официальным приложением (включая
  реальный перенос Google-аккаунта и restore из облачного бэкапа), затем
  **phone switching / transfer** на китайский аппарат.
- Phone switching на китайском аппарате: CDM-ассоциация, Bluetooth-бонд, handshake Type=5,
  account matching, `onMigrationSucceeded`, `Connected`.
- Watch App видит часы, заряд, циферблаты, синхронизирует data items, привязывает
  часы к аккаунту (`Linked watch to account`).
- Холодный запуск после `force-stop` обоих приложений: Watch App сам поднимает
  `.cn` (`CnStarter`), не показывает мастер настройки заново (`RootViewModel`
  всегда сбрасывает setup-flow), и через ~0.2–1 с показывает подключённые часы.

## Известные ограничения

- **Прямой restore на китайском аппарате без аккаунта на часах** не работает: watch-side GMS
  restore требует реальный `Account` в `AccountManager` часов; телефонный
  `aavz.o`-bypass обманывает только приложение. Рабочий путь — restore на
  глобальном аппарате + phone switching; либо, если аккаунт уже есть на
  часах, прямой RPC-контроллер (`helper-src/`) технически доходит до часов, но
  требует доработки (см. `docs/RESTORE_RPC.md`).
- Fitbit OAuth: `UnregisteredOnApiConsole` — серверная проверка SHA-1/пакета
  Google, не исправляется локально.
- Play Integrity в Watch App (`kjd.a`) возвращает локальный фейковый токен
  `pwcn-integrity-bypass`; серверные проверки (Fi/eSIM) его не примут.
- На часах нет root/ADB в этом сценарии; GMS на часах и телефоне не патчится.
- `PhotoSyncStartListener` всё ещё может писать `WatchSetupStatus ... is not FINISHED`
  (ложная карточка отключена, но фотосинк может быть ограничен).
- `hbr`-обход account matching работает для совпадающих аккаунтов телефона/часов;
  если аккаунты разные, сценарий не проверялся.
- После установки `.cn` на китайском аппарате его нужно хотя бы раз запустить/разбудить
  (`LauncherActivity`/`CnStarter`), иначе `GmsClient` не забиндится к stopped
  package; в финальном Watch App это делает `CnStarter` автоматически.

## Быстрая установка

```bash
# APK лежат в GitHub Releases; установка через adb (на некоторых CN ROM
# потребуется подтвердить системный диалог установки на экране):
adb install -r wearos-aligned-signed.apk
adb install -r watch-aligned-signed.apk

# выдать runtime-разрешения (подробнее — docs/BUILD.md)
adb shell pm grant com.google.android.wearable.app.cn android.permission.BLUETOOTH_SCAN
# ...
```

## Лицензия / ответственность

Личный экспериментальный мод для собственных устройств. Оригинальные APK
принадлежат Google; мод не распространяет оригиналы и не содержит ключей подписи.
Использование может нарушать условия Google/Wear OS и лишить части сервисов.
