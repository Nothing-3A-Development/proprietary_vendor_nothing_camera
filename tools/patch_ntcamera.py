#!/usr/bin/env python3
"""Make Nothing Camera's rear portrait mode survive HALs that don't publish org.quic.camera.fuse.number.

NcfBokehMode.getCalibrationData() (and the same method in BokehModeV2 / BokehMode) reads the optional key and only catches IllegalArgumentException:

    try {
        byte[] info = characteristics.get(QC_DUAL_MODULE_INFO);   // null on AOSP-built camx
        Log.d(..., info.length, info[0]);                        // -> NullPointerException, camera crashes
    } catch (IllegalArgumentException e) { }

This widens that one catch to RuntimeException, so a missing value takes the same path as a missing key.
Nothing else changes: the dex keeps its size (catch type index rewritten in place), only the dex checksum/SHA-1
and the zip CRCs are updated. The APK's original signature becomes invalid; the build re-signs it
(android_app_import with certificate: "platform").

extract-files.py runs it as a blob fixup on system_ext/priv-app/NTCamera/NTCamera.apk. It also works standalone:

    python3 tools/patch_ntcamera.py stock/NTCamera.apk patched/NTCamera.apk
"""
import hashlib
import os
import struct
import sys
import zipfile
import zlib

CLASSES = ("Lcom/nothing/camera/mode/NcfBokehMode;", "Lcom/nothing/camera/mode/BokehModeV2;", "Lcom/nothing/camera/mode/BokehMode;")
MARKER = b"Lcom/nothing/camera/mode/NcfBokehMode;"
METHOD = "getCalibrationData"
FIELD = "QC_DUAL_MODULE_INFO"
OLD_TYPE = "Ljava/lang/IllegalArgumentException;"
NEW_TYPE = "Ljava/lang/RuntimeException;"
SAFE_TYPES = (NEW_TYPE, "Ljava/lang/Exception;", "Ljava/lang/Throwable;")  # already catch a NullPointerException


def uleb(b, o):
    r = s = 0
    while True:
        x = b[o]
        o += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, o


def sleb(b, o):
    r = s = 0
    while True:
        x = b[o]
        o += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            if x & 0x40:
                r -= 1 << s
            return r, o


def enc_uleb(v):
    out = bytearray()
    while True:
        x = v & 0x7F
        v >>= 7
        out.append(x | (0x80 if v else 0))
        if not v:
            return bytes(out)


class Dex:
    def __init__(self, data):
        self.b = data
        u = lambda o: struct.unpack_from("<I", data, o)[0]
        self.n_str, self.o_str = u(56), u(60)
        self.n_type, self.o_type = u(64), u(68)
        self.n_field, self.o_field = u(80), u(84)
        self.n_meth, self.o_meth = u(88), u(92)
        self.n_cls, self.o_cls = u(96), u(100)

    def string(self, i):
        o = struct.unpack_from("<I", self.b, self.o_str + 4 * i)[0]
        _, o = uleb(self.b, o)
        return self.b[o:self.b.index(b"\0", o)].decode("utf-8", "replace")

    def type_name(self, i):
        return self.string(struct.unpack_from("<I", self.b, self.o_type + 4 * i)[0])

    def type_idx(self, name):
        for i in range(self.n_type):
            if self.type_name(i) == name:
                return i
        return None

    def field_idx(self, cls_idx, name):
        for i in range(self.n_field):
            c, _, n = struct.unpack_from("<HHI", self.b, self.o_field + 8 * i)
            if c == cls_idx and self.string(n) == name:
                return i
        return None

    def code_off(self, cls_idx, name):
        for k in range(self.n_cls):
            c = struct.unpack_from("<8I", self.b, self.o_cls + 32 * k)
            if c[0] != cls_idx or not c[6]:
                continue
            o = c[6]
            sf, o = uleb(self.b, o)
            inf, o = uleb(self.b, o)
            dm, o = uleb(self.b, o)
            vm, o = uleb(self.b, o)
            for _ in range(2 * (sf + inf)):
                _, o = uleb(self.b, o)
            midx = 0
            for j in range(dm + vm):
                if j == dm:
                    midx = 0
                d, o = uleb(self.b, o)
                midx += d
                _, o = uleb(self.b, o)
                co, o = uleb(self.b, o)
                n = struct.unpack_from("<I", self.b, self.o_meth + 8 * midx + 4)[0]
                if self.string(n) == name:
                    return co
        return None


