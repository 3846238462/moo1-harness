#!/usr/bin/env python3
"""omf.py -- OMF (Intel OBJ) parse/write library for Phase 2 build.

Parses an OBJ into records; FIXUPP records are parsed into
subrecords (LOCAT/FIXDAT/frame datum/target datum/target
displacement) with byte-exact re-emission. The round-trip property
(parse -> write == original bytes) is validated against every OBJ
the toolchain produces here (564 files, all byte-exact).

Record model: each record is a dict {type, payload}; FIXUPP
records additionally carry 'subs': a list of subrecord dicts:
  thread: {kind:'thread', raw(bytes), index, thread_type,
           number, method}                 (passed through raw)
  fixup:  {kind:'fixup', loc, datoff, b0_top,
           fixdat (raw FIXDAT byte),
           frame_method, frame_datum (index or None),
           frame_is_thread, frame_thread,
           target_method, target_datum (index or None),
           target_is_thread, target_thread,
           target_disp (bytes or None)}
FIXUPP data offsets are relative to the start of the preceding
LEDATA record's data (OMF rule); LEDATA records carry their own
absolute segment offset.

Decoding contract (spec: TIS OMF v1.1 / IBM OS/2 OMF Rev. 11
section 5.23; research note release-research/option3-audit/
round4/omf-spec-research.md):
  * Indices are OMF indices (1 byte if < 0x80, else 2 bytes) in
    every position, including LEDATA/LIDATA segment indices.
  * THREAD subrecord header: bit 6 (D) set = FRAME thread,
    clear = TARGET thread; method in bits 4-2 (full 3 bits for
    frame threads, low 2 bits only for target threads); thread
    number in bits 1-0. The conditional Index follows iff the
    method is 0, 1 or 2 -- for frame threads it is absent at
    F4/F5. Method 3 (explicit frame number) is unsupported by
    linkers and rejected, as are frame methods 6/7.
  * FIXDAT: F(7) | FRAME(6-4) | T(3) | P(2) | TARGT(1-0).
    Thread numbers are 2 bits (mask 0x03); the P bit is NOT
    part of a thread number -- with T=1 it supplies bit 2 of
    the target method (the thread stores only the low 2 bits).
  * A FIXDAT side given by thread is resolved against the
    module's THREAD definitions; an unresolvable reference
    raises ValueError instead of silently misdecoding. (The
    corpus contains no thread references; THREAD subrecords
    themselves pass through raw.)
  * Target displacement: under this module's declared dialect
    profile (see DIALECT PROFILES below) a displacement is
    consumed when P=0 AND the full target method is 0 or 1
    (SEGDEF/GRPDEF targets): 2 bytes in a 0x9C record, 4 in
    0x9D. For EXTDEF targets (method 2) BCC 3.1 emits NO
    displacement even when P=0 -- proven on this corpus:
    FIXDAT 0x12/0x52 (4,030 fixups) walk exactly to their
    records' ends with no displacement bytes, and consuming
    two bytes there desynchronises the walk. An out-of-corpus
    stream carrying an EXTDEF displacement aborts the parse
    (exact-consumption check) rather than being silently
    misread -- UNLESS the record is dialect-ambiguous (below).

DIALECT PROFILES (round 5): the displacement rule above is a
Borland C++ 3.1 compatibility behaviour, NOT universal OMF --
the specification text says a displacement follows the target
datum whenever P=0. Applying the BCC rule unconditionally
would silently mis-decode a standards-conforming stream: the
payload c4 00 52 01 00 01 is one fixup (frame method 5,
EXTDEF target 1, displacement 00 01) under the specification,
but a fixup plus a spurious THREAD definition under the BCC
rule, and BOTH parses reach the record end, so neither the
exact-consumption check nor byte-exact round-trip can detect
the error. This module therefore declares its profile
explicitly:

  * DIALECT = "bcc31" is the default and the only profile
    under which the BCC displacement rule applies. Every
    FIXUPP record parsed under it is ALSO shadow-parsed under
    the strict specification rule ("strict-omf"); if the
    strict parse succeeds AND yields different fixup
    semantics, the record is dialect-ambiguous -- its
    producer cannot be established as BCC 3.1 -- and parsing
    raises DialectError. A strict parse that fails, or that
    agrees, leaves the BCC parse standing. (Corpus check,
    round 5: 1,771 FIXUPP records, 0 ambiguous.)
  * parse_fixupp(..., dialect="strict-omf") applies the
    specification rule directly (displacement iff P=0) for
    callers that explicitly want it; no shadow check runs.
  * Obj(data, dialect=...) and load(path, dialect=...)
    thread the profile through. Consumers must state their
    profile; the default exists because this project's inputs
    are BCC 3.1 output by construction (the harness compiles
    with BCC 3.1; the corpus is BCC 3.1 output).
  * LIMITS of the shadow check (round 6, stated plainly): the
    check is CONSERVATIVE REJECTION of records that both
    IMPLEMENTED grammars accept with different semantics; it
    is not producer detection, and it does not prove a record
    is or is not BCC 3.1 output. The implemented strict
    grammar is a SUBSET of the standard (unsupported forms
    raise), so a shadow-parse failure is not proof that no
    standards reading exists, and a shadow-parse success is
    not full standards validity either (neither parser checks
    datum indices against the module's definition tables, for
    example). The check is also PER-RECORD: evidence at module
    scope -- a later FIXUPP referencing a THREAD that only
    one reading defined, say -- can in principle disambiguate
    a stream this check rejects, because the later record is
    never reached. Such a stream is rejected anyway: the
    check claims only "this record, taken alone, fits both
    implemented grammars with different meanings", and a
    caller that has module-scope evidence for its dialect
    should say so by choosing the strict profile explicitly
    rather than asking the check to guess.
  * Record numbers: FIXUPP 0x9C/0x9D, PUBDEF 0x90/0x91,
    LEDATA 0xA0/0xA1, LIDATA 0xA2/0xA3 (odd = 32-bit form).
    0x9E is unassigned in the Intel numeric list; 0x92 is
    LOCSYM, a PUBDEF-format debug record linkers ignore.
  * LIDATA (0xA2) is NOT LEDATA32 (0xA1): fixups() tracks
    LIDATA/LIDATA32 records for segment context (segment index
    + base offset) without expanding the iterated data.
  * Duplicate LEDATA records at the same base with different
    bytes raise ValueError -- silently overwriting one with
    the other would hide a genuine conflict from consumers.
  * write() reuses a record's original checksum byte when the
    re-emitted payload is byte-identical to the parsed payload,
    so records whose checksum was encoded as 0 (absent) also
    round-trip; modified records get a freshly computed checksum.
"""
import struct

