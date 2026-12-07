#!/usr/bin/env python3
"""One-function matching harness for the MOO1 1:1 decompilation spike.

Compiles a single C function with Borland C++ 3.1 (MEDIUM model — the
game was built -mm, not -ml; see SPIKE-NOTES.md Phase 10) under
DOSBox, extracts the function's bytes from the resulting OMF object
file, and compares them byte-for-byte against the original ORION.EXE /
STARMAP.EXE.  Reports MATCH (with the location) or MISMATCH with
diagnostics (core search, prologue search).

Usage:
    python3 match.py FUNC.C FUNCNAME [--exe ORION|STARMAP]
                                     [--cflags "-mm -P-"] [--no-build]
                                     [--obj PATH] [--timeout 90]
                                     [--verbose]

  FUNC.C     C source file containing (only) the function to match.
  FUNCNAME   function name as written in the source (no leading _).
  --exe      which original executable to search (default ORION).
  --cflags   flags passed to BCC (default "-mm -P-"; -P- = compile as C).
  --patch    comma-separated seg:off targets, applied in code order
             to the far-call fixups found in the .OBJ FIXUPP records
             (each must sit on a 9A 00000000 placeholder). Use for
             functions that call other functions far: the targets are
             whole-program link layout, taken from the original
             binary's own call sites. The match is then exact modulo
             those addresses; the function's own codegen is matched
             byte-for-byte. Reported as MATCH AFTER SUBSTITUTIONS,
             not raw equality.
  --dgroup   comma-separated hex DGROUP offsets, applied in code order
             to each DGROUP reference found via the .OBJ FIXUPP records.
             Use for functions that reference DGROUP globals: BCC emits
             the globals' standalone offsets (+FIXUPP) while the
             original has the whole-program link offsets, taken from
             the original binary's own references (ground truth). The
             match is then exact modulo those link-layout addresses.
  --no-build skip the DOSBox compile; reuse harness/work/FUNC.OBJ.
  --obj      use this .OBJ file instead of compiling.
  --timeout  seconds to allow DOSBox (default 90).
  --verbose  also print the compiled bytes as hex (default: length
             only -- on a match the hex IS the original span, so run
             logs are not publishable byte dumps unless asked for).

Exit code: 0 = verified match (raw byte equality, or equality after
fully-accounted caller substitutions), 1 = no match, or a byte hit
that could not be fully accounted (unaccounted fixups in the span),
2 = build/parse error.

Fixture contract (enforced, not just documented): the .OBJ must
contain the named public in a single segment whose LEDATA chunks
tile contiguously; the function is bounded by the next public in
the same segment. Every FIXUPP subrecord whose OPERAND RANGE
intersects the function's span must be accounted for -- patched
via --patch/--dgroup, or an offset-only, segment-relative
fixup targeting the function's own segment, with frame method
5, no target displacement, bounded by its owning LEDATA
record, whose operand value (read from the pre-substitution
bytes) points inside the function's own span. An operand that
starts before the span and extends into it can never be fully
accounted. Anything else makes the verdict UNVERIFIED rather
than MATCH. A byte hit
counts only when the function's whole span is contained in a
single SegInfo segment or overlay payload (starting inside the
load image is not enough), and a resident hit is verified only
when every reference relocation site inside the span is exactly
the segment word of an accounted fixup. The relocation
cross-check is ONE-WAY, and its limit is stated plainly: it
proves that every MZ relocation site inside a verified span is
explained by an accounted fixup's segment word, and that no
two MZ relocation words inside the span duplicate or overlap
each other; it does NOT prove the reverse -- that a patched
far-call segment word HAS a corresponding MZ relocation entry.
Caller-supplied substitution values (--patch / --dgroup) are
caller assertions about link layout: a MATCH AFTER
SUBSTITUTIONS verdict is equality modulo those asserted
values, not proof that the reference's relocation table
endorses them. Caller substitutions must not overlap each
other (any pair among the substituted ranges), and a hit's
placement within its segment must be UNIQUELY established --
a hit contained in several regions that disagree on its
segment offset is ambiguous and stays UNVERIFIED. Round 8:
the unique-placement gate applies to EVERY hit that would
otherwise receive a verified verdict (EXACT or MATCH AFTER
SUBSTITUTIONS), whether or not any own-segment fixup needs
accounting -- round 7 consulted it only through the
own-segment path, so a plain no-fixup function whose hit sat
in two regions with different bases verified as EXACT MATCH.
The func_off equality check remains specific to hits with
own-segment-accounted fixups. A --patch far call's opcode
byte is part of its protected region: the placeholder is
validated against the pre-substitution bytes, and the
reserved range covers [opcode, operand end), so no other
caller substitution may overwrite the 0x9A opcode either.
The build
is accepted only when DOSBox itself exits 0 and BUILD.LOG
validates.

Layout:
  harness/work/     --no-build default object (FUNC.OBJ)
  harness/work-runs/run-<pid>-<rand>/  per-run build directory
                    (FUNC.C, HBUILD.BAT, FUNC.OBJ, BUILD.LOG,
                    dosbox-run.conf) -- runs never share files, so
                    bytes and fixups always come from one build.
  harness/dosbox.conf  template (mounts C:=dosbox/c31, D:=work dir)
  ../parse_mz.py    MZ/FBOV parser (imported for segment mapping)
"""
import os
import re
import secrets
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(HERE, "work")
RUNS = os.path.join(HERE, "work-runs")
sys.path.insert(0, ROOT)
import parse_mz  # noqa: E402  (local, read-only MZ/FBOV parser)

GAME = {
    "ORION": os.path.join(ROOT, "game", "ORION.EXE"),
    "STARMAP": os.path.join(ROOT, "game", "STARMAP.EXE"),
}


def read_index(d, pos):
    """OMF index: 1 byte if < 0x80, else 2 bytes ((b&0x7f)<<8)|next."""
    b = d[pos]
    if b < 0x80:
        return b, pos + 1
    return ((b & 0x7F) << 8) | d[pos + 1], pos + 2


def _records(d):
    """Yield (rectype, payload) with framing validation."""
    i = 0
    while i < len(d):
        if i + 3 > len(d):
            raise ValueError("truncated OMF record header at 0x%x" % i)
        rectype = d[i]
        reclen = d[i + 1] | (d[i + 2] << 8)
        if reclen < 1 or i + 3 + reclen > len(d):
            raise ValueError(
                "OMF record at 0x%x declares %d bytes, overruns the "
                "%d-byte file" % (i, reclen, len(d)))
        yield rectype, d[i + 3:i + 3 + reclen - 1]
        i += 3 + reclen


