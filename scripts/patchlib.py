#!/usr/bin/env python3
"""Small semantic-locator helpers for smali patch scripts.

Goal: prefer locating classes/methods by stable string literals or code patterns
over hardcoded obfuscated names, while keeping exact-name fallbacks for versions
where anchors change.
"""
from pathlib import Path
import re

_TEXT_CACHE = {}


def _smali_dirs(app_dir):
    return sorted([d for d in Path(app_dir).glob("smali*") if d.is_dir()])


def _files(app_dir):
    app = str(Path(app_dir).resolve())
    if app not in _TEXT_CACHE:
        out = []
        for d in _smali_dirs(app_dir):
            for p in sorted(d.rglob("*.smali")):
                out.append((p, p.read_text(encoding="utf-8", errors="ignore")))
        _TEXT_CACHE[app] = out
    return _TEXT_CACHE[app]


def reset_cache():
    _TEXT_CACHE.clear()


def iter_methods(text):
    """Yield (start, end, signature_line) for all non-abstract methods."""
    for m in re.finditer(r"(?m)^\.method [^\n]+", text):
        start = m.start()
        end = text.find(".end method", start)
        if end == -1:
            continue
        end += len(".end method")
        yield start, end, text[start:m.end()]


def find_smali(app_dir, anchors=(), fallback=None, desc=""):
    """Locate a smali file containing all anchor substrings.

    If none/multiple match, use fallback path relative to app_dir.
    """
    anchors = list(anchors)
    matches = [(p, t) for p, t in _files(app_dir) if all(a in t for a in anchors)]
    if len(matches) == 1:
        return matches[0][0]
    if fallback:
        fb = Path(app_dir) / fallback
        if fb.exists():
            for p, _ in matches:
                if p.resolve() == fb.resolve():
                    return fb
            if not matches:
                return fb
    if len(matches) > 1:
        # deterministic preference: smallest matching file (usually the real class,
        # not a giant merged synthetic class)
        matches.sort(key=lambda x: (len(x[1]), str(x[0])))
        print(f"[locator] {desc}: {len(matches)} matches for {anchors}, using {matches[0][0]}")
        return matches[0][0]
    raise RuntimeError(f"{desc}: no smali file matches {anchors} and fallback {fallback} missing")


def find_smali_by_class_desc(app_dir, desc):
    """Resolve e.g. Lfoo/bar; to its smali file if present."""
    rel = desc[1:-1] + ".smali" if desc.startswith("L") and desc.endswith(";") else None
    if not rel:
        return None
    for d in _smali_dirs(app_dir):
        p = d / rel
        if p.is_file():
            return p
    return None


def find_method(text, anchors=(), signature=None, desc=""):
    """Find a method block containing all anchors, or fallback exact signature line."""
    methods = list(iter_methods(text))
    if anchors:
        matches = [(s, e, sig) for s, e, sig in methods if all(a in text[s:e] for a in anchors)]
        if len(matches) == 1:
            return matches[0]
        if signature:
            for s, e, sig in matches:
                if sig == signature:
                    return (s, e, sig)
        if len(matches) > 1:
            raise RuntimeError(f"{desc}: {len(matches)} methods match {anchors}")
        # no anchor match -> fall through to exact signature fallback
    if signature:
        for s, e, sig in methods:
            if sig == signature:
                return (s, e, sig)
    raise RuntimeError(f"{desc}: method not found (anchors={anchors!r}, signature={signature!r})")


def replace_method(path, new_method_lines, anchors=(), signature=None, desc=""):
    """Replace the located method with the given complete method text (without .method line)."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    start, end, sig_line = find_method(text, anchors=anchors, signature=signature, desc=desc)
    body = sig_line + "\n" + "\n".join(new_method_lines).rstrip("\n") + "\n.end method"
    p.write_text(text[:start] + body + text[end:], encoding="utf-8")
    print(f"[+] {desc} ({p.name})")


def move_to_dex(path, app_dir, preferred="smali_classes5", desc=""):
    """Move a class to a roomy dex dir before patching, avoiding method_ids=65536 overflow."""
    p = Path(path)
    dest_dir = Path(app_dir) / preferred
    if p.parent.resolve() == dest_dir.resolve():
        return p
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / p.name
    if dest.exists():
        # class already in target; replace it
        dest.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        p.unlink()
    else:
        p.rename(dest)
    print(f"[locator] {desc}: moved {p.name} -> {preferred}")
    return dest


def find_feature_method(app_dir, feature_string, desc=""):
    """Find the static ()Z method invoked next to a feature-string log in a method body."""
    for p, text in _files(app_dir):
        if feature_string not in text:
            continue
        for s, e, sig in iter_methods(text):
            block = text[s:e]
            if feature_string not in block:
                continue
            # look backwards from the const-string feature line for the nearest invoke-static ()Z
            lines = block.splitlines()
            hit = next((i for i, l in enumerate(lines) if feature_string in l), None)
            if hit is None:
                continue
            for l in reversed(lines[:hit]):
                m = re.search(r"invoke-static \{\}, (L[^;]+;)->([^\(]+)\(\)Z", l)
                if m:
                    cls, method = m.group(1), m.group(2)
                    target = find_smali_by_class_desc(app_dir, cls)
                    if target:
                        return target, method, cls
    raise RuntimeError(f"{desc}: feature caller not found for {feature_string!r}")