REC_NAMES = {
    0x80: "THEADR", 0x82: "LHEADR", 0x84: "COMENT", 0x88: "MODEND",
    0x8A: "MODEND32", 0x8C: "EXTDEF", 0x8E: "TYPDEF", 0x90: "PUBDEF",
    0x91: "PUBDEF32", 0x92: "LOCSYM", 0x94: "LINNUM", 0x96: "LNAMES",
    0x98: "SEGDEF",
    0x9A: "GRPDEF", 0x9C: "FIXUPP", 0x9D: "FIXUPP32", 0xA0: "LEDATA",
    0xA1: "LEDATA32", 0xA2: "LIDATA", 0xA3: "LIDATA32",
    0xA4: "BAKPAT", 0xA6: "LEXTDEF",
    0xA8: "LPUBDEF", 0xAA: "LCOMDEF", 0xB0: "COMDEF", 0xB2: "LINSYM",
    0xB4: "ALIAS", 0xB6: "NBKPAT", 0xB8: "LLNAMES", 0xBC: "VERDEF",
    0xBE: "VENDEF", 0xC0: "CEXTDEF", 0xC2: "COMDAT", 0xC3: "SSINT",
    0xC4: "LPUBDEF32",
}


def omf_index(d, pos):
    b = d[pos]
    if b < 0x80:
        return b, pos + 1
    return ((b & 0x7F) << 8) | d[pos + 1], pos + 2