# ---------------------------------------------------------------- OMF (.OBJ)
def parse_obj(data):
    """Return {public_name: (seg_index, offset)}, {seg_index: chunks}.

    chunks maps a segment index to {offset: bytes} from its LEDATA
    records. PUBDEF (0x90) / PUBDEF32 (0x91) gives each public's
    segment index (an OMF index, not a raw byte); LEDATA is 0xA0
    (0xA1 = 32-bit variant). The PUBDEF header is a group index
    followed ALWAYS by a segment index; a 2-byte frame number
    follows only when both are 0 (absolute publics, segment index
    None). 0x92 is LOCSYM, not PUBDEF32 -- a debug record this
    parser ignores, as linkers do. Duplicate LEDATA records at
    the same base with different bytes raise instead of silently
    overwriting.
    """
    pubs = {}
    ledata = {}
    for rectype, payload in _records(data):
        if rectype in (0x90, 0x91):  # PUBDEF / PUBDEF32
            grpidx, pos = read_index(payload, 0)
            segidx, pos = read_index(payload, pos)
            if grpidx == 0 and segidx == 0:
                pos += 2  # frame number: absolute publics
                segidx = None
            while pos < len(payload):
                nlen = payload[pos]
                name = payload[pos + 1:pos + 1 + nlen].decode(
                    "ascii", "replace")
                pos += 1 + nlen
                if rectype == 0x91:
                    off = struct.unpack_from("<I", payload, pos)[0]
                    pos += 4
                else:
                    off = struct.unpack_from("<H", payload, pos)[0]
                    pos += 2
                _, pos = read_index(payload, pos)  # type index
                pubs[name] = (segidx, off)
        elif rectype in (0xA0, 0xA1):  # LEDATA / LEDATA32
            segidx, pos = read_index(payload, 0)
            if rectype == 0xA1:
                off = struct.unpack_from("<I", payload, pos)[0]
                pos += 4
            else:
                off = struct.unpack_from("<H", payload, pos)[0]
                pos += 2
            chunk = payload[pos:]
            prev = ledata.setdefault(segidx, {}).get(off)
            if prev is not None and prev != chunk:
                raise ValueError(
                    "conflicting LEDATA records for segment %d at "
                    "offset 0x%x (%d vs %d bytes)"
                    % (segidx, off, len(prev), len(chunk)))
            ledata[segidx][off] = chunk
    return pubs, ledata


def _fixup_signature(fixups):
    """Semantically load-bearing fields of a fixup list, for
    cross-dialect comparison (see parse_dgroup_fixups)."""
    return tuple(
        (f["loc"], f["offset"], f["frame_method"],
         f["frame_datum"], f["targ_method"], f["target_datum"],
         f["target_disp"]) for f in fixups)


def _parse_fixupp_record(payload, frame_threads, target_threads,
                         dialect, cur_segidx, cur_base, cur_end,
                         cur_lidata=False):
    """Parse one FIXUPP record's subrecords under `dialect`
    ("bcc31" or "strict-omf" -- the displacement rule is the
    only difference). THREAD definitions met are registered in
    the caller's thread dicts. Returns the record's fixups.
    Raises ValueError on any malformed or unsupported form.
    """
    fixups = []
    pos = 0
    while pos < len(payload):
        b0 = payload[pos]
        if b0 < 0x80:  # THREAD subrecord
            ttype = "frame" if (b0 & 0x40) else "target"
            number = b0 & 0x03
            pos += 1
            idx = None
            if ttype == "frame":
                method = (b0 >> 2) & 0x07
                if method in (0, 1, 2):
                    idx, pos = read_index(payload, pos)
                elif method == 3:
                    raise ValueError(
                        "THREAD frame method 3 (explicit "
                        "frame number) is unsupported")
                elif method in (6, 7):
                    raise ValueError(
                        "invalid THREAD frame method %d" % method)
            else:
                method = (b0 >> 2) & 0x03
                if method == 3:
                    raise ValueError(
                        "THREAD target method 3 (explicit "
                        "frame number) is unsupported")
                idx, pos = read_index(payload, pos)
            (target_threads if ttype == "target"
             else frame_threads)[number] = (method, idx)
            continue
        locat = b0
        loc = (locat >> 2) & 0x0F
        off = ((locat & 0x03) << 8) | payload[pos + 1]
        fixdat = payload[pos + 2]
        p = pos + 3
        p_bit = (fixdat >> 2) & 0x01
        if fixdat & 0x80:  # frame by THREAD
            tnum = (fixdat >> 4) & 0x03
            if tnum not in frame_threads:
                raise ValueError(
                    "FIXUPP: undefined frame thread %d" % tnum)
            frame_method, frame_datum = frame_threads[tnum]
        else:
            frame_method = (fixdat >> 4) & 0x07
            frame_datum = None
            if frame_method in (0, 1, 2):
                frame_datum, p = read_index(payload, p)
            elif frame_method == 3:
                if p + 2 > len(payload):
                    raise ValueError(
                        "FIXUPP: truncated frame number")
                frame_datum = payload[p] | (payload[p + 1] << 8)
                p += 2
            elif frame_method in (6, 7):
                raise ValueError(
                    "FIXUPP: invalid frame method %d"
                    % frame_method)
        if fixdat & 0x08:  # target by THREAD
            tnum = fixdat & 0x03
            if tnum not in target_threads:
                raise ValueError(
                    "FIXUPP: undefined target thread %d" % tnum)
            t_low, target_datum = target_threads[tnum]
            targ_method = (t_low & 0x03) | (p_bit << 2)
        else:
            targ_method = fixdat & 0x07
            if targ_method in (3, 7):
                raise ValueError(
                    "FIXUPP: invalid target method %d"
                    % targ_method)
            target_datum, p = read_index(payload, p)
        target_disp = None
        if dialect == "bcc31":
            want_disp = p_bit == 0 and targ_method in (0, 1)
        else:  # strict-omf: the specification rule
            want_disp = p_bit == 0
        if want_disp:
            if p + 2 > len(payload):
                raise ValueError(
                    "FIXUPP: truncated target displacement")
            target_disp = payload[p] | (payload[p + 1] << 8)
            p += 2
        fixups.append({
            "segidx": cur_segidx,
            "offset": cur_base + off,
            "ledata_end": cur_end,
            "ledata_base": cur_base,
            "lidata_context": cur_lidata,
            "loc": loc,
            # LOCAT (high byte): bit 7 is the FIXUP flag (set on
            # every fixup subrecord -- round 5 read it as the
            # mode bit, so self-relative fixups passed the
            # segment-relative gate); bit 6 is the M bit
            # (1 = segment-relative, 0 = self-relative).
            "seg_relative": bool(locat & 0x40),
            "frame_method": frame_method,
            "targ_method": targ_method,
            "frame_datum": frame_datum,
            "target_datum": target_datum,
            "target_disp": target_disp,
        })
        pos = p
    if pos != len(payload):
        raise ValueError(
            "FIXUPP parse did not consume the record "
            "(%d of %d bytes) — unrecognized FIXUPP form"
            % (pos, len(payload)))
    return fixups


