#!/usr/bin/env python3
"""Minimal Android binary XML patcher: add a direct child <uses-permission android:name="..."/>
to AndroidManifest.xml without rebuilding resources.

Usage: axml_add_permission.py <original.apk> <permission.name> <out_manifest_path>
"""
from pathlib import Path
import struct
import sys
import zipfile

ANDROID_NS = "http://schemas.android.com/apk/res/android"
NO_NS = 0xFFFFFFFF


def parse_string_pool(data, off):
    typ, hs, size = struct.unpack_from("<HHI", data, off)
    assert typ == 1 and hs == 28, (hex(typ), hs)
    string_count, style_count, flags, strings_start, styles_start = struct.unpack_from("<IIIII", data, off + 8)
    assert style_count == 0 and styles_start == 0, (style_count, styles_start)
    utf8 = bool(flags & 0x100)
    offsets = struct.unpack_from("<%dI" % string_count, data, off + 28)
    base = off + strings_start
    strings = []
    for o in offsets:
        p = base + o
        if utf8:
            # UTF-16 length (chars), then UTF-8 byte length, each 1 or 2 bytes
            b = data[p]; p += 1
            if b & 0x80:
                b = ((b & 0x7f) << 8) | data[p]; p += 1
            char_len = b
            b = data[p]; p += 1
            if b & 0x80:
                b = ((b & 0x7f) << 8) | data[p]; p += 1
            byte_len = b
            raw = data[p:p + byte_len]
            p += byte_len + 1
            strings.append(raw.decode("utf-8"))
        else:
            l = struct.unpack_from("<H", data, p)[0]; p += 2
            if l & 0x8000:
                l = ((l & 0x7fff) << 16) | struct.unpack_from("<H", data, p)[0]; p += 2
            raw = data[p:p + 2 * l]
            p += 2 * l + 2
            strings.append(raw.decode("utf-16-le"))
    return strings, utf8, size


def encode_strings_utf16(strings):
    out = bytearray()
    offsets = []
    for s in strings:
        offsets.append(len(out))
        raw = s.encode("utf-16-le")
        nchars = len(s)
        if nchars >= 0x8000:
            out += struct.pack("<HH", ((nchars >> 16) & 0x7fff) | 0x8000, nchars & 0xffff)
        else:
            out += struct.pack("<H", nchars)
        out += raw + b"\x00\x00"
    return offsets, bytes(out)


def encode_strings_utf8(strings):
    out = bytearray()
    offsets = []
    for s in strings:
        offsets.append(len(out))
        raw = s.encode("utf-8")
        nchars = len(s)
        if nchars >= 0x80:
            out += struct.pack(">H", 0x8000 | nchars)
        else:
            out += struct.pack(">H", nchars)
        # note: the above writes two bytes; UTF-8 length encoding below
        # Fix: UTF-8 string uses 1/2-byte char length + 1/2-byte byte length
        offsets[-1] = len(out) - 2
        # rebuild accurately:
        out = out[:-2]
        if nchars >= 0x80:
            out += bytes([0x80 | (nchars >> 8), nchars & 0xff])
        else:
            out += bytes([nchars])
        nb = len(raw)
        if nb >= 0x80:
            out += bytes([0x80 | (nb >> 8), nb & 0xff])
        else:
            out += bytes([nb])
        out += raw + b"\x00"
    return offsets, bytes(out)


def rebuild_string_pool(strings, utf8_flag):
    if utf8_flag:
        offsets, data = encode_strings_utf8(strings)
        flags = 0x100
    else:
        offsets, data = encode_strings_utf16(strings)
        flags = 0
    # All AXML chunks must be 4-byte aligned; pad the string data at the end.
    while (28 + 4 * len(strings) + len(data)) % 4:
        data += b"\x00"
    string_count = len(strings)
    strings_start = 28 + 4 * string_count
    chunk_size = strings_start + len(data)
    # ResStringPool_header: type(2) hs(2) size(4) stringCount(4) styleCount(4)
    # flags(4) stringsStart(4) stylesStart(4) = 28 bytes
    hdr = struct.pack(
        "<HHIIIIII",
        1, 28, chunk_size,
        string_count, 0, flags, strings_start, 0,
    )
    return hdr + struct.pack("<%dI" % string_count, *offsets) + data


