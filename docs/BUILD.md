# Сборка, подпись, установка

## 1. Окружение

Удобнее всего собирать в отдельном контейнере/окружении с инструментами:

- `apktool` 2.7.0-dirty
- `jadx` `/opt/jadx/bin/jadx`
- JDK 25 (`JAVA_HOME=/opt/jdk25`)
- `dx` `/usr/lib/android-sdk/build-tools/debian/dx` (dalvik-exchange 1.16)
- `keytool`, `apksigner` (при необходимости)
- `uber-apk-signer-1.3.0.jar` (скачать отдельно; путь ниже обозначен как
  `/path/to/uber-apk-signer-1.3.0.jar`)

Структура проекта:

```
original/           оригинальные APK (не коммитятся)
work/wearos/        apktool-дерево .cn
work/watch/         apktool-дерево Watch App
work/manifests/     патченные бинарные AndroidManifest.xml
build/apk?          см. build/
build/unsigned/     repacked unsigned APK
build/signed/       подписанные APK
build/helper.dex    dex из helper-src для classes6.dex Watch App
keys/               keystore + пароль (не коммитятся)
```

## 2. Первичное декодирование

```bash
apktool d -f original/WearOS_China_2.68.201.724051215.le.apk -o work/wearos
apktool d -f original/GooglePixelWatch_5.2.0.1030635967.apk -o work/watch
```

Манифесты после декодирования лежат в `work/wearos/AndroidManifest.xml` и
`work/watch/AndroidManifest.xml`. Для repack используется **бинарный**
патченный манифест; в проекте он лежит в `work/manifests/`.

## 3. Патчи

Базовые/расширенные патчи:

```bash
cd /path/to/pixel-watch-mod   # корень проекта
python3 scripts/apply_patches.py
python3 scripts/apply_extra_patches.py
```

Скрипты используют `scripts/patchlib.py`:
- `find_smali` — поиск класса по строковым якорям с fallback;
- `find_method` / `replace_method` — замена метода по сигнатуре/якорям;
- `move_to_dex` — перенос класса в `smali_classes5` (лимит method_ids);
- при несовпадении якорей скрипт падает с ошибкой (не молча портит APK).

**Важно:** `apply_patches.py` + `apply_extra_patches.py` не покрывают часть
финальных ручных правок (restore/transfer/cold-start). Их полный список с
точными методами/маркерами — в `docs/PATCHES.md`. Готовые добавленные классы
лежат в `patches/smali/...`; при обновлении версии их можно копировать в
дерево и применять хуки по документации.

## 4. Манифест: GET_ACCOUNTS

```bash
python3 scripts/axml_add_permission.py \
  original/<orig>.apk android.permission.GET_ACCOUNTS \
  work/manifests/<app>-AndroidManifest.xml
```

## 5. Сборка dex (apktool с ожидаемой ошибкой aapt2 link)

Ресурсы НЕ пересобираем: нам нужны только `classes*.dex` из
`work/<app>/build/apk/`.

```bash
rm -f work/<app>/build/apk/classes*.dex
apktool b --use-aapt2 work/<app> -o /tmp/x.apk || true
```

`aapt2 link` на ресурсах оригинального Google APK ожидаемо падает (private
resources и т.п.). **Это нормально.** Но smali-компиляция должна пройти
успешно. Проверить:

```bash
ls -l work/<app>/build/apk/classes*.dex
for f in work/<app>/build/apk/classes*.dex; do
  magic=$(od -An -t x1 -N4 "$f" | tr -d ' \n')
  [ "$magic" = "6465780a" ] || { echo "BAD DEX $f"; exit 1; }
done
```

Если smali упал (например, `Exception occurred while writing code_item`),
apktool может оставить нулевой/битый dex или старый файл — обязательно
проверять magic `64 65 78 0a` и пересобирать **все** dex после `rm -f`.
В Watch App **обязательно** удалять `classes5.dex` перед сборкой, если
менялись классы в `smali_classes5` (иначе можно получить stale/битый dex).

Для Watch App после сборки скопировать helper:

```bash
cp build/helper.dex work/watch/build/apk/classes6.dex
```

## 6. Сборка helper `classes6.dex`

`helper-src/` содержит Java-классы для restore RPC:

- `PwcnRestoreController.java`
- `PwcnRestoreCallback.java`
- `PwcnKeyReceiver.java`
- `stubs/` — заглушки для классов приложения (`xia`, `aijs`, `tbl`, `rzz`,
  `sup`, `suv`, `xhq`, `aidf`, `pwcn.RestoreRpcProbe`).

Сборка через javac + dx:

```bash
CP=/usr/share/java/com.android.android-23.jar
rm -rf build/stub-classes build/helper-classes build/helper.dex
mkdir -p build/stub-classes build/helper-classes

# stub-классы
javac -source 8 -target 8 -cp "$CP" -d build/stub-classes \
  $(find helper-src/stubs -name '*.java')

# java-хелперы
javac -source 8 -target 8 -cp "$CP:build/stub-classes" \
  -d build/helper-classes \
  helper-src/PwcnRestoreController.java \
  helper-src/PwcnRestoreCallback.java \
  helper-src/PwcnKeyReceiver.java

# dex
/usr/lib/android-sdk/build-tools/debian/dx \
  --dex --output=build/helper.dex build/helper-classes
```

Требуется, чтобы stub-классы повторяли нужные сигнатуры obfuscated-классов
приложения (`tbl.D(String,String,byte[])Lsup;`, `tbl.E(...,MessageOptions)Lsup;`
и т.д.). При обновлении версии Watch App проверить, что these signatures не
изменились; иначе поправить `helper-src/stubs` и пересобрать.

## 7. Repack без пересборки ресурсов

`scripts/repack_apk.py` берёт оригинальный zip APK, заменяет в нём
`AndroidManifest.xml` на патченный бинарный и `classes*.dex` на собранные,
оставляя `resources.arsc`/`res`/`assets` оригинальными.

```bash
python3 scripts/repack_apk.py \
  original/WearOS_China_2.68.201.724051215.le.apk \
  work/manifests/wearos-AndroidManifest.xml \
  work/wearos/build/apk \
  build/unsigned/wearos-unsigned.apk

python3 scripts/repack_apk.py \
  original/GooglePixelWatch_5.2.0.1030635967.apk \
  work/manifests/watch-AndroidManifest.xml \
  work/watch/build/apk \
  build/unsigned/watch-unsigned.apk
```

Скрипт печатает список заменённых файлов и размер.

## 8. Подпись

Пароль и alias брать из `keys/credentials.txt` (не выводить в лог/чат!):

```bash
KS=$(grep '^ANDROID_KEYSTORE_PASS=' keys/credentials.txt | cut -d= -f2-)
ALIAS=$(grep '^ANDROID_ALIAS_NAME=' keys/credentials.txt | cut -d= -f2-)

java -jar /path/to/uber-apk-signer-1.3.0.jar \
  -a build/unsigned/wearos-unsigned.apk \
  --ks keys/pixelwatch-cn.p12 --ksAlias "$ALIAS" \
  --ksPass "$KS" --ksKeyPass "$KS" --allowResign \
  --out build/signed

java -jar /path/to/uber-apk-signer-1.3.0.jar \
  -a build/unsigned/watch-unsigned.apk \
  --ks keys/pixelwatch-cn.p12 --ksAlias "$ALIAS" \
  --ksPass "$KS" --ksKeyPass "$KS" --allowResign \
  --out build/signed
```

Выходные файлы: `build/signed/wearos-aligned-signed.apk`,
`build/signed/watch-aligned-signed.apk` (+ `.idsig`).

Проверка подписи/хешей:

```bash
sha256sum build/signed/*.apk
keytool -printcert -jarfile build/signed/wearos-aligned-signed.apk | head
```

## 9. Установка на китайский аппарат

ADB по Wi‑Fi/USB (серийник смотреть в `adb devices -l` / `adb mdns services`):

```bash
ADB=<ip:port|serial>

# на части CN ROM установка через pm/adb показывает системный диалог
# подтверждения («Продолжить установку» / «Установить») — подтвердить вручную
# или использовать UI-автоматизацию (uiautomator dump + input tap).
adb -s "$ADB" install -r build/signed/wearos-aligned-signed.apk
adb -s "$ADB" install -r build/signed/watch-aligned-signed.apk
```