def put_index(v):
    if v < 0x80:
        return bytes([v])
    return bytes([0x80 | (v >> 8), v & 0xFF])


def _checksum(payload_with_type):
    return (-sum(payload_with_type)) & 0xFF


DIALECT_BCC31 = "bcc31"
DIALECT_STRICT = "strict-omf"
DIALECTS = (DIALECT_BCC31, DIALECT_STRICT)


class DialectError(ValueError):
    """A FIXUPP record parses under both the BCC 3.1 profile
    and strict OMF with different fixup semantics, so its
    producer's dialect cannot be established and neither parse
    may be trusted."""


def _fixup_signature(subs):
    """The semantically load-bearing fields of the fixup
    subrecords in one parse, for cross-dialect comparison.
    THREAD definitions are excluded: they are identical under
    both profiles by construction, and a trailing byte range
    reinterpreted as THREAD definitions under one profile is
    exactly the ambiguity the fixup fields expose."""
    return tuple(
        (s["loc"], s["datoff"], s["frame_method"],
         s["frame_datum"], s["target_method"], s["target_datum"],
         s["target_disp"])
        for s in subs if s["kind"] == "fixup")


def _parse_thread_sub(payload, pos):
    """Decode one THREAD subrecord starting at pos.

    Layout (TIS OMF v1.1 / IBM OS/2 OMF 5.23.3): byte0 bit7 = 0
    (vs. FIXUP's 1), bit6 = D (1 = FRAME thread, 0 = TARGET
    thread), bit5 = 0, bits 4-2 = method, bits 1-0 = thread
    number. For target threads only the low 2 bits of the
    method field are stored (the high bit comes from the P bit
    at each FIXUP use site). The conditional Index follows iff
    the method is 0, 1 or 2: for frame threads it is absent at
    F4 (frame = previous LEDATA/LIDATA segment) and F5 (frame
    = target's segment). Method 3 would carry an explicit
    frame number, which linkers do not support -- rejected,
    as are frame methods 6/7. Returns (sub_dict, new_pos).
    """
    b0 = payload[pos]
    ttype = "frame" if (b0 & 0x40) else "target"
    number = b0 & 0x03
    p = pos + 1
    idx = None
    if ttype == "frame":
        method = (b0 >> 2) & 0x07
        if method in (0, 1, 2):
            idx, p = omf_index(payload, p)
        elif method == 3:
            raise ValueError(
                "THREAD frame method 3 (explicit frame number) "
                "is not supported by linkers")
        elif method in (6, 7):
            raise ValueError("invalid THREAD frame method %d"
                             % method)
    else:
        method = (b0 >> 2) & 0x03
        if method == 3:
            raise ValueError(
                "THREAD target method 3 (explicit frame number) "
                "is not supported by linkers")
        idx, p = omf_index(payload, p)
    return ({"kind": "thread", "raw": payload[pos:p], "index": idx,
             "thread_type": ttype, "number": number,
             "method": method}, p)


