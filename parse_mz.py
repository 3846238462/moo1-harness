#!/usr/bin/env python3
"""Parse Borland C++ MZ executables with FBOV/VROOMM overlays.

Format per dis86 (github.com/xorvoid/dis86, src/binfmt/mz/defs.rs,
decode.rs, overlay.rs) — read-only reference, reimplemented here.

MZ header (28 bytes, LE):
  magic "MZ", cblp, cp, crlc, cparhdr, minalloc, maxalloc, ss, sp,
  csum, ip, cs, lfarlc, ovno
  exe_start = cparhdr*16
  exe_end   = cp*512 - (512 - cblp) if cblp != 0

FBOV (16 bytes, immediately at exe_end):
  magic "FBOV", ovrsize u32, exeinfo u32 (file offset of SegInfo array),
  segnum i32 (entry count)
  Overlay data region starts at exe_end + 16.

SegInfo (8 bytes each): seg u16, maxoff u16, typ u16, minoff u16
  typ: 0=DATA, 1=CODE, 3=STUB, 4=OVERLAY

For each STUB SegInfo, the stub block lives in the load image at
exe_start + 16*seg, length maxoff:
  CodeOverlaySeg (32 bytes): CD 3F 00 00, data_offset u32,
    seg_size u16, unknown u16, unknown u16, 18 zero bytes
  then (maxoff-32)/5 stubs of 5 bytes: CD 3F, call_offset u16, 0
  An overlay segment's data sits at file offset
  (exe_end + 16) + data_offset, length seg_size.

Validation is explicit: every structural extent (header, declared
image extent, relocation table and its sites, FBOV header,
SegInfo array, stub blocks and their entries, overlay payloads)
is bounds-checked against the file, and any violation — like any
failed magic/zero check the original code asserted — raises
FormatError. No bare asserts are used anywhere, so behaviour is
identical under `python -O`.

Round-4 additions: cblp must be a legal last-page byte count
(0..511); a nonempty relocation table must start at or after the
end of the fixed 28-byte header fields; resident SegInfo entries
(DATA/CODE/STUB) must lie inside the declared load image (type-4
OVERLAY entries live in the overlay manager's own address space
-- seg/maxoff there are not resident extents, and the corpus
proves they do not satisfy resident invariants); the FBOV
ovrsize must equal the overlay data region size (file size minus
header and FBOV header -- both corpus executables satisfy this
exactly); every stub's dest_offset must fall inside its
overlay's segment_size. parse() also accepts the file's bytes
directly (data=) so callers can parse the exact snapshot they
already read instead of re-reading the file.

Round-5 addition: a resident SegInfo entry with minoff above
maxoff (an inverted extent) is a FormatError -- merge_structure
sizes head rows from minoff, so an inverted value must never
reach a consumer. Both corpus executables satisfy
minoff <= maxoff on every resident entry.
"""
import struct
import sys

TYPES = {0: "DATA", 1: "CODE", 3: "STUB", 4: "OVERLAY"}


class FormatError(ValueError):
    """The file does not satisfy the structural invariants this
    parser relies on."""


def _need(d, o, n, what):
    if o < 0 or o + n > len(d):
        raise FormatError("%s at %#x (%d bytes) outside file "
                          "(%d bytes)" % (what, o, n, len(d)))


def u16(d, o):
    _need(d, o, 2, "u16 read")
    return struct.unpack_from("<H", d, o)[0]


def i16(d, o):
    _need(d, o, 2, "i16 read")
    return struct.unpack_from("<h", d, o)[0]


def u32(d, o):
    _need(d, o, 4, "u32 read")
    return struct.unpack_from("<I", d, o)[0]


def i32(d, o):
    _need(d, o, 4, "i32 read")
    return struct.unpack_from("<i", d, o)[0]