def parse_dgroup_fixups(data):
    """Parse LNAMES/GRPDEF/FIXUPP/LEDATA; return (dgroup_idx, segments, fixups).

    dgroup_idx: 1-based index of the group named DGROUP (None if absent).
    segments: set of segment indices belonging to DGROUP.
    fixups: list of dicts, one per FIXUPP subrecord, each with
      segidx (segment the preceding LEDATA belongs to),
      offset (segment offset the fixup applies to),
      ledata_end (segment offset just past the owning LEDATA record),
      loc (LOCAT location type),
      frame_method / targ_method, frame_datum / target_datum (or None).

    BCC 3.1 FIXUPP layout (spec: TIS OMF v1.1 / IBM OS/2 OMF
    5.23; research note release-research/option3-audit/round4/
    omf-spec-research.md): a subrecord is LOCAT, data-offset low
    byte, FIXDAT, then datums. LOCAT (high byte): bit 7 = FIXUP
    flag (always set on a fixup subrecord), bit 6 = M
    (segment-relative when set, self-relative when clear);
    bits 5-2 = location type; bits 1-0 = high 2 bits of the
    10-bit data-record offset. FIXDAT: F(7) | FRAME(6-4) | T(3)
    | P(2) | TARGT(1-0). Thread numbers are 2 bits (mask 0x03);
    with T=1 the P bit supplies bit 2 of the target method (a
    THREAD stores only its low 2 bits). THREAD header: bit 6
    (D) set = FRAME thread, clear = TARGET thread; the
    conditional Index follows iff the method is 0, 1 or 2 (for
    frame threads it is absent at F4/F5); method 3 is rejected.
    A frame datum follows iff the frame is not by-thread and
    the method is 0-2 (an index) or 3 (a 2-byte frame number);
    frame methods 6/7 are rejected. A target datum index follows
    for target methods 0,1,2,4,5,6; methods 3/7 are rejected.
    A target displacement is consumed iff P=0 and the full
    target method is 0 or 1 (2 bytes; FIXUPP32 is rejected
    outright below) -- for EXTDEF targets BCC emits none even
    when P=0 (FIXDAT 0x12/0x52, 4,030 corpus fixups, walk
    exactly without it), and a stream that carries one there
    fails the exact-consumption check rather than being
    silently misread. DIALECT PROFILE (round 5): that rule is
    the declared "bcc31" profile, not universal OMF -- the
    specification consumes a displacement whenever P=0, and a
    standards-conforming record can parse to its end under
    BOTH rules with different fixups (the payload
    c4 00 52 01 00 01 is the worked example). Every FIXUPP
    record is therefore shadow-parsed under the strict rule;
    if both parses succeed with different fixup semantics the
    record is dialect-ambiguous, its producer cannot be
    established as BCC 3.1, and parsing raises instead of
    trusting either reading. By-thread references are resolved
    against the module's THREAD definitions; an unresolved
    reference raises. All indices are OMF indices (variable
    width).
    FIXUPP records following a LIDATA record carry
    lidata_context=True: their datoff is an ENCODED iterated-data
    offset, not a flat expanded-byte position, so main() never
    screens them by flat offset -- a LIDATA-context fixup in the
    function's segment is treated as unaccountable unless its
    disjointness from the span is established, which this
    harness never claims (see main()).
    Subrecords are emitted in DESCENDING data-record-offset
    order (verified: DGROUP fixups at 13 then 7; far-call
    fixups at 0xe1, 0xc4, 0xa2, 0x85, 0x6e, 0x49, 0x3b). DGROUP
    data fixups look like `c4 <off> 14 01 03` (frame = group 1
    = DGROUP, target = _BSS segment 3); far-call fixups look
    like `cc <off> 56 <extidx>` (frame = target's segment, no
    frame datum). FIXUPP records following a LIDATA record are
    attributed to it (segment index + base offset), with
    ledata_end None -- the iterated extent is not decoded, so
    bounds checks against the owning record fail closed.
    """
    lnames = []
    grpdefs = []
    fixups = []
    frame_threads = {}
    target_threads = {}
    cur_segidx = None
    cur_base = 0
    cur_end = 0
    cur_lidata = False
    for rectype, payload in _records(data):
        if rectype == 0x96:  # LNAMES: length-prefixed names, 1-based
            pos = 0
            while pos < len(payload):
                n = payload[pos]
                lnames.append(payload[pos + 1:pos + 1 + n].decode(
                    "ascii", "replace"))
                pos += 1 + n
        elif rectype == 0x9a:  # GRPDEF: name idx, then components
            name_idx, pos = read_index(payload, 0)
            comps = []
            while pos < len(payload):
                typ = payload[pos]
                if typ == 0xff:
                    seg, pos = read_index(payload, pos + 1)
                    comps.append(seg)
                elif typ == 0xfe:
                    _, pos = read_index(payload, pos + 1)
                    # external-index component; not a segment
                else:
                    raise ValueError(
                        "GRPDEF: unknown component type 0x%02x" % typ)
            grpdefs.append((name_idx, comps))
        elif rectype in (0xA0, 0xA1):  # LEDATA: segidx, base, data...
            cur_segidx, pos = read_index(payload, 0)
            if rectype == 0xA1:
                cur_base = struct.unpack_from("<I", payload, pos)[0]
                pos += 4
            else:
                cur_base = struct.unpack_from("<H", payload, pos)[0]
                pos += 2
            cur_end = cur_base + (len(payload) - pos)
            cur_lidata = False
        elif rectype == 0xA2:  # LIDATA: segidx + base; extent unknown
            cur_segidx, pos = read_index(payload, 0)
            cur_base = struct.unpack_from("<H", payload, pos)[0]
            cur_end = None
            cur_lidata = True
        elif rectype in (0xA3, 0x9D):
            raise ValueError(
                "record type 0x%02x (32-bit LIDATA/FIXUPP) is "
                "outside this harness's contract" % rectype)
        elif rectype == 0x9c:  # FIXUPP
            snap_f = dict(frame_threads)
            snap_t = dict(target_threads)
            rec_fixups = _parse_fixupp_record(
                payload, frame_threads, target_threads, "bcc31",
                cur_segidx, cur_base, cur_end, cur_lidata)
            # Dialect shadow check: the same record under the
            # strict specification rule, from the same thread
            # state. A strict parse that fails, or that agrees,
            # leaves the BCC parse standing; one that succeeds
            # with different fixups means the producer's
            # dialect cannot be established as BCC 3.1.
            try:
                alt = _parse_fixupp_record(
                    payload, dict(snap_f), dict(snap_t),
                    "strict-omf", cur_segidx, cur_base, cur_end,
                    cur_lidata)
            except (ValueError, IndexError):
                alt = None
            if alt is not None and \
                    _fixup_signature(alt) != \
                    _fixup_signature(rec_fixups):
                raise ValueError(
                    "FIXUPP record is dialect-ambiguous: it "
                    "parses under both the bcc31 profile and "
                    "strict OMF with different fixup semantics; "
                    "the producer's dialect cannot be "
                    "established, so neither parse is trusted")
            fixups.extend(rec_fixups)
    dgroup_idx = None
    dgroup_segments = set()
    for gi, (name_idx, comps) in enumerate(grpdefs, start=1):
        if 1 <= name_idx <= len(lnames) and lnames[name_idx - 1] == "DGROUP":
            dgroup_idx = gi
            dgroup_segments = set(comps)
    return dgroup_idx, dgroup_segments, fixups