def parse_fixupp(payload, threads=None, is32=False,
                 dialect=DIALECT_BCC31):
    """Parse a FIXUPP record payload into subrecords.

    Subrecord layout (TIS OMF v1.1 / IBM OS/2 OMF 5.23):
      FIXUP: LOCAT (2 bytes: 11LLLLDD + low offset byte), FIXDAT
      (F(7) | FRAME(6-4) | T(3) | P(2) | TARGT(1-0)), Frame Datum
      (an index iff the frame method is 0-2; a 2-byte frame
      number iff it is 3; absent at 4/5), Target Datum (an index
      for target methods 0,1,2,4,5,6), Target Displacement (see
      the dialect rule below). THREAD: one header byte plus a
      conditional Index (see _parse_thread_sub).
    Thread numbers are 2 bits wide (mask 0x03); when T=1 the P
    bit completes the target method from the thread's stored
    low 2 bits. `is32` marks a FIXUPP32 (0x9D) record.
    `threads`, if given, is a dict {"frame": {num: (method,
    datum)}, "target": {...}} of THREAD definitions seen so far
    in the module; it is updated in place as THREAD subrecords
    are met -- TRANSACTIONALLY (round 6): the parse runs on
    private copies and the caller's dicts are updated only
    when the record parses AND passes the shadow check, so a
    rejected record (malformed, or dialect-ambiguous) leaves
    no thread definitions behind for a caller that catches the
    error and continues with other records. A by-thread
    reference that cannot be resolved raises ValueError --
    failing closed beats misdecoding.

    Dialect rule for the target displacement: under the
    "bcc31" profile (the default) a displacement is consumed
    iff P=0 and the full target method is 0 or 1; under
    "strict-omf" iff P=0 (any target method). Under "bcc31"
    the record is additionally shadow-parsed under the strict
    rule and a DialectError is raised when both parses succeed
    with different fixup semantics (see the module docstring).
    """
    if dialect not in DIALECTS:
        raise ValueError("unknown OMF dialect profile %r (have: "
                         "%s)" % (dialect, ", ".join(DIALECTS)))
    if threads is None:
        threads = {"frame": {}, "target": {}}
    pre_state = {"frame": dict(threads["frame"]),
                 "target": dict(threads["target"])}
    # Transactional parse (round 6): work on private copies of
    # the thread dicts and commit them to the caller's dicts
    # only after the primary parse AND the shadow check have
    # both succeeded. Before this, a record the shadow check
    # rejected had already registered its THREAD definitions
    # in the caller's state, so a caller catching DialectError
    # continued with poisoned thread definitions.
    work = {"frame": dict(threads["frame"]),
            "target": dict(threads["target"])}
    try:
        subs = _parse_fixupp_as(payload, work, is32, dialect)
    except IndexError as e:
        # A truncated record can walk a datum read off the end
        # of the payload; surface that as the documented error
        # type, not a bare IndexError.
        raise ValueError("truncated FIXUPP subrecord (%s)" % e)
    if dialect == DIALECT_BCC31:
        # The shadow parse starts from the SAME thread state
        # the primary parse saw (the snapshot above), so any
        # semantic difference is the record's own ambiguity,
        # not state drift.
        _shadow_check(payload, subs, is32, pre_state)
    for _kind in ("frame", "target"):
        threads[_kind].clear()
        threads[_kind].update(work[_kind])
    return subs


def _shadow_check(payload, subs, is32, threads):
    """Raise DialectError if `payload` also parses under the
    strict specification rule with different fixup semantics.
    `threads` is a scratch copy of the thread state; the strict
    parse may mutate it freely."""
    try:
        alt = _parse_fixupp_as(payload, threads, is32,
                               DIALECT_STRICT)
    except (ValueError, IndexError):
        # A strict-parse failure (including a walk off the end
        # of the payload) means only that the IMPLEMENTED
        # strict grammar does not accept the record. That
        # grammar is a subset of the standard (see the module
        # docstring), so the failure is NOT proof that no
        # standards-conforming reading exists. The BCC parse
        # stands because the shadow check's contract is
        # narrower: it rejects only records that BOTH
        # implemented grammars accept with different fixup
        # semantics, and this record is not one of those.
        return
    if _fixup_signature(alt) != _fixup_signature(subs):
        raise DialectError(
            "FIXUPP record is dialect-ambiguous: it parses "
            "under both the bcc31 profile and strict OMF with "
            "different fixup semantics (payload starts %s); "
            "the producer's dialect cannot be established, so "
            "neither parse is trusted"
            % payload[:8].hex())


