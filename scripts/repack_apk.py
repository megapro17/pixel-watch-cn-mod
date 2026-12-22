#!/usr/bin/env python3
"""Repack original APK with recompiled dex files and patched binary AndroidManifest.xml.

Resources and assets are preserved byte-for-byte from the original APK; only dex files and
AndroidManifest.xml are replaced, and old JAR/v1 signature files are omitted.
"""
from pathlib import Path
import sys
import zipfile

SKIP_PREFIX = "META-INF/"
SIG_EXTS = (".SF", ".RSA", ".DSA", ".EC", ".MF")


def is_old_signature(name):
    if not name.startswith(SKIP_PREFIX):
        return False
    if name.startswith("META-INF/services/") or name.startswith("META-INF/com/") or name.startswith("META-INF/kotlin"):
        return False
    up = name.upper()
    return any(up.endswith(ext) for ext in SIG_EXTS)


def main():
    original, manifest_path, dex_dir, out_path = map(Path, sys.argv[1:5])
    dex_replacements = {p.name: p for p in sorted(dex_dir.glob("classes*.dex"))}
    if not dex_replacements:
        raise SystemExit(f"no classes*.dex in {dex_dir}")
    manifest_bytes = manifest_path.read_bytes()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    replaced = []
    with zipfile.ZipFile(original) as zin, zipfile.ZipFile(out_path, "w") as zout:
        for info in zin.infolist():
            name = info.filename
            if is_old_signature(name):
                continue
            data = zin.read(name)
            if name == "AndroidManifest.xml":
                data = manifest_bytes
                replaced.append(name)
            elif name in dex_replacements:
                data = dex_replacements[name].read_bytes()
                replaced.append(name)
            zi = zipfile.ZipInfo(name, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zi.internal_attr = info.internal_attr
            zi.create_system = info.create_system
            zout.writestr(zi, data)
        # If original had fewer dex files than compiled (unlikely), append extras.
        existing = set(zin.namelist())
        for name, p in dex_replacements.items():
            if name not in existing:
                zout.writestr(name, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
                replaced.append(name)
    print(f"repacked {out_path} ({out_path.stat().st_size} bytes), replaced: {', '.join(replaced)}")


if __name__ == "__main__":
    main()
