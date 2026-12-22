# Источники и благодарности

- [`chenrunjiang/pixel-watch-cn`](https://github.com/chenrunjiang/pixel-watch-cn) —
  документация по блокировкам Pixel Watch на китайских прошивках (docs 01–04):
  `UNSUPPORTED_PLATFORM`, signature trust/AppKey, pairing/migration, идея
  rootless-патчинга `.cn` + Pixel Watch App. Fitbit Bridge (docs 05) в этот
  проект не входит.
- [`XZto502/PixelWatchCnEnabler`](https://github.com/XZto502/PixelWatchCnEnabler) —
  идеи обхода CN-проверок (оригинальный LSPosed-модуль требует root; здесь
  использованы только как ориентир по проверкам, без кода модуля).
- `uber-apk-signer`, `apktool`, `smali/baksmali`, `jadx`, Android SDK build-tools
  (`dx`/`aapt2`) — инструменты сборки/анализа.

Оригинальные APK принадлежат Google; они не распространяются в этом репозитории.
Все патчи в репозитории — результат собственного статического и динамического
анализа для личного использования на собственных устройствах.