def _parse_fixupp_as(payload, threads, is32, dialect):
    subs = []
    pos = 0
    while pos < len(payload):
        b0 = payload[pos]
        if b0 < 0x80:
            sub, pos = _parse_thread_sub(payload, pos)
            threads[sub["thread_type"]][sub["number"]] = (
                sub["method"], sub["index"])
            subs.append(sub)
            continue
        loc = (b0 >> 2) & 0x0F
        datoff = ((b0 & 0x03) << 8) | payload[pos + 1]
        b0_top = b0 & 0xC0
        fixdat = payload[pos + 2]
        p = pos + 3
        f_bit = bool(fixdat & 0x80)
        t_bit = bool(fixdat & 0x08)
        p_bit = (fixdat >> 2) & 0x01
        frame_datum = None
        frame_thread = None
        frame_number = False
        if f_bit:
            frame_thread = (fixdat >> 4) & 0x03
            if frame_thread not in threads["frame"]:
                raise ValueError(
                    "FIXUPP references undefined frame thread %d"
                    % frame_thread)
            frame_method, frame_datum = threads["frame"][frame_thread]
        else:
            frame_method = (fixdat >> 4) & 0x07
            if frame_method in (0, 1, 2):
                frame_datum, p = omf_index(payload, p)
            elif frame_method == 3:
                if p + 2 > len(payload):
                    raise ValueError("truncated frame number in "
                                     "FIXUPP subrecord")
                frame_datum = payload[p] | (payload[p + 1] << 8)
                frame_number = True
                p += 2
            elif frame_method in (6, 7):
                raise ValueError("invalid FIXUPP frame method %d"
                                 % frame_method)
        target_datum = None
        target_thread = None
        if t_bit:
            target_thread = fixdat & 0x03
            if target_thread not in threads["target"]:
                raise ValueError(
                    "FIXUPP references undefined target thread %d"
                    % target_thread)
            t_low, target_datum = threads["target"][target_thread]
            target_method = (t_low & 0x03) | (p_bit << 2)
        else:
            target_method = fixdat & 0x07
            if target_method in (3, 7):
                raise ValueError("invalid FIXUPP target method %d"
                                 % target_method)
            target_datum, p = omf_index(payload, p)
        target_disp = None
        if dialect == DIALECT_BCC31:
            want_disp = p_bit == 0 and target_method in (0, 1)
        else:  # strict-omf: the specification rule
            want_disp = p_bit == 0
        if want_disp:
            width = 4 if is32 else 2
            if p + width > len(payload):
                raise ValueError("truncated target displacement "
                                 "in FIXUPP subrecord")
            target_disp = bytes(payload[p:p + width])
            p += width
        subs.append({"kind": "fixup", "loc": loc, "datoff": datoff,
                     "b0_top": b0_top,
                     "fixdat": fixdat,
                     "frame_method": frame_method,
                     "frame_datum": frame_datum,
                     "frame_number": frame_number,
                     "frame_is_thread": f_bit,
                     "frame_thread": frame_thread,
                     "target_method": target_method,
                     "target_datum": target_datum,
                     "target_is_thread": t_bit,
                     "target_thread": target_thread,
                     "target_disp": target_disp})
        pos = p
    if pos != len(payload):
        raise ValueError("FIXUPP parse consumed %d of %d"
                         % (pos, len(payload)))
    return subs


def emit_fixupp(subs):
    out = bytearray()
    for s in subs:
        if s["kind"] == "thread":
            out += s["raw"]
            continue
        datoff = s["datoff"]
        out.append(s.get("b0_top", 0xC0) | (s["loc"] << 2)
                   | ((datoff >> 8) & 0x03))
        out.append(datoff & 0xFF)
        out.append(s["fixdat"])
        if not s.get("frame_is_thread"):
            if s.get("frame_number"):
                out += struct.pack("<H", s["frame_datum"])
            elif s["frame_method"] in (0, 1, 2):
                out += put_index(s["frame_datum"])
        if not s.get("target_is_thread"):
            out += put_index(s["target_datum"])
        if s.get("target_disp"):
            out += s["target_disp"]
    return bytes(out)