def patch_dex(data):
    dex = Dex(bytearray(data))
    old_t, new_t = dex.type_idx(OLD_TYPE), dex.type_idx(NEW_TYPE)
    if None in (old_t, new_t):
        raise SystemExit(f"! exception types not in this dex (old={old_t} new={new_t})")
    changed = 0
    for name in CLASSES:
        cls = dex.type_idx(name)
        if cls is None:
            print(f"  {name}: not in this dex")
            continue
        fld, co = dex.field_idx(cls, FIELD), dex.code_off(cls, METHOD)
        if None in (fld, co):
            if name == CLASSES[0]:
                raise SystemExit(f"! {name}: no {FIELD} / {METHOD} - app version changed?")
            print(f"  {name}: no {METHOD} reading {FIELD}, skipped")
            continue
        changed += patch_method(dex, name, fld, co, old_t, new_t)
    if not changed:
        return bytes(dex.b)
    b = dex.b
    b[12:32] = hashlib.sha1(b[32:]).digest()
    b[8:12] = struct.pack("<I", zlib.adler32(bytes(b[12:])) & 0xFFFFFFFF)
    return bytes(b)


def patch_method(dex, name, fld, co, old_t, new_t):
    b = dex.b
    tries, insns = struct.unpack_from("<H", b, co + 6)[0], struct.unpack_from("<I", b, co + 12)[0]
    code = co + 16
    units = struct.unpack_from(f"<{insns}H", b, code)
    # sget-object vAA, field@BBBB  (opcode 0x62, format 21c)
    hits = [i for i in range(insns - 1) if units[i] & 0xFF == 0x62 and units[i + 1] == fld]
    if len(hits) != 1:
        raise SystemExit(f"! {name}: expected one read of {FIELD} in {METHOD}, found {len(hits)}")
    at = hits[0]
    t0 = code + 2 * insns + (2 if insns % 2 else 0)
    lst = t0 + 8 * tries
    for k in range(tries):
        start, count, hoff = struct.unpack_from("<IHH", b, t0 + 8 * k)
        if start <= at < start + count:
            break
    else:
        raise SystemExit(f"! {name}: the key read is not inside a try block")
    o = lst + hoff
    size, o = sleb(b, o)
    safe = {dex.type_idx(t) for t in SAFE_TYPES} - {None}
    for _ in range(abs(size)):
        p = o
        t, o = uleb(b, o)
        _, o = uleb(b, o)
        if t in safe:
            print(f"  {name}: key read already covered by {dex.type_name(t)}, skipped")
            return 0
        if t == old_t:
            old, new = enc_uleb(old_t), enc_uleb(new_t)
            if len(old) != len(new):
                raise SystemExit(f"! type index lengths differ ({len(old)} vs {len(new)} bytes)")
            b[p:p + len(old)] = new
            break
    else:
        if name == CLASSES[0]:
            raise SystemExit(f"! {name}: no {OLD_TYPE} handler around the key read")
        print(f"  WARNING {name}: no {OLD_TYPE} handler around the key read, left unchanged")
        return 0
    print(f"  {name}.{METHOD}: catch {OLD_TYPE} -> {NEW_TYPE} (dex offset 0x{p:x})")
    return 1


def main(src, dst):
    data = bytearray(open(src, "rb").read())
    z = zipfile.ZipFile(src)
    done = 0
    for info in z.infolist():
        if not (info.filename.startswith("classes") and info.filename.endswith(".dex")):
            continue
        raw = z.read(info.filename)
        if MARKER not in raw:
            continue
        if info.flag_bits & 0x08:
            raise SystemExit(f"! {info.filename} uses a data descriptor; not supported")
        if info.compress_type != zipfile.ZIP_STORED:
            raise SystemExit(f"! {info.filename} is compressed; this tool patches stored dex files in place")
        new = patch_dex(raw)
        if new == raw:
            continue
        crc = struct.pack("<I", zlib.crc32(new) & 0xFFFFFFFF)
        lh = info.header_offset
        name_len, extra_len = struct.unpack_from("<HH", data, lh + 26)
        body = lh + 30 + name_len + extra_len
        assert data[body:body + len(raw)] == raw
        data[body:body + len(new)] = new
        data[lh + 14:lh + 18] = crc
        cd = data.rfind(b"PK\x05\x06")
        n_cd, cd_off = struct.unpack_from("<H", data, cd + 10)[0], struct.unpack_from("<I", data, cd + 16)[0]
        o = cd_off
        for _ in range(n_cd):
            fn_len, ex_len, cm_len = struct.unpack_from("<HHH", data, o + 28)
            if struct.unpack_from("<I", data, o + 42)[0] == lh:
                data[o + 16:o + 20] = crc
            o += 46 + fn_len + ex_len + cm_len
        done += 1
        print(f"  patched {info.filename}")
    if not done:
        raise SystemExit("! nothing patched (classes not found or already patched)")
    z.close()
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    if zipfile.ZipFile(tmp).testzip() is not None:
        raise SystemExit(f"! {tmp} failed the zip test")
    os.replace(tmp, dst)
    print(f"wrote {dst}")


def blob_fixup(ctx, file, file_path, *args, **kwargs):
    """extract-utils entry point (blob_fixup().patch_file('tools/patch_ntcamera.py')), patches in place."""
    main(file_path, file_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