def is_dgroup_fixup(f, dgroup_idx, dgroup_segments):
    """True if a FIXUPP subrecord references DGROUP data.

    Either its frame is the DGROUP group (frame method 1 = group --
    a segment or external index that merely equals the group index
    numerically is a DIFFERENT namespace and does not count), or
    its target is a segment belonging to DGROUP (or the group
    itself). Far-call fixups are excluded: they have no frame datum
    and their target datum is an EXTDEF index (targ_method 2 or 6),
    not a segment.
    """
    if dgroup_idx is None:
        return False
    if f["frame_method"] == 1 and f["frame_datum"] == dgroup_idx:
        return True
    if f["targ_method"] in (0, 4) and f["target_datum"] in dgroup_segments:
        return True
    if f["targ_method"] in (1, 5) and f["target_datum"] == dgroup_idx:
        return True
    return False


def extract_function(data, funcname):
    """Return (compiled bytes, segment index, segment offset).

    The function is the named public's own segment content from the
    public's offset to the next public in the same segment (or the
    end of the segment's tiled LEDATA). The segment's chunks must
    tile contiguously over that range: overlaps and gaps raise
    instead of being silently overwritten / zero-filled.
    """
    pubs, ledata = parse_obj(data)
    for cand in ("_" + funcname, funcname):
        if cand not in pubs:
            continue
        segidx, off = pubs[cand]
        if segidx is None:
            if len(ledata) == 1:
                segidx = next(iter(ledata))
            else:
                raise ValueError(
                    "public %s has no segment index and the object "
                    "has %d LEDATA segments" % (cand, len(ledata)))
        chunks = ledata.get(segidx, {})
        if not chunks:
            raise ValueError("no LEDATA for segment %d" % segidx)
        # Bound the function by the next public in the same segment.
        end = None
        for (s2, o2) in pubs.values():
            if s2 == segidx and o2 > off and (end is None or o2 < end):
                end = o2
        # Tile the chunks; overlaps are an error, gaps end the tile.
        blob = bytearray()
        base = None
        for o in sorted(chunks):
            if base is None:
                base = o
                blob = bytearray(chunks[o])
                continue
            want = base + len(blob)
            if o < want:
                raise ValueError(
                    "overlapping LEDATA chunks in segment %d at "
                    "0x%x (tile reaches 0x%x)" % (segidx, o, want))
            if o > want:
                break  # gap: the contiguous tile ends here
            blob += chunks[o]
        tile_end = base + len(blob)
        if not (base <= off < tile_end):
            raise ValueError(
                "function %s at segment offset 0x%x is outside the "
                "tiled LEDATA [0x%x, 0x%x)" % (funcname, off, base,
                                               tile_end))
        if end is None:
            end = tile_end
        elif end > tile_end:
            raise ValueError(
                "next public at 0x%x lies past the tiled LEDATA end "
                "0x%x; the function's extent is not fully present"
                % (end, tile_end))
        return bytes(blob[off - base:end - base]), segidx, off
    raise ValueError("public %r not found in object (have: %s)"
                     % (funcname, sorted(pubs)))


# ---------------------------------------------------------------- DOSBox
def build(func_c_path, cflags, timeout_s):
    """Compile FUNC.C with BC++ 3.1 under DOSBox; return the .OBJ path.

    Builds in a fresh per-run directory (harness/work-runs/run-*)
    so concurrent or successive runs never share FUNC.C/FUNC.OBJ/
    BUILD.LOG. The build is validated from BUILD.LOG: BCC must
    report BCC-EXIT=0 and no Error lines -- a leftover or partial
    object is never accepted on existence alone.
    """
    os.makedirs(RUNS, exist_ok=True)
    run = os.path.join(
        RUNS, "run-%d-%s" % (os.getpid(), secrets.token_hex(3)))
    os.makedirs(run)
    with open(func_c_path, "rb") as f:
        src = f.read()
    with open(os.path.join(run, "FUNC.C"), "wb") as f:
        f.write(src)
    bat = (
        "@ECHO OFF\r\n"
        "PATH C:\\BC31\\BIN\r\n"
        "D:\r\n"
        "CD \\\r\n"
        "C:\\BC31\\BIN\\BCC %s -c FUNC.C > BUILD.LOG\r\n"
        "ECHO BCC-EXIT=%%ERRORLEVEL%% >> BUILD.LOG\r\n"
        "DIR FUNC.OBJ >> BUILD.LOG\r\n"
        "EXIT\r\n" % cflags
    )
    with open(os.path.join(run, "HBUILD.BAT"), "w", newline="") as f:
        f.write(bat)
    tmpl = open(os.path.join(HERE, "dosbox.conf")).read()
    conf = re.sub(r"(?im)^MOUNT\s+D\s+.*$",
                  "MOUNT D " + run, tmpl)
    if conf == tmpl:
        raise RuntimeError("dosbox.conf template has no MOUNT D line "
                           "to retarget at the per-run directory")
    conf_path = os.path.join(run, "dosbox-run.conf")
    with open(conf_path, "w", newline="") as f:
        f.write(conf)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    # Prefer the durable workspace DOSBox (tools/bin/dosbox) — the apt
    # install lives outside home and is lost on VM replacement (2026-11-22:
    # VM replaced ~04:25, apt dosbox gone; workspace copy restored it).
    dosbox_bin = os.path.join(
        os.path.dirname(HERE), "tools", "bin", "dosbox")
    if not (os.path.isfile(dosbox_bin) and os.access(dosbox_bin, os.X_OK)):
        dosbox_bin = "dosbox"
    try:
        r = subprocess.run(
            [dosbox_bin, "-conf", conf_path, "-noconsole"],
            cwd=HERE, env=env, capture_output=True, text=True,
            timeout=timeout_s)
    except subprocess.TimeoutExpired:
        raise RuntimeError("DOSBox build exceeded --timeout %d s"
                           % timeout_s)
    log_path = os.path.join(run, "BUILD.LOG")
    log = open(log_path).read() if os.path.exists(log_path) else "(no log)"
    obj = os.path.join(run, "FUNC.OBJ")
    m = re.search(r"BCC-EXIT=(\d+)", log)
    errors = [ln for ln in log.splitlines() if ln.startswith("Error ")]
    if r.returncode != 0 or not os.path.exists(obj) or m is None \
            or m.group(1) != "0" or errors:
        raise RuntimeError(
            "DOSBox build failed or was not validated (dosbox rc=%d, "
            "BCC-EXIT=%s, %d error lines).\nBUILD.LOG:\n%s"
            % (r.returncode, m.group(1) if m else "?", len(errors), log))
    return obj


# ---------------------------------------------------------------- searching
_POINT_LEVEL_NOTE = (" [point-level location: locate() tests "
                     "containment of a point, not the whole span; "
                     "span-level placement is a separate check "
                     "performed by verification]")