class Obj:
    def __init__(self, data, dialect=DIALECT_BCC31):
        if dialect not in DIALECTS:
            raise ValueError("unknown OMF dialect profile %r"
                             % (dialect,))
        self.dialect = dialect
        self.records = []          # list of {type, payload, cksum}
        threads = {"frame": {}, "target": {}}
        i = 0
        while i < len(data):
            if i + 3 > len(data):
                raise ValueError("truncated record header at %d of %d"
                                 % (i, len(data)))
            rt = data[i]
            rl = data[i + 1] | (data[i + 2] << 8)
            if rl < 1 or i + 3 + rl > len(data):
                raise ValueError(
                    "record at %d declares %d bytes, overruns file "
                    "(%d bytes)" % (i, rl, len(data)))
            payload = data[i + 3:i + 3 + rl - 1]
            rec = {"type": rt, "payload": bytes(payload),
                   "cksum": data[i + 3 + rl - 1]}
            if rt in (0x9C, 0x9D):
                rec["subs"] = parse_fixupp(payload, threads,
                                           is32=(rt == 0x9D),
                                           dialect=dialect)
            self.records.append(rec)
            i += 3 + rl
        if i != len(data):
            raise ValueError("trailing bytes: parsed %d of %d"
                             % (i, len(data)))

    def write(self):
        out = bytearray()
        for rec in self.records:
            if "subs" in rec:
                payload = emit_fixupp(rec["subs"])
            else:
                payload = rec["payload"]
            body = bytes([rec["type"]]) + \
                struct.pack("<H", len(payload) + 1) + payload
            if rec.get("cksum") is not None and \
                    payload == rec["payload"]:
                ck = rec["cksum"]
            else:
                ck = _checksum(body)
            out += body + bytes([ck])
        return bytes(out)

    # ---------- typed views ----------
    def lnames(self):
        names = []
        for rec in self.records:
            if rec["type"] == 0x96:
                pos = 0
                p = rec["payload"]
                while pos < len(p):
                    n = p[pos]
                    names.append(p[pos + 1:pos + 1 + n].decode(
                        "ascii", "replace"))
                    pos += 1 + n
        return names

    def segdefs(self):
        """[{idx, name, class, length, acbp}] 1-based idx order."""
        names = self.lnames()
        out = []
        for rec in self.records:
            if rec["type"] != 0x98:
                continue
            p = rec["payload"]
            acbp = p[0]
            a = acbp >> 5
            pos = 1
            if a == 0:
                _, pos = omf_index(p, pos)
                pos += 1
            length = p[pos] | (p[pos + 1] << 8)
            pos += 2
            ni, pos = omf_index(p, pos)
            ci, pos = omf_index(p, pos)
            out.append({"idx": len(out) + 1, "acbp": acbp,
                        "length": length,
                        "name": names[ni - 1] if 0 < ni <= len(names)
                        else "?",
                        "class": names[ci - 1] if 0 < ci <= len(names)
                        else "?"})
        return out

    def extdefs(self):
        """EXTDEF names in order (1-based when referenced)."""
        names = []
        for rec in self.records:
            if rec["type"] == 0x8C:
                pos = 0
                p = rec["payload"]
                while pos < len(p):
                    n = p[pos]
                    names.append(p[pos + 1:pos + 1 + n].decode(
                        "ascii", "replace"))
                    pos += 1 + n
                    _, pos = omf_index(p, pos)  # type index
        return names

    def pubdefs(self):
        """[{name, segidx, offset, grpidx}] from PUBDEF (0x90,
        2-byte entry offsets) and PUBDEF32 (0x91, 4-byte entry
        offsets) records. The header is a group index followed
        ALWAYS by a segment index; a 2-byte frame number follows
        only when both indices are 0."""
        out = []
        for rec in self.records:
            if rec["type"] not in (0x90, 0x91):
                continue
            is32 = rec["type"] == 0x91
            p = rec["payload"]
            pos = 0
            grpidx, pos = omf_index(p, pos)
            segidx, pos = omf_index(p, pos)
            if grpidx == 0 and segidx == 0:
                # frame number follows (absolute publics)
                pos += 2
                segidx = None
            while pos < len(p):
                n = p[pos]
                name = p[pos + 1:pos + 1 + n].decode("ascii",
                                                     "replace")
                pos += 1 + n
                if is32:
                    off = struct.unpack_from("<I", p, pos)[0]
                    pos += 4
                else:
                    off = p[pos] | (p[pos + 1] << 8)
                    pos += 2
                _, pos = omf_index(p, pos)  # type index
                out.append({"name": name, "segidx": segidx,
                            "offset": off, "grpidx": grpidx})
        return out

    def ledata(self):
        """{segidx: {offset: bytes}} from LEDATA/LEDATA32 records.

        Segment indices are OMF indices (variable width). LIDATA
        (0xA2) is not expanded here -- iterated data has no flat
        byte view; use fixups() for its segment context. A second
        LEDATA record at a base already defined with DIFFERENT
        bytes raises ValueError: overwriting it silently would
        hide the conflict from every consumer of this view.
        """
        out = {}
        for rec in self.records:
            if rec["type"] == 0xA0:
                p = rec["payload"]
                segidx, pos = omf_index(p, 0)
                off = p[pos] | (p[pos + 1] << 8)
                data = p[pos + 2:]
            elif rec["type"] == 0xA1:
                p = rec["payload"]
                segidx, pos = omf_index(p, 0)
                off = struct.unpack_from("<I", p, pos)[0]
                data = p[pos + 4:]
            else:
                continue
            prev = out.setdefault(segidx, {}).get(off)
            if prev is not None and prev != data:
                raise ValueError(
                    "conflicting LEDATA records for segment %d "
                    "at offset %#x (%d vs %d bytes)"
                    % (segidx, off, len(prev), len(data)))
            out[segidx][off] = data
        return out

    def fixups(self):
        """Flat list of fixup subrecords with their LEDATA context:
        {segidx, absoff, loc, frame_method, frame_datum,
         target_method, target_datum, target_disp, sub, rec}.

        Context comes from the preceding LEDATA (0xA0), LEDATA32
        (0xA1), LIDATA (0xA2), or LIDATA32 (0xA3) record -- only
        the segment index and base offset are read from LIDATA
        records (the iterated data itself is not expanded)."""
        out = []
        cur_segidx, cur_base = None, 0
        for rec in self.records:
            if rec["type"] in (0xA0, 0xA1, 0xA2, 0xA3):
                p = rec["payload"]
                cur_segidx, pos = omf_index(p, 0)
                if rec["type"] in (0xA1, 0xA3):
                    cur_base = struct.unpack_from("<I", p, pos)[0]
                else:
                    cur_base = p[pos] | (p[pos + 1] << 8)
            elif rec["type"] in (0x9C, 0x9D) and cur_segidx is not None:
                for s in rec["subs"]:
                    if s["kind"] == "fixup":
                        out.append({"segidx": cur_segidx,
                                    "absoff": cur_base + s["datoff"],
                                    "loc": s["loc"],
                                    "frame_method": s["frame_method"],
                                    "frame_datum": s["frame_datum"],
                                    "target_method": s["target_method"],
                                    "target_datum": s["target_datum"],
                                    "target_disp": s.get("target_disp"),
                                    "sub": s, "rec": rec})
        return out


def load(path, dialect=DIALECT_BCC31):
    with open(path, "rb") as f:
        return Obj(f.read(), dialect=dialect)