def parse(path, data=None):
    d = open(path, "rb").read() if data is None else data
    if len(d) < 28 or d[:2] != b"MZ":
        raise FormatError("not an MZ executable (too short or "
                          "bad magic)")
    hdr = dict(
        cblp=u16(d, 2), cp=u16(d, 4), crlc=u16(d, 6),
        cparhdr=u16(d, 8), minalloc=u16(d, 10), maxalloc=u16(d, 12),
        ss=i16(d, 14), sp=u16(d, 16), csum=u16(d, 18),
        ip=u16(d, 20), cs=i16(d, 22), lfarlc=u16(d, 24),
        ovno=u16(d, 26),
    )
    if hdr["cblp"] > 511:
        raise FormatError(
            "cblp %d is not a legal last-page byte count (0..511)"
            % hdr["cblp"])
    exe_start = hdr["cparhdr"] * 16
    if exe_start < 28 or exe_start > len(d):
        raise FormatError(
            "header size %d bytes is outside the file (%d bytes)"
            % (exe_start, len(d)))
    if hdr["cp"] == 0:
        raise FormatError("header declares zero pages (cp == 0)")
    exe_end = hdr["cp"] * 512
    if hdr["cblp"] != 0:
        exe_end -= 512 - hdr["cblp"]
    if exe_end < exe_start or exe_end > len(d):
        raise FormatError(
            "declared image extent [%#x, %#x) exceeds file size "
            "%#x" % (exe_start, exe_end, len(d)))
    if hdr["crlc"] > 0 and hdr["lfarlc"] < 28:
        raise FormatError(
            "relocation table starts at %#x, inside the fixed "
            "28-byte MZ header fields" % hdr["lfarlc"])
    rtab_end = hdr["lfarlc"] + 4 * hdr["crlc"]
    if rtab_end > exe_start:
        raise FormatError(
            "relocation table [%#x, %#x) overruns the header "
            "(%#x bytes)" % (hdr["lfarlc"], rtab_end, exe_start))
    relocs = []
    for i in range(hdr["crlc"]):
        off = u16(d, hdr["lfarlc"] + 4 * i)
        seg = u16(d, hdr["lfarlc"] + 4 * i + 2)
        site = exe_start + seg * 16 + off
        if site + 2 > exe_end:
            raise FormatError(
                "relocation %d site %#x lies outside the load "
                "image [%#x, %#x)" % (i, site, exe_start, exe_end))
        relocs.append((off, seg))

    fbov = None
    seginfo = []
    overlays = []
    stubs = []
    if d[exe_end:exe_end + 4] == b"FBOV":
        if exe_end + 16 > len(d):
            raise FormatError("FBOV header truncated at %#x"
                              % exe_end)
        fbov = dict(ovrsize=u32(d, exe_end + 4),
                    exeinfo=u32(d, exe_end + 8),
                    segnum=i32(d, exe_end + 12))
        if fbov["segnum"] < 0:
            raise FormatError("FBOV declares a negative SegInfo "
                              "count (%d)" % fbov["segnum"])
        if fbov["ovrsize"] != len(d) - (exe_end + 16):
            raise FormatError(
                "FBOV ovrsize %d does not equal the overlay data "
                "region size %d (file size minus image end and "
                "FBOV header)" % (fbov["ovrsize"],
                                  len(d) - (exe_end + 16)))
        _need(d, fbov["exeinfo"], 8 * fbov["segnum"],
              "SegInfo array")
        for i in range(fbov["segnum"]):
            o = fbov["exeinfo"] + 8 * i
            seginfo.append(dict(seg=u16(d, o), maxoff=u16(d, o + 2),
                                typ=u16(d, o + 4),
                                minoff=u16(d, o + 6)))
        for i, s in enumerate(seginfo):
            if s["typ"] not in TYPES:
                raise FormatError(
                    "SegInfo %d has unknown type %d" % (i, s["typ"]))
            if s["typ"] == 4:
                # OVERLAY entries live in the overlay manager's
                # own address space; seg/maxoff there are not
                # resident-image extents (see module docstring).
                continue
            base = exe_start + 16 * s["seg"]
            if base + s["maxoff"] > exe_end:
                raise FormatError(
                    "SegInfo %d (%s) extent [%#x, %#x) lies "
                    "outside the load image [%#x, %#x)"
                    % (i, TYPES[s["typ"]], base,
                       base + s["maxoff"], exe_start, exe_end))
            if s["minoff"] > s["maxoff"]:
                raise FormatError(
                    "SegInfo %d (%s) has minoff %#x above "
                    "maxoff %#x -- an inverted extent"
                    % (i, TYPES[s["typ"]], s["minoff"],
                       s["maxoff"]))
        data_region = exe_end + 16  # overlay data starts after FBOV
        if data_region > len(d):
            raise FormatError("overlay data region starts past "
                              "end of file")
        for s in seginfo:
            if s["typ"] != 3:
                continue
            base = exe_start + 16 * s["seg"]
            if s["maxoff"] < 32 or base + s["maxoff"] > exe_end:
                raise FormatError(
                    "stub block for segment %#x [%#x, %#x) lies "
                    "outside the load image"
                    % (s["seg"], base, base + s["maxoff"]))
            blk = d[base:base + s["maxoff"]]
            if blk[:4] != bytes([0xCD, 0x3F, 0x00, 0x00]):
                raise FormatError(
                    "bad stub seg magic for segment %#x" % s["seg"])
            if blk[14:32] != bytes(18):
                raise FormatError(
                    "stub seg zeros not zero for segment %#x"
                    % s["seg"])
            data_offset = u32(blk, 4)
            seg_size = u16(blk, 8)
            if (s["maxoff"] - 32) % 5 != 0:
                raise FormatError(
                    "stub block for segment %#x: (maxoff - 32) "
                    "not a multiple of 5" % s["seg"])
            n = (s["maxoff"] - 32) // 5
            file_offset = data_region + data_offset
            if file_offset + seg_size > len(d):
                raise FormatError(
                    "overlay payload for segment %#x [%#x, %#x) "
                    "lies outside the file"
                    % (s["seg"], file_offset, file_offset + seg_size))
            ov = dict(stub_segment=s["seg"], segment_size=seg_size,
                      data_offset=data_offset,
                      file_offset=file_offset,
                      unknown1=u16(blk, 10), unknown2=u16(blk, 12),
                      stub_count=n)
            overlays.append(ov)
            oi = len(overlays) - 1
            for i in range(n):
                st = blk[32 + 5 * i: 32 + 5 * i + 5]
                if st[:2] != bytes([0xCD, 0x3F]):
                    raise FormatError(
                        "bad stub magic in segment %#x stub %d"
                        % (s["seg"], i))
                if st[4] != 0:
                    raise FormatError(
                        "stub zero byte not zero in segment %#x "
                        "stub %d" % (s["seg"], i))
                dest = u16(st, 2)
                if dest >= seg_size:
                    raise FormatError(
                        "stub %d in segment %#x targets offset "
                        "%#x, outside its overlay segment (%d "
                        "bytes)" % (i, s["seg"], dest, seg_size))
                stubs.append(dict(overlay_seg_num=oi,
                                  stub_segment=s["seg"],
                                  stub_offset=32 + 5 * i,
                                  dest_offset=dest))
    return dict(path=path, size=len(d), hdr=hdr,
                exe_start=exe_start, exe_end=exe_end, relocs=relocs,
                fbov=fbov, seginfo=seginfo, overlays=overlays,
                stubs=stubs,
                data_region=(exe_end + 16) if fbov else None)