def locate(exe_bytes, parsed, file_off):
    """Describe where a file offset sits: load image segment or overlay.

    Round 8: this is a DIAGNOSTIC, and it must not present a
    first containing entry as uniquely established (round 7
    returned the first containing SegInfo entry outright).
    When several entries contain the offset and disagree on
    the segment offset, the first is named only as a
    CANDIDATE and the ambiguity is stated; when they all
    agree, the shared placement is reported as before.
    Round 9 (GPT's nonblocking diagnostic): locate() tests
    containment of a POINT -- this one file offset -- whereas
    verification tests containment of the WHOLE SPAN. Every
    containing-entry description below is therefore labelled
    a point-level location, with span-level placement named
    as the separate check verification performs, so a
    verified hit whose point-level location text is
    ambiguous (or a point located inside a span that does
    not fit) is not misread as a span-level result."""
    if parsed["exe_start"] <= file_off < parsed["exe_end"]:
        load_off = file_off - parsed["exe_start"]
        hits = []
        for i, s in enumerate(parsed["seginfo"]):
            if s["typ"] == 4:
                continue  # OVERLAY entries are not resident extents
            lo, hi = s["seg"] * 16, s["seg"] * 16 + s["maxoff"]
            if lo <= load_off < hi:
                hits.append((i, s, lo))
        if not hits:
            return ("load image, load offset 0x%x (no SegInfo "
                    "covers it)" % load_off)
        offs = {load_off - lo for _i, _s, lo in hits}
        i, s, lo = hits[0]
        desc = ("SegInfo #%d (%s) seg 0x%04x + 0x%x"
                % (i, parse_mz.TYPES.get(s["typ"], "?"),
                   s["seg"], load_off - lo))
        if len(offs) == 1:
            return ("load image, %s (load offset 0x%x)"
                    % (desc, load_off)) + _POINT_LEVEL_NOTE
        return ("load image, load offset 0x%x: %d SegInfo "
                "entries contain it and disagree on its "
                "segment offset -- placement NOT uniquely "
                "established (first-listed candidate: %s)"
                % (load_off, len(hits), desc)) + _POINT_LEVEL_NOTE
    if parsed["data_region"] and file_off >= parsed["data_region"]:
        hits = [(i, o) for i, o in enumerate(parsed["overlays"])
                if o["file_offset"] <= file_off
                < o["file_offset"] + o["segment_size"]]
        if not hits:
            return "overlay region, offset 0x%x in region" % (
                file_off - parsed["data_region"])
        i, o = hits[0]
        desc = ("overlay #%d (stub seg 0x%04x), offset 0x%x "
                "in overlay" % (i, o["stub_segment"],
                                file_off - o["file_offset"]))
        if len(hits) == 1:
            return desc + _POINT_LEVEL_NOTE
        return ("%s: %d overlays contain this offset -- "
                "placement NOT uniquely established "
                "(first-listed candidate shown)"
                % (desc, len(hits))) + _POINT_LEVEL_NOTE
    return "MZ header area, file offset 0x%x" % file_off


def _unique_seg_off(regions, hit, length):
    """The hit's offset within its containing region, when that
    offset is UNIQUELY established: every region containing the
    whole span must agree on it. Returns None when the hit is
    in no region, or when two containing regions give it
    different segment offsets (parse_mz does not require
    nonoverlapping regions, so a hit can sit in two segments
    whose bases differ -- round 7: taking the FIRST containing
    region made the verdict depend on table order). The result
    is a set reduction, so it is identical for any ordering of
    `regions`."""
    offs = {hit - lo for lo, hi in regions
            if lo <= hit and hit + length <= hi}
    return offs.pop() if len(offs) == 1 else None


def find_all(hay, needle):
    if not needle:
        return []
    out = []
    s = 0
    while True:
        j = hay.find(needle, s)
        if j < 0:
            return out
        out.append(j)
        s = j + 1


