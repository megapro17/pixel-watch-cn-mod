# Готовые smali-хелперы

Здесь лежат добавленные классы `pwcn/*` в том виде, в котором они входят в
финальную сборку. Их можно копировать в соответствующие dex-папки
декодированного дерева:

- `wearos/pwcn/*` → `work/wearos/smali/pwcn/`
- `watch/pwcn/*` → `work/watch/smali_classes5/pwcn/`

Точные хуки в существующих классах (`hpo.ay`, `hbg.e`, `hbr`, `gni`,
`xhy.a`, `DenaliApplication`, `RootActivity`, `jgi.c`, `ojz` и т.д.) и
обоснование каждого патча — в `docs/PATCHES.md`. Java-хелперы для
`classes6.dex` — в `helper-src/`, инструкция сборки — в `docs/BUILD.md`.