def get_attr_offset(node, i, attr_start, attr_size):
    return node + 16 + attr_start + i * attr_size


def main():
    apk_path, permission, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with zipfile.ZipFile(apk_path) as z:
        data = z.read("AndroidManifest.xml")
    root_type, root_hs, root_size = struct.unpack_from("<HHI", data, 0)
    assert root_type == 3 and root_hs == 8 and root_size == len(data), (hex(root_type), root_hs, root_size, len(data))

    sp_off = 8
    strings, utf8, sp_size = parse_string_pool(data, sp_off)
    assert permission not in strings, f"{permission} already in string pool"
    new_idx = len(strings)
    strings2 = strings + [permission]

    pos = sp_off + sp_size
    # resource map chunk (copy as-is)
    rmap_type, rmap_hs, rmap_size = struct.unpack_from("<HHI", data, pos)
    assert rmap_type == 0x0180, hex(rmap_type)
    rmap = data[pos:pos + rmap_size]
    pos += rmap_size

    nodes_start = pos
    chunks = []
    while pos < len(data):
        typ, hs, sz = struct.unpack_from("<HHI", data, pos)
        chunks.append((typ, pos, sz, data[pos:pos + sz]))
        pos += sz
    assert pos == len(data)

    # helper to decode tag for start/end chunks
    def node_name(chunk):
        typ, pos, sz, raw = chunk
        if typ == 0x0102 or typ == 0x0103:
            ns, name = struct.unpack_from("<II", raw, 16)
            return strings[name]
        return None

    # find an existing <uses-permission> start/end pair to clone
    proto = None
    for i, c in enumerate(chunks):
        if c[0] == 0x0102 and node_name(c) == "uses-permission":
            # find immediate matching end chunk
            assert i + 1 < len(chunks) and chunks[i + 1][0] == 0x0103 and node_name(chunks[i + 1]) == "uses-permission"
            proto = (c[3], chunks[i + 1][3])
            break
    assert proto is not None, "no existing uses-permission to clone"
    start_raw = bytearray(proto[0])
    end_raw = bytearray(proto[1])

    # Patch cloned start element's android:name attribute (rawValue + typedValue.data)
    ns, name, attr_start, attr_size, attr_count, id_index, class_index, style_index = struct.unpack_from("<IIHHHHHH", start_raw, 16)
    patched = False
    for i in range(attr_count):
        ao = get_attr_offset(0, i, attr_start, attr_size)
        ans, aname, rawval = struct.unpack_from("<III", start_raw, ao)
        if ans != NO_NS and strings[ans] == ANDROID_NS and strings[aname] == "name":
            # attr: ns,name,rawValue at 0,4,8; typedValue size,res0,type,data at 12
            struct.pack_into("<I", start_raw, ao + 8, new_idx)
            vsize, res0, dtype = struct.unpack_from("<HBB", start_raw, ao + 12)
            struct.pack_into("<I", start_raw, ao + 16, new_idx)
            patched = True
            break
    assert patched, "no android:name attribute found in cloned uses-permission"

    # Insert cloned pair immediately before <application> start element.
    insert_at = None
    for i, c in enumerate(chunks):
        if c[0] == 0x0102 and node_name(c) == "application":
            insert_at = i
            break
    assert insert_at is not None, "no application element"

    # Build new binary XML
    sp2 = rebuild_string_pool(strings2, utf8)
    out = bytearray()
    out += struct.pack("<HHI", 3, 8, 0)  # root header placeholder
    out += sp2
    out += rmap
    for i, c in enumerate(chunks):
        if i == insert_at:
            out += start_raw
            out += end_raw
        out += c[3]
    struct.pack_into("<I", out, 4, len(out))
    Path(out_path).write_bytes(out)
    print(f"wrote {out_path}: {len(out)} bytes, added {permission} (string index {new_idx}) before <application>")


if __name__ == "__main__":
    main()