def report(p):
    h = p["hdr"]
    print(f"=== {p['path']} ({p['size']} bytes) ===")
    print(f"MZ header: cblp={h['cblp']} cp={h['cp']} crlc={h['crlc']} "
          f"cparhdr={h['cparhdr']} ({h['cparhdr']*16} hdr bytes) "
          f"minalloc={h['minalloc']} maxalloc=0x{h['maxalloc']:04x}")
    print(f"  SS:SP={h['ss']:04x}:{h['sp']:04x}  CS:IP={h['cs']:04x}:{h['ip']:04x}  "
          f"lfarlc=0x{h['lfarlc']:04x} ovno={h['ovno']} relocs={len(p['relocs'])}")
    print(f"  load image: file [{p['exe_start']}, {p['exe_end']}) "
          f"= {p['exe_end'] - p['exe_start']} bytes; "
          f"trailing bytes after image: {p['size'] - p['exe_end']}")
    if p["fbov"]:
        f = p["fbov"]
        print(f"FBOV at file offset {p['exe_end']}: ovrsize={f['ovrsize']} "
              f"exeinfo=0x{f['exeinfo']:x} segnum={f['segnum']}")
        print(f"  overlay data region starts at file offset {p['data_region']}; "
              f"region size to EOF: {p['size'] - p['data_region']} bytes")
        print(f"  --- SegInfo table ({len(p['seginfo'])} entries) ---")
        print(f"  {'#':>3} {'seg':>6} {'maxoff':>7} {'minoff':>7}  type")
        for i, s in enumerate(p["seginfo"]):
            print(f"  {i:3d} 0x{s['seg']:04x} 0x{s['maxoff']:04x} "
                  f"0x{s['minoff']:04x}  {TYPES.get(s['typ'], '?')}")
        print(f"  --- Overlay segments ({len(p['overlays'])}) ---")
        for i, o in enumerate(p["overlays"]):
            print(f"  ov#{i}: stub_seg=0x{o['stub_segment']:04x} "
                  f"size={o['segment_size']} (0x{o['segment_size']:x}) "
                  f"data_off=0x{o['data_offset']:x} "
                  f"file_off={o['file_offset']} (0x{o['file_offset']:x}) "
                  f"stubs={o['stub_count']} unk1={o['unknown1']} "
                  f"unk2={o['unknown2']}")
        print(f"  total stubs: {len(p['stubs'])}")
        from collections import defaultdict
        per = defaultdict(list)
        for st in p["stubs"]:
            per[st["overlay_seg_num"]].append(st["dest_offset"])
        for i in sorted(per):
            ds = sorted(per[i])
            print(f"  ov#{i} stub dest offsets: {len(ds)} stubs, "
                  f"min 0x{ds[0]:04x}, max 0x{ds[-1]:04x}")
    else:
        print("  no FBOV header")
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: parse_mz.py EXE [EXE ...]", file=sys.stderr)
        sys.exit(2)
    for path in sys.argv[1:]:
        try:
            report(parse(path))
        except (FormatError, OSError) as e:
            print("%s: %s" % (path, e), file=sys.stderr)
            sys.exit(1)