def _hits_str(exe_bytes, parsed, hits, cap=20):
    shown = ["0x%x (%s)" % (h, locate(exe_bytes, parsed, h))
             for h in hits[:cap]]
    if len(hits) > cap:
        shown.append("... and %d more" % (len(hits) - cap))
    return shown


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    func_c, funcname = argv[1], argv[2]
    exe = "ORION"
    cflags = "-mm -P-"
    obj_path = None
    no_build = False
    patch = None
    dgroup = None
    timeout_s = 90
    verbose = False
    i = 3
    while i < len(argv):
        a = argv[i]
        if a in ("--exe", "--cflags", "--obj", "--patch", "--dgroup",
                 "--timeout"):
            if i + 1 >= len(argv):
                print("error: %s needs a value" % a)
                return 2
            v = argv[i + 1]
            if a == "--exe":
                exe = v.upper()
            elif a == "--cflags":
                cflags = v
            elif a == "--obj":
                obj_path = v
            elif a == "--patch":
                patch = v
            elif a == "--dgroup":
                dgroup = v
            elif a == "--timeout":
                try:
                    timeout_s = int(v)
                    if timeout_s <= 0:
                        raise ValueError
                except ValueError:
                    print("error: --timeout must be a positive integer")
                    return 2
            i += 2
        elif a == "--no-build":
            no_build = True; i += 1
        elif a == "--verbose":
            verbose = True; i += 1
        else:
            print("unknown arg:", a)
            return 2
    if exe not in GAME:
        print("error: unknown --exe %r (have: %s)"
              % (exe, ", ".join(sorted(GAME))))
        return 2
    exe_path = GAME[exe]
    print("target: %s (%s)" % (exe, exe_path))
    if obj_path is None and not no_build:
        print("BCC flags: %s" % cflags)
        print("compiling %s ..." % func_c)
        try:
            obj_path = build(func_c, cflags, timeout_s)
        except (RuntimeError, OSError) as e:
            print("build error: %s" % e)
            return 2
    elif obj_path is None:
        obj_path = os.path.join(WORK, "FUNC.OBJ")
        print("object: %s (prebuilt; BCC flags not used)" % obj_path)
    else:
        print("object: %s (supplied; BCC flags not used)" % obj_path)
    # Read the object ONCE: the extracted bytes and the FIXUPP
    # records below provably come from the same file snapshot.
    try:
        obj_data = open(obj_path, "rb").read()
        code, func_segidx, func_off = extract_function(obj_data, funcname)
        dgroup_idx, dgroup_segments, all_fixups = parse_dgroup_fixups(
            obj_data)
    except (ValueError, struct.error, IndexError, OSError) as e:
        print("parse error: %s" % e)
        return 2
    if not code:
        print("parse error: function %s extracted to zero bytes"
              % funcname)
        return 2
    seg_fixups = [f for f in all_fixups if f["segidx"] == func_segidx]
    span_lo, span_hi = func_off, func_off + len(code)
    # Fixups are selected by OPERAND RANGE, not by start offset:
    # a fixup whose operand starts before the span and extends
    # into it is relevant -- and can never be fully accounted,
    # because part of its operand lies outside the extracted
    # function. Operand sizes by LOCAT location type (TIS OMF:
    # 0 LOBYTE=1, 1 OFFSET16=2, 2 BASE=2, 3 PTR32=4,
    # 4 HIBYTE=1, 5 OFFSET16(loader)=2, 9 OFFSET32=4,
    # 11 PTR48=6). A fixup whose location type is NOT in this
    # table has an unknown operand width: it is still selected
    # whenever its site offset falls in or beside the span (it
    # is then unaccountable, never silently dropped -- a
    # dropped fixup could leave a false EXACT MATCH).
    LOC_SIZE = {0: 1, 1: 2, 2: 2, 3: 4, 4: 1, 5: 2, 9: 4, 11: 6}

    def _op_range(f):
        sz = LOC_SIZE.get(f["loc"])
        if sz is None:
            return None
        return (f["offset"], f["offset"] + sz)

    in_span = []
    for f in seg_fixups:
        r = _op_range(f)
        if r is not None:
            if r[0] < span_hi and r[1] > span_lo:
                in_span.append(f)
        elif span_lo - 16 <= f["offset"] < span_hi:
            # Unknown width: the widest standard operand is 6
            # bytes; a site within 16 bytes before the span
            # could still reach into it. Select generously --
            # selection only ever makes the verdict stricter.
            in_span.append(f)
    # LIDATA-context fixups (round 6): a LIDATA datoff is an
    # ENCODED iterated-data offset, not a flat expanded-byte
    # position, so the flat screening above can neither place
    # such a fixup inside the span nor establish that it lies
    # outside it. Every LIDATA-context fixup in the function's
    # segment is therefore selected unconditionally and can
    # never be accounted (its owning-record bound is None):
    # the verdict stays UNVERIFIED rather than trusting a
    # screening that does not apply to encoded offsets.
    _in_ids = {id(f) for f in in_span}
    for f in seg_fixups:
        if f.get("lidata_context") and id(f) not in _in_ids:
            in_span.append(f)
    accounted = set()  # id() of fixups consumed by a mechanism below
    # The bytes as compiled, BEFORE any caller substitution:
    # own-segment accounting reads operand values from these,
    # never from the substituted bytes (a substitution could
    # overwrite the very operand being checked).
    raw_code = code
    substituted_ranges = []  # (lo, hi) relative to the function

    def _sub_overlaps(lo, hi):
        """Round 7: caller substitutions must not overlap EACH
        OTHER. Round 6 checked substitutions only against
        own-segment operands; a --dgroup substitution could
        overwrite the segment word of a previously --patched
        far call while both fixups stayed accounted, so the
        bytes searched were neither substitution's claim.
        Composition of overlapping substitutions is not
        supported: any overlap is a caller error."""
        return any(a < hi and lo < b for a, b in substituted_ranges)

    substitutions = 0
    if patch is not None:
        # --patch seg:off,... : patch each far-call FIXUPP site in
        # code order. Sites come from the FIXUPP records (external
        # target, 32-bit pointer location), never from a raw byte
        # scan: each site must sit on a 9A 00000000 placeholder in
        # the compiled bytes, so embedded data or immediates that
        # merely look like the placeholder are never modified, and
        # equality cannot be manufactured at a wrongly chosen site.
        try:
            targets = []
            for spec in patch.split(","):
                seg, off = spec.split(":")
                targets.append((int(seg, 16), int(off, 16)))
        except ValueError:
            print("patch error: malformed target list %r" % patch)
            return 2
        if any(not (0 <= s <= 0xFFFF and 0 <= o <= 0xFFFF)
               for s, o in targets):
            print("patch error: target segment/offset outside "
                  "the 16-bit range in %r" % patch)
            return 2
        sites = [f for f in in_span
                 if f["targ_method"] in (2, 6) and f["loc"] == 3
                 and not f.get("lidata_context")
                 and span_lo <= f["offset"]
                 and f["offset"] + 4 <= span_hi]
        sites.sort(key=lambda f: f["offset"])
        if len(sites) != len(targets):
            print("patch error: %d far-call fixup sites in the "
                  "function, %d patch targets given"
                  % (len(sites), len(targets)))
            return 2
        code = bytearray(code)
        for n, (f, (seg, off)) in enumerate(zip(sites, targets)):
            rel = f["offset"] - func_off
            if f["ledata_end"] is None or \
                    f["offset"] + 4 > f["ledata_end"]:
                print("patch error: fixup #%d at +0x%x is not "
                      "bounded by its owning LEDATA record (ends "
                      "%s)" % (n + 1, rel, f["ledata_end"]))
                return 2
            # Round 8: the placeholder is validated against
            # raw_code, the PRE-substitution bytes -- never
            # against bytes an earlier substitution may have
            # written -- and the protected range covers the
            # 0x9A OPCODE byte at rel - 1 as well as the
            # operand. Round 7 reserved only [rel, rel + 4),
            # so a later substitution over [rel - 2, rel)
            # passed _sub_overlaps() and could replace the
            # opcode while both fixups stayed accounted.
            if rel < 1 or raw_code[rel - 1] != 0x9A or \
                    raw_code[rel:rel + 4] != b"\x00\x00\x00\x00":
                print("patch error: fixup #%d at +0x%x does not sit "
                      "on a 9A 00000000 placeholder" % (n + 1, rel))
                return 2
            if _sub_overlaps(rel - 1, rel + 4):
                print("patch error: fixup #%d at +0x%x overlaps an "
                      "earlier caller substitution (its protected "
                      "range covers the 0x9A opcode byte too) -- "
                      "overlapping substitutions are not supported"
                      % (n + 1, rel))
                return 2
            code[rel:rel + 4] = struct.pack("<HH", off, seg)
            print("patched call #%d at +0x%x -> %04x:%04x"
                  % (n + 1, rel, seg, off))
            accounted.add(id(f))
            substituted_ranges.append((rel - 1, rel + 4))
            substitutions += 1
        code = bytes(code)
    if dgroup is not None:
        # --dgroup off,... : patch each DGROUP reference IN CODE
        # ORDER with the offset taken from the original binary's own
        # references. Bounds are checked against the LEDATA record
        # that owns the fixup, not just the assembled function blob.
        try:
            values = [int(x, 16) for x in dgroup.split(",")]
        except ValueError:
            print("dgroup error: malformed offset list %r" % dgroup)
            return 2
        if any(not (0 <= v <= 0xFFFF) for v in values):
            print("dgroup error: offset outside the 16-bit "
                  "range in %r" % dgroup)
            return 2
        dg = [f for f in in_span
              if is_dgroup_fixup(f, dgroup_idx, dgroup_segments)
              and not f.get("lidata_context")]
        dg.sort(key=lambda f: f["offset"])
        if len(dg) != len(values):
            print("dgroup error: %d DGROUP references found, %d offsets "
                  "given" % (len(dg), len(values)))
            return 2
        code = bytearray(code)
        for n, (f, v) in enumerate(zip(dg, values)):
            o = f["offset"]
            if f["loc"] not in (1, 5):
                print("dgroup error: fixup at segment offset 0x%x "
                      "has location type %d, not a 16-bit offset "
                      "location (1 or 5) -- a 2-byte substitution "
                      "would not cover its operand" % (o, f["loc"]))
                return 2
            if f["ledata_end"] is None or o + 2 > f["ledata_end"]:
                print("dgroup error: fixup at segment offset 0x%x "
                      "overruns its LEDATA record (ends %s)"
                      % (o, f["ledata_end"]))
                return 2
            rel = o - func_off
            if rel < 0 or rel + 2 > len(code):
                print("dgroup error: fixup at +0x%x outside the %d-byte "
                      "function" % (rel, len(code)))
                return 2
            if _sub_overlaps(rel, rel + 2):
                print("dgroup error: fixup at +0x%x overlaps an "
                      "earlier caller substitution (e.g. a "
                      "--patch far call's segment word) -- "
                      "overlapping substitutions are not supported"
                      % rel)
                return 2
            code[rel:rel + 2] = struct.pack("<H", v)
            print("patched dgroup #%d at +0x%x -> 0x%04x"
                  % (n + 1, rel, v))
            accounted.add(id(f))
            substituted_ranges.append((rel, rel + 2))
            substitutions += 1
        code = bytes(code)
    # Account for every remaining in-span fixup. An offset-only
    # fixup (loc 1 or 5) targeting the function's OWN segment is
    # accounted only when ALL of the following hold:
    #   * its operand lies fully inside the span AND fully
    #     inside its owning LEDATA record (a LIDATA-context
    #     fixup has no known LEDATA extent and is never
    #     auto-accounted -- an iterated-data location is not a
    #     flat expanded byte offset);
    #   * it is segment-relative (LOCAT M bit set): a
    #     self-relative fixup's value is computed from the
    #     fixup's own location, not a plain segment offset;
    #   * its frame is method 5 (frame determined by the
    #     target) -- the only frame under which the compiled
    #     offset value is frame-independent;
    #   * it carries no target displacement (a nonzero
    #     displacement is added by the linker, so the compiled
    #     operand alone would not be the final value);
    #   * no caller substitution overwrote any byte of its
    #     operand (the value is read from the PRE-substitution
    #     bytes regardless);
    #   * the operand's compiled value points inside the
    #     function's own span: an intra-function target (a case
    #     label, a jump table inside the span, the function
    #     itself) sits at the same relative position in the
    #     standalone segment and in the whole-program segment,
    #     so the compiled value is reproduced exactly. A value
    #     pointing elsewhere in the segment depends on segment
    #     layout the standalone compile does not reproduce, so
    #     it stays unaccounted.
    # Segment-location fixups are never auto-accounted.
    # Accounting here is only the OBJECT-side half (round 6):
    # an accounted own-segment fixup is additionally validated
    # PER HIT below -- the operand value is an absolute segment
    # offset, so at a candidate hit it points at the same
    # relative byte only when the hit's placement within its
    # segment equals the function's offset in the object's
    # segment. A hit at any other placement leaves the fixup
    # unverified for that hit, however clean the object-side
    # check was.
    unaccounted = []
    own_accounted = set()   # id()s accounted by THIS mechanism
    for f in in_span:
        if id(f) in accounted:
            continue
        r = _op_range(f)
        ok = False
        if r is not None and r[0] >= span_lo and r[1] <= span_hi \
                and f["targ_method"] in (0, 4) \
                and f["target_datum"] == func_segidx \
                and f["loc"] in (1, 5) \
                and f["seg_relative"] \
                and f["frame_method"] == 5 \
                and f["target_disp"] in (None, 0) \
                and f["ledata_end"] is not None \
                and f["ledata_base"] <= f["offset"] \
                and r[1] <= f["ledata_end"]:
            rel = f["offset"] - func_off
            if not any(a < rel + 2 and rel < b
                       for a, b in substituted_ranges):
                val = raw_code[rel] | (raw_code[rel + 1] << 8)
                ok = span_lo <= val < span_hi
        if ok:
            accounted.add(id(f))
            own_accounted.add(id(f))
            continue
        unaccounted.append(f)
    print("compiled %s: %d bytes" % (funcname, len(code)))
    if verbose:
        print("  hex: %s" % code.hex())
    try:
        # Read the executable ONCE and parse that snapshot: the
        # searched bytes and the layout provably describe the
        # same file.
        exe_bytes = open(exe_path, "rb").read()
        parsed = parse_mz.parse(exe_path, data=exe_bytes)
    except (ValueError, OSError) as e:
        print("parse error: target executable: %s" % e)
        return 2

    # A hit counts only when the function's ENTIRE span is
    # contained in a single reference region -- a resident
    # SegInfo segment (DATA/CODE/STUB) or one overlay payload.
    # A hit that merely starts inside the load image but
    # straddles a segment or payload boundary is reported, not
    # counted: the reference layout has no such span.
    regions = []
    for s in parsed["seginfo"]:
        if s["typ"] == 4:
            continue  # OVERLAY entries are not resident extents
        lo = parsed["exe_start"] + s["seg"] * 16
        regions.append((lo, lo + s["maxoff"]))
    for o in parsed["overlays"]:
        regions.append((o["file_offset"],
                        o["file_offset"] + o["segment_size"]))

    def _contained(off, length):
        return any(lo <= off and off + length <= hi
                   for lo, hi in regions)

    # Cross-check the reference's own MZ relocation table: a
    # relocation site whose word intersects a resident hit must
    # be fully inside the span AND be exactly the SEGMENT WORD
    # of an accounted OBJ fixup -- otherwise the bytes there
    # are link-layout values the standalone compile cannot
    # have produced, and the hit is not verified. A site
    # straddling the span boundary fails the hit outright.
    # (The MZ table covers the resident image only; overlay
    # payloads carry no MZ relocation sites.)
    # Round 6: the cross-check is built from exact segment-word
    # sites only, never from whole-operand containment. Round 5
    # credited ANY accounted operand covering the word, so a
    # relocation on the OFFSET word of a patched far call
    # (9A off16:seg16, LOC 3) was "satisfied" by the call's
    # operand even though no accounted fixup explains a
    # relocation there. The segment word of a fixup operand is
    # at a fixed position per LOC: LOC 2 (BASE) the whole
    # operand; LOC 3 (PTR32) bytes 2-3; LOC 11 (PTR48) bytes
    # 4-5. Offset-only fixups (LOC 1/5, e.g. DGROUP and
    # own-segment substitutions) have no segment word and can
    # never satisfy a relocation site. Round 7: the check stays
    # ONE-WAY (see the module docstring) -- it never proves a
    # patched segment word HAS a required MZ relocation -- and
    # duplicate or overlapping MZ relocation words inside a
    # span fail the hit (one accounted site cannot explain two
    # loader relocations).
    reloc_sites = sorted(seg * 16 + off
                         for off, seg in parsed["relocs"])

    def _seg_word_site(f):
        rel = f["offset"] - func_off
        if f["loc"] == 2:
            return (rel, rel + 2)
        if f["loc"] == 3:
            return (rel + 2, rel + 4)
        if f["loc"] == 11:
            return (rel + 4, rel + 6)
        return None

    accounted_seg_sites = sorted(
        site for f in in_span
        if id(f) in accounted
        and (site := _seg_word_site(f)) is not None)

    def _reloc_ok(hit):
        if not (parsed["exe_start"] <= hit < parsed["exe_end"]):
            return True
        load_off = hit - parsed["exe_start"]
        span_end = load_off + len(code)
        prev_inside = None
        for s in reloc_sites:
            if s + 2 <= load_off or s >= span_end:
                continue  # the site word does not touch the span
            # The site word INTERSECTS the span. A word that
            # straddles the span boundary is partly link-layout
            # data inside this function's bytes: it must fail,
            # not be ignored. A fully-inside word must be
            # EXACTLY the segment-word site of an accounted
            # fixup -- containment by a wider operand does not
            # count.
            if s < load_off or s + 2 > span_end:
                return False
            # Round 7: one accounted site cannot explain two
            # relocation words. reloc_sites is sorted, so a
            # duplicate entry for the same linear word, or a
            # second word overlapping the previous inside word,
            # shows up as s < prev + 2 -- the loader would
            # apply BOTH relocations to (partly) the same
            # bytes, which no single fixup accounts for. Such
            # a span cannot verify.
            if prev_inside is not None and s < prev_inside + 2:
                return False
            prev_inside = s
            rel = s - load_off
            if (rel, rel + 2) not in accounted_seg_sites:
                return False
        return True

    def _hit_seg_off(hit):
        """The hit's offset within its containing reference
        region (resident segment or overlay payload), uniquely
        established (round 7: see _unique_seg_off -- a hit in
        two regions with different bases is ambiguous, never
        resolved by table order), or None."""
        return _unique_seg_off(regions, hit, len(code))

    def _ownseg_ok(hit):
        """Linked-placement validation for own-segment fixups
        (round 6): the operand value is an absolute segment
        offset in the OBJECT's layout. At a hit placed at
        segment offset P, the corresponding relative target
        sits at P + (val - func_off); the bytes at the hit
        still read val, so they point at the same relative
        byte only when P == func_off. Any other placement
        leaves every own-segment-accounted fixup unverified
        for this hit."""
        if not own_accounted:
            return True
        so = _hit_seg_off(hit)
        return so is not None and so == func_off

    all_hits = find_all(exe_bytes, code)
    hits = [h for h in all_hits if _contained(h, len(code))]
    if len(hits) < len(all_hits):
        print("  %d byte hit(s) ignored: not fully contained in "
              "one SegInfo segment or overlay payload (outside "
              "the load image, or straddling a boundary)"
              % (len(all_hits) - len(hits)))
    # Round 8: unique placement is a gate for EVERY verified
    # hit, independent of fixup accounting. Round 7 consulted
    # _unique_seg_off() only through _ownseg_ok(), which
    # returns True immediately when no own-segment fixup was
    # accounted -- so a plain no-fixup function whose hit was
    # contained in two regions with different bases verified
    # as EXACT MATCH at an ambiguous placement. The func_off
    # equality check inside _ownseg_ok() stays specific to
    # own-segment fixups; the gate here asks only that a
    # unique segment offset EXIST.
    def _placement_ok(hit):
        return _hit_seg_off(hit) is not None

    verified = [h for h in hits
                if _placement_ok(h) and _reloc_ok(h)
                and _ownseg_ok(h)]
    if hits and not verified:
        _place_fail = [h for h in hits if not _placement_ok(h)]
        _reloc_fail = [h for h in hits
                       if _placement_ok(h) and not _reloc_ok(h)]
        _ownseg_fail = [h for h in hits
                        if _placement_ok(h) and _reloc_ok(h)
                        and not _ownseg_ok(h)]
        _reasons = []
        if _place_fail:
            _reasons.append(
                "%d hit(s) have no uniquely established "
                "placement: the span is contained in regions "
                "that disagree on its segment offset (or in "
                "no single region), so no verified verdict "
                "may rest on them" % len(_place_fail))
        if _reloc_fail:
            _reasons.append(
                "%d hit(s) have a reference relocation site "
                "inside the span that is not the segment-word "
                "site of an accounted fixup -- the bytes there "
                "are link-layout values, not evidence of this "
                "function" % len(_reloc_fail))
        if _ownseg_fail:
            _reasons.append(
                "%d hit(s) sit at a linked placement where the "
                "accounted own-segment fixup operand(s) do not "
                "point at the same relative byte as in the "
                "object (hit placement != object offset 0x%x)"
                % (len(_ownseg_fail), func_off))
        print("UNVERIFIED MATCH: %d contained byte hit(s), but "
              "none verifies: %s."
              % (len(hits), "; ".join(_reasons)))
        return 1
    hits = verified
    if hits:
        for h in hits[:20]:
            print("  file offset 0x%x -> %s"
                  % (h, locate(exe_bytes, parsed, h)))
        if len(hits) > 20:
            print("  ... and %d more" % (len(hits) - 20))
        if unaccounted:
            print("UNVERIFIED MATCH: %d byte hit(s), but %d fixup(s) "
                  "in the function span are unaccounted for (offsets "
                  "%s) -- the compiled bytes contain link-layout "
                  "placeholders this run did not resolve, so the hit "
                  "is not a verified match."
                  % (len(hits), len(unaccounted),
                     ", ".join("0x%x" % (f["offset"] - func_off)
                               for f in unaccounted[:8])))
            return 1
        if substitutions:
            print("MATCH AFTER SUBSTITUTIONS: %d hit(s); %d "
                  "link-layout value(s) were supplied by the caller "
                  "(see patched lines above) -- equality modulo those "
                  "values, not raw byte equality." % (len(hits),
                                                      substitutions))
        else:
            print("EXACT MATCH: %d hit(s)" % len(hits))
        return 0

    print("NO exact match (%d bytes)." % len(code))
    if unaccounted:
        print("note: %d unaccounted fixup(s) in the span (offsets %s)"
              % (len(unaccounted),
                 ", ".join("0x%x" % (f["offset"] - func_off)
                           for f in unaccounted[:8])))
    # Diagnostic 1: core without prologue/epilogue.
    # Prologue is `55 8b ec` (push bp; mov bp,sp); epilogue ends `5d cb`
    # (pop bp; retf) or `5d c3` (pop bp; ret). Strip both ends.
    core = code
    if core[:3] == bytes.fromhex("558bec"):
        core = core[3:]
    if core[-2:] in (bytes.fromhex("5dcb"), bytes.fromhex("5dc3")):
        core = core[:-2]
    if core:
        chits = find_all(exe_bytes, core)
        print("core search (%d bytes, prologue/epilogue stripped): %s"
              % (len(core), _hits_str(exe_bytes, parsed, chits)
                 or "no hits"))
    else:
        print("core search skipped: stripping leaves an empty core")
    # Diagnostic 2: first bytes (prologue + start) — catches a function
    # that exists but with a different body.
    head = code[:12]
    hhits = find_all(exe_bytes, head)
    print("prologue+start search (%d bytes): %s"
          % (len(head), _hits_str(exe_bytes, parsed, hhits) or "no hits"))
    # Diagnostic 3: byte-level diff against the closest core hit is left to
    # the caller (objdump the region at a reported hit and compare).
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