На некоторых CN ROM (OriginOS/HyperOS/ColorOS и др.) требуется подтвердить системный
диалог установки на экране. Предупреждение dexopt `The profile does not match
 the APK` безвредно: установка проходит, проверить sha256 установленного APK:

```bash
adb -s "$ADB" shell pm path <package>
adb -s "$ADB" shell sha256sum <path>
```

При обновлении с тем же keystore данные/аккаунт сохраняются (`pm install -r`).

Разрешения (после установки/обновления проверить):

```bash
for p in com.google.android.wearable.app.cn com.google.android.apps.wear.companion; do
  for perm in android.permission.POST_NOTIFICATIONS \
      android.permission.ACCESS_FINE_LOCATION \
      android.permission.ACCESS_COARSE_LOCATION \
      android.permission.ACCESS_BACKGROUND_LOCATION \
      android.permission.BLUETOOTH_CONNECT \
      android.permission.BLUETOOTH_SCAN \
      android.permission.BLUETOOTH_ADVERTISE \
      android.permission.NEARBY_WIFI_DEVICES \
      android.permission.READ_SMS \
      android.permission.READ_CALENDAR \
      android.permission.READ_CALL_LOG \
      android.permission.READ_CONTACTS \
      android.permission.READ_PHONE_STATE \
      android.permission.SEND_SMS \
      android.permission.CALL_PHONE \
      android.permission.ANSWER_PHONE_CALLS \
      android.permission.CAMERA \
      android.permission.ACTIVITY_RECOGNITION; do
    adb -s "$ADB" shell pm grant "$p" "$perm" 2>/dev/null || true
  done
  adb -s "$ADB" shell cmd deviceidle whitelist +"$p" >/dev/null 2>&1 || true
  adb -s "$ADB" shell cmd standby set-bucket --user 0 "$p" 5 >/dev/null 2>&1 || true
done
```

Настройки CN ROM для стабильности: разрешить автозапуск/работу в фоне для обоих
приложений, батарея «Без ограничений»; в `deviceidle whitelist` добавить оба.

## 10. Проверка после установки

```bash
# .cn service и Watch App реально работают
adb logcat -d -v time | grep -aE 'WearableService|WearableConn|WearableService: sendRequest|WearCompanion.*(RootViewModel|Paired watch|Reset setup)|PwcnCN'

# холодный запуск после выгрузки обоих
adb shell 'am force-stop com.google.android.wearable.app.cn; am force-stop com.google.android.apps.wear.companion; sleep 1; am start -n com.google.android.apps.wear.companion/.core.application.RootActivity'
sleep 8
adb shell 'uiautomator dump /sdcard/ui.xml >/dev/null 2>&1; cat /sdcard/ui.xml' | grep -o 'Подключено\|Циферблаты\|Настройки' | sort -u
```

Ожидаемо: `Подключено`, заряд, `Циферблаты`, `Настройки`, в логах
`Found watch config`, `WearableConn: Connected`, нет FATAL.

## 11. Диагностика/частые грабли

- `apktool b --use-aapt2` выводит кучу ошибок `aapt2 link` — это нормально,
  проверять только dex.
- Если Watch App падает с `NoClassDefFoundError: Lpwcn/RestoreRpcProbe;` или
  `Failed to open dex file ... classes5.dex: Invalid or truncated dex file`:
  битый `classes5.dex` (обычно из-за ошибки smali/неудачного build). Удалить
  `work/watch/build/apk/classes*.dex`, исправить smali, пересобрать, проверить
  magic; в `CnStarter` нельзя использовать `goto` на метку внутри/вне
  try-catch некорректно — держать try/catch в отдельном методе.
- Если Watch App не стартует после установки APK — проверить
  `adb logcat -d | grep -A20 'FATAL EXCEPTION'`.
- `am force-stop` обоих приложений + запуск Watch App: в финальном билде
  должен сработать `CnStarter` и `jgi` (см. `PATCHES.md` §2.18–2.19). Если
  `.cn` не поднимается, возможен системный запрос «Открывать всегда» —
  выдать разрешение один раз.
- Не пересобирать ресурсы: `normalize_resources.py`/aapt2 link не нужны и
  ломают Google resources.
