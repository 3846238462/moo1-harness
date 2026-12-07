#!/usr/bin/env python3
"""Probe 16: does TLINK stub a root->overlay fixup from a
synthesised module (ovbuild-style records) -- with and without a
THEADR record? seg01's module 2 has no THEADR (it follows the
alias-header module); its linkprep-era fixups get stubs but the
step-5 added fixups do not. Isolate the variable.

Output discipline: every expected output is deleted before its
step runs and required to exist afterwards, so a failed compile
or link can never be reported from a previous run's artifacts.
Required outputs are also content-validated (the MAP must parse
as a TLINK segment table -- header, well-formed rows, unique
segment names, stop/start/length consistency; the EXE must
parse as MZ; the compiled OBJ must parse as OMF and contain
module content). TLINK's guest exit status is consumed from
a status file the batch writes: the batch branches ONCE on
ERRORLEVEL (GOTO), so no command runs between the test and
the branch, and the host accepts the status only when the
file's whole content is exactly "OK" -- a "NOT OK" or any
other text is a failure. Each run works in a fresh per-run
directory, so concurrent or successive runs never share
artifacts. The synthetic call is reported by scanning the
freshly linked EXE for the call-far;retf byte shape and
ATTRIBUTING each site to the synthetic module's own segment
(RT_TEXT, from the MAP's parsed segment table, whose extent
is validated against the EXE's load image): a site counts
only when the WHOLE six-byte sequence lies inside RT_TEXT.
Each attributed site's decoded target is then classified
against the EXE's own parsed stub table: the strongest
result is "names a stub" -- the target is a parsed overlay
stub, ANNOTATED when the stub's destination agrees with
the unique payload-image occurrence (corroboration only;
see Round 9 below) -- or "unresolved" (neither, or a stub
whose destination is in a different overlay than the one
established -- reported as such, never silently upgraded). A numeric match against a type-4 (OVERLAY)
SegInfo entry is reported as "type-4 numeric match
(unresolved)": those entries live in the overlay manager's
address space, and no mapping from them to a resident call
target has been established, so the round-5 label "direct"
claimed a resolution the probe had not proven (round 6).
Failure outcomes are DISTINCT (round 6): a TLINK rejection,
a broken MAP, a missing/invalid artifact, and a DOSBox
failure are reported under their own labels with the
underlying diagnostic preserved, never all as "link failed".
A run with no attributed site fails.

Round 7: a MAP row must match the FULL row grammar (a
valid-looking prefix with trailing garbage is malformed).
OVL.OBJ validation binds the module together: LEDATA records
must name DECLARED segment indices, the populated
(LEDATA-bearing) segment must be the declared nonzero-length
one, and there must be exactly ONE _ovfunc public, located
inside that populated segment -- a missing, duplicated, or
out-of-segment public is an artifact error, never a silent
None. Classification establishes the linked overlay IDENTITY
plus entry offset: the probe links exactly one overlay
module (OVL.OBJ), so the intended overlay is the linked
EXE's single parsed overlay, or the unique overlay whose
segment_size equals the OVL.OBJ populated segment's declared
length; a stub naming a DIFFERENT overlay at the same
destination offset does not reach _ovfunc, and when identity
cannot be established the weaker "names a stub" result is
reported. link() captures the guest linker log (TLINK's own
output, redirected to a .LOG file by the batch, plus the
DOSBox process output) and surfaces it; an explicit FAIL
status marker is a TLINK rejection, while a missing or
garbled status file is a malformed status ARTIFACT -- its
own outcome class.

Round 8: size is not overlay identity. Round 7's link()
promoted the lone segment-size match among several parsed
overlays to the intended overlay, without tying that
overlay to OVL.OBJ. Now the (overlay, entry) pair is
established only from linked evidence that binds OVL.OBJ's
own contribution: with EXACTLY ONE parsed overlay, the
OVL.OBJ populated segment's assembled image must occur at
exactly one offset in that overlay's payload -- the linked
placement of _ovfunc is then that offset plus the public's
object offset, and the classifier requires the stub's
destination to equal THAT placement (not merely the object
offset). With several parsed overlays, or when the image
cannot be placed uniquely, no identity is promoted and
classification reports only the weaker "names a stub"
result. _validate_ovl_obj() additionally requires every
LEDATA chunk to lie within its SEGDEF extent and the
_ovfunc public to be BACKED by LEDATA data (an offset in a
hole between chunks is an artifact error), and
_classify_target() rejects duplicate exact stub addresses
(same stub segment + offset twice) as ambiguous instead of
returning the first matching record.

Round 9: the round-8 payload-image binding OVER-CLAIMED.
A unique raw-byte occurrence of the object image in the
overlay payload is not a contribution address: the linker
may modify a contribution in place (fixups), so the
contribution's linked bytes can differ from the object
image, and the original byte sequence can occur once
elsewhere incidentally. Round 8 let that unique occurrence
define `expected_dest` and promoted a stub naming
P + object offset to bare [stub] -- a verified reach of
_ovfunc the evidence does not support (GPT round-8
blocker). The claim is WITHDRAWN (route (a), the
reviewer's smallest fix): the image match is now
CORROBORATION ONLY. link() computes `corroborated_dest`
from a unique occurrence and passes it to
_classify_target() purely to ANNOTATE: a stub whose
destination equals it is reported as "names a stub" with
the destination described as corroborated by the image
occurrence -- never as a verified symbol address, and no
classification returns bare "stub" on this evidence. A
stub whose destination does not agree with the occurrence
gets the plain "names a stub" result with the lack of
corroboration stated. What round 8 genuinely established
stands: duplicate stub addresses are still rejected, the
stub record's overlay index is still checked where an
intended overlay is established, and the type-4 numeric
match stays unresolved. Image assembly is also hardened:
if the populated segment's LEDATA chunks OVERLAP each
other, record-order overwrite would make the assembled
image ambiguous, so NO image is recorded (corroboration
unavailable) and that is reported, not silently assembled.
Why corroboration only, in general: absence of the image
in the payload proves nothing (the linker may have
modified the contribution), and presence proves only that
the byte sequence occurs, not that the occurring bytes
ARE the contribution.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import omf  # noqa: E402
import parse_mz  # noqa: E402

PROBE_DIR = os.path.join(HERE, "probe")
WORK = None   # set by main(): a fresh per-run directory
BC31 = os.path.join(ROOT, "dosbox", "c31", "BC31")
DOSBOX = os.path.join(ROOT, "tools", "bin", "dosbox")
# Offset of the _ovfunc public in OVL.OBJ, recorded by
# make_ovl(): the intended overlay entry in OBJECT terms.
# Round 9: this offset alone establishes nothing about the
# linked image -- link() uses it only to compute the
# corroboration annotation (unique image occurrence +
# this offset), never as a verified linked address.
# EXPECTED_OVL_SEG_LEN is the declared length of the
# populated segment containing that public, recorded by
# _validate_ovl_obj().
EXPECTED_OVFUNC_OFF = None
EXPECTED_OVL_SEG_LEN = None
# Round 8/9: the populated segment's assembled image
# (LEDATA chunks placed at their offsets over the declared
# length, holes zero-filled), recorded by
# _validate_ovl_obj() ONLY when the chunks cover the
# declared length completely AND do not overlap each other
# (overlapping chunks assemble ambiguously by record-order
# overwrite -- round 9). link() searches the linked
# overlay's payload for this image as CORROBORATION ONLY
# (round 9): a unique occurrence can annotate a stub
# classification, never establish a verified symbol
# address. A segment with holes or overlaps has no
# trustworthy flat image, so none is recorded and no
# corroboration is available.
EXPECTED_OVL_SEG_IMAGE = None


class DosboxError(RuntimeError):
    """The DOSBox run itself failed (no guest verdict)."""


class ArtifactError(RuntimeError):
    """A required output artifact is missing or invalid."""


class MapError(RuntimeError):
    """The link MAP is structurally broken or inconsistent."""


class TlinkError(RuntimeError):
    """TLINK itself rejected the link (guest status != OK)."""


def _run_dosbox(conf_path):
    cp = subprocess.run(["timeout", "60", DOSBOX, "-conf", conf_path,
                         "-noconsole"], capture_output=True, text=True)
    if cp.returncode != 0:
        raise DosboxError("DOSBox run failed (rc=%d) for %s"
                          % (cp.returncode, conf_path))
    return cp


def _require(path, what):
    if not os.path.exists(path):
        raise ArtifactError("%s not produced: %s" % (what, path))


def _require_exe(path, what):
    """Existence is not enough: the file must parse as an MZ
    executable."""
    _require(path, what)
    data = open(path, "rb").read()
    if len(data) < 32 or data[:2] != b"MZ":
        raise ArtifactError("%s is not an MZ executable: %s"
                            % (what, path))
    try:
        parse_mz.parse(path, data=data)
    except Exception as e:
        raise ArtifactError("%s does not parse as MZ: %s"
                            % (what, e))
    return data


MAP_ROW = re.compile(
    r"\s*([0-9A-Fa-f]+)H\s+([0-9A-Fa-f]+)H\s+"
    r"([0-9A-Fa-f]+)H\s+(\S+)\s+(\S+)\s*")


def _parse_map_segments(map_text):
    """Parse a TLINK MAP's segment table STRUCTURALLY: the
    table header must be present, every row in the table must
    be well-formed (start/stop/length/name/class), each row's
    length must equal stop - start + 1, and (name, class)
    pairs must be unique. (The NAME alone need not be: TLINK
    legitimately lists one name under two classes -- OVL_TEXT
    appears both as the STUBSEG stub segment and as the :OVY
    overlay segment.) Returns {(name, class): (start,
    length)}. Raises RuntimeError on any violation -- a MAP
    that cannot be parsed cannot validate anything."""
    lines = map_text.splitlines()
    hdr = None
    for i, ln in enumerate(lines):
        if "Start" in ln and "Stop" in ln and "Length" in ln \
                and "Name" in ln:
            hdr = i
            break
    if hdr is None:
        raise MapError("MAP has no segment-table header")
    segs = {}
    for ln in lines[hdr + 1:]:
        if not ln.strip():
            if segs:
                break
            continue
        # Round 7: FULL-row match. Round 6 used match() (a
        # prefix match), so a row with a valid-looking prefix
        # and an invalid suffix passed as well-formed.
        m = MAP_ROW.fullmatch(ln)
        if not m:
            # Round 6: a malformed row is a HARD ERROR wherever
            # it appears in the table. Round 5 silently stopped
            # the parse at a malformed row after valid rows, so
            # anything behind it -- including a duplicate row
            # that would have made an extent ambiguous -- was
            # hidden. The table ends at a blank line; any other
            # non-row line inside it is malformed.
            raise MapError(
                "MAP segment table row is malformed: %r"
                % ln.strip())
        start, stop, length = (int(m.group(1), 16),
                               int(m.group(2), 16),
                               int(m.group(3), 16))
        key = (m.group(4), m.group(5))
        if key in segs:
            raise MapError(
                "MAP segment table lists %s (class %s) twice "
                "-- the extent is ambiguous" % key)
        if length > 0 and stop - start + 1 != length:
            raise MapError(
                "MAP segment %s: length %#x disagrees with "
                "start %#x / stop %#x" % (key[0], length, start,
                                          stop))
        segs[key] = (start, length)
    if not segs:
        raise MapError("MAP segment table is empty")
    return segs


def _require_map(path, what):
    """The MAP must be a real TLINK segment map, not an empty
    or stale file: it must parse as a segment table (see
    _parse_map_segments)."""
    _require(path, what)
    text = open(path, errors="replace").read()
    _parse_map_segments(text)
    return text


def _map_segment(map_text, name):
    """(start, length) of a named segment from the MAP's
    parsed segment table, or None if the table has no such
    segment. A name listed under several classes is ambiguous
    for a bare-name lookup and raises rather than returning a
    first match."""
    segs = _parse_map_segments(map_text)
    hits = [v for (n, _c), v in segs.items() if n == name]
    if len(hits) > 1:
        raise MapError(
            "MAP segment table lists %s under %d classes -- "
            "a bare-name extent is ambiguous" % (name, len(hits)))
    return hits[0] if hits else None


def _remove(*paths):
    for p in paths:
        if os.path.exists(p):
            os.remove(p)


def make_obj(path, theadr, name):
    lnames = ["RT_TEXT", "CODE", "_DATA", "DATA", "_BSS", "BSS",
              "DGROUP"]
    lidx = {n: i + 1 for i, n in enumerate(lnames)}
    recs = []

    def rec(t, payload, subs=None):
        r = {"type": t, "payload": payload}
        if subs is not None:
            r["subs"] = subs
        recs.append(r)

    if theadr:
        nb = name.encode()
        rec(0x80, bytes([len(nb)]) + nb)
    lp = b""
    for n in lnames:
        x = n.encode()
        lp += bytes([len(x)]) + x
    rec(0x96, lp)
    code = b"\x9a\x00\x00\x00\x00\xcb"      # call far ptr; retf
    # SEGDEF: acbp, length, name index, class index, overlay index
    rec(0x98, bytes([0x28]) + struct.pack("<H", len(code))
        + omf.put_index(lidx["RT_TEXT"]) + omf.put_index(lidx["CODE"])
        + omf.put_index(0))
    rec(0x98, bytes([0x48]) + struct.pack("<H", 0)
        + omf.put_index(lidx["_DATA"]) + omf.put_index(lidx["DATA"])
        + omf.put_index(0))
    rec(0x98, bytes([0x48]) + struct.pack("<H", 0)
        + omf.put_index(lidx["_BSS"]) + omf.put_index(lidx["BSS"])
        + omf.put_index(0))
    rec(0x9A, omf.put_index(lidx["DGROUP"]) + b"\xff\x02\xff\x03")
    nb = b"_ovfunc"
    rec(0x8C, bytes([len(nb)]) + nb + b"\x00")
    # The C0M startup module requires a _main public; without
    # one TLINK fails the link with "Undefined symbol _MAIN"
    # (while still writing an EXE/MAP), and the status gate
    # would report that orthogonal failure instead of the
    # stubbing result. Define _main at the code start -- the
    # same for both tags, so the THEADR variable stays
    # isolated.
    mn = b"_main"
    rec(0x90, omf.put_index(0) + omf.put_index(1)
        + bytes([len(mn)]) + mn + struct.pack("<H", 0)
        + omf.put_index(0))
    rec(0xA0, bytes([1]) + struct.pack("<H", 0) + code)
    recs.append({"type": 0x9C, "payload": b"", "subs": [
        {"kind": "fixup", "loc": 3, "datoff": 1, "b0_top": 0xC0,
         "fixdat": (5 << 4) | 6, "frame_method": 5,
         "frame_datum": None, "target_method": 6,
         "target_datum": 1}]})
    rec(0x8A, b"\x00")
    o = omf.Obj.__new__(omf.Obj)
    o.records = recs
    with open(path, "wb") as fh:
        fh.write(o.write())


def _validate_ovl_obj(o, obj="<OVL.OBJ>"):
    """Usable module content for OVL.OBJ, bound together
    (rounds 6-7): not merely a record whose TYPE byte is
    SEGDEF or LEDATA (round 5 accepted a bare type byte with
    an empty/garbled payload), but a well-formed SEGDEF
    declaring a nonzero-length segment AND a LEDATA record
    carrying actual data bytes -- the minimum TLINK can
    consume as an overlay module. Round 7 binds the pieces:
    every LEDATA record must name a DECLARED segment index;
    the populated (LEDATA-bearing) segment must be a declared
    nonzero-length segment; and there must be exactly ONE
    _ovfunc public, located INSIDE that populated segment
    (round 6 returned the first _ovfunc wherever it sat, and
    None when there was none -- after which a caller could
    accept the first matching stub with no intended entry at
    all). Returns the _ovfunc offset (the intended overlay
    entry) and records the populated segment's declared
    length in EXPECTED_OVL_SEG_LEN for overlay-identity
    establishment in link(). Raises ArtifactError on any
    unusable or unbound content."""
    global EXPECTED_OVL_SEG_LEN, EXPECTED_OVL_SEG_IMAGE
    try:
        segdefs = o.segdefs()
        ledata = o.ledata()
        pubdefs = o.pubdefs()
    except Exception as e:
        raise ArtifactError(
            "OVL.OBJ module content does not decode (%s): %s"
            % (e, obj))
    declared = {s["idx"]: s for s in segdefs}
    populated = {}
    extents = {}
    for segidx, segmap in ledata.items():
        if segidx not in declared:
            raise ArtifactError(
                "OVL.OBJ carries LEDATA for segment index %d, "
                "which no SEGDEF declares -- the module's data "
                "is not bound to a declared segment: %s"
                % (segidx, obj))
        # Round 8: every LEDATA chunk must lie WITHIN the
        # SEGDEF extent of its segment -- round 7 checked the
        # public against the declared length but never the
        # chunks themselves, so data could sit (partly)
        # outside the segment it claims to populate.
        seg_len = declared[segidx]["length"]
        for coff, chunk in segmap.items():
            if coff < 0 or coff + len(chunk) > seg_len:
                raise ArtifactError(
                    "OVL.OBJ LEDATA chunk for segment index "
                    "%d at offset %#x (%d bytes) lies outside "
                    "the segment's declared extent (length "
                    "%#x): %s"
                    % (segidx, coff, len(chunk), seg_len, obj))
        extents[segidx] = sorted(
            (coff, coff + len(chunk)) for coff, chunk
            in segmap.items() if chunk)
        n = sum(len(chunk) for chunk in segmap.values())
        if n:
            populated[segidx] = n
    if not populated:
        raise ArtifactError(
            "OVL.OBJ carries no LEDATA record with data "
            "bytes: %s" % obj)
    if not any(declared[i]["length"] > 0 for i in populated):
        raise ArtifactError(
            "OVL.OBJ's populated segment(s) %s declare zero "
            "length -- the data is not in a valid populated "
            "segment: %s" % (sorted(populated), obj))
    pubs = [p for p in pubdefs if p["name"] == "_ovfunc"]
    if len(pubs) != 1:
        raise ArtifactError(
            "OVL.OBJ must define exactly one _ovfunc public "
            "(the intended overlay entry); found %d: %s"
            % (len(pubs), obj))
    p = pubs[0]
    if p["segidx"] not in populated:
        raise ArtifactError(
            "_ovfunc public is in segment %s, which is not "
            "the populated (LEDATA-bearing) segment %s: %s"
            % (p["segidx"], sorted(populated), obj))
    seg_len = declared[p["segidx"]]["length"]
    if not 0 <= p["offset"] < seg_len:
        raise ArtifactError(
            "_ovfunc public offset %#x is outside its "
            "populated segment (declared length %#x): %s"
            % (p["offset"], seg_len, obj))
    # Round 8: the public must be BACKED by LEDATA data --
    # its offset must fall within a populated LEDATA chunk
    # of its segment. Round 7 checked only the declared
    # extent, so a public at 0x10 in a segment whose only
    # LEDATA byte sits at offset 0 passed: an entry point
    # in a hole, backed by no bytes at all.
    if not any(a <= p["offset"] < b
               for a, b in extents.get(p["segidx"], [])):
        raise ArtifactError(
            "_ovfunc public offset %#x is not backed by "
            "LEDATA data in its segment (populated extents: "
            "%s) -- the entry sits in a hole: %s"
            % (p["offset"],
               ["%#x-%#x" % (a, b)
                for a, b in extents.get(p["segidx"], [])],
               obj))
    EXPECTED_OVL_SEG_LEN = seg_len
    # Record the segment's assembled image for link()'s
    # CORROBORATION evidence (round 9: corroboration only --
    # see the module docstring), but ONLY when the LEDATA
    # chunks cover the declared length completely: a holed
    # image would be partly invented bytes, and a payload
    # search for it could "find" a placement the module
    # never had. Round 9 hardening: if the chunks OVERLAP
    # each other, assembling them by record-order overwrite
    # makes the image ambiguous (which chunk's bytes win an
    # overlapped byte depends on record order, not on the
    # module), so NO image is recorded -- corroboration is
    # unavailable -- and that is reported, not silently
    # assembled.
    segmap = ledata[p["segidx"]]
    _exts = extents.get(p["segidx"], [])
    _overlap = any(b2 > a and a2 < b
                   for i, (a, b) in enumerate(_exts)
                   for a2, b2 in _exts[i + 1:])
    covered = 0
    cur = None
    for a, b in _exts:
        if cur is None or a > cur:
            if cur is not None:
                covered += cur - _cov_lo
            _cov_lo, cur = a, b
        elif b > cur:
            cur = b
    if cur is not None:
        covered += cur - _cov_lo
    if _overlap:
        print("note: OVL.OBJ populated segment's LEDATA "
              "chunks overlap %s -- the assembled image is "
              "ambiguous, so no image is recorded and "
              "payload-image corroboration is unavailable"
              % (["%#x-%#x" % (a, b) for a, b in _exts],))
        EXPECTED_OVL_SEG_IMAGE = None
    elif seg_len > 0 and covered == seg_len:
        img = bytearray(seg_len)
        for coff, chunk in segmap.items():
            img[coff:coff + len(chunk)] = chunk
        EXPECTED_OVL_SEG_IMAGE = bytes(img)
    else:
        EXPECTED_OVL_SEG_IMAGE = None
    return p["offset"]


def make_ovl(path):
    global EXPECTED_OVFUNC_OFF
    src = "void far ovfunc(void) { }\n"
    with open(os.path.join(WORK, "OVL.C"), "w") as fh:
        fh.write(src)
    conf = ("[dosbox]\nmemsize=32\n[cpu]\ncycles=max\n[autoexec]\n"
            "mount c \"%s\"\nmount d \"%s\"\nd:\n"
            "C:\\BC31\\BIN\\BCC.EXE -c -mm -P- -Y OVL.C\n"
            "exit\n" % (os.path.join(ROOT, "dosbox", "c31"), WORK))
    cp = os.path.join(WORK, "dosbox_probe.conf")
    open(cp, "w").write(conf)
    obj = os.path.join(WORK, "OVL.OBJ")
    _remove(obj)
    _run_dosbox(cp)
    _require(obj, "OVL.OBJ (headerless overlay module compile)")
    try:
        o = omf.Obj(open(obj, "rb").read())
    except Exception as e:
        raise ArtifactError("OVL.OBJ does not parse as OMF: %s" % e)
    # An empty or content-free stream parses as OMF but is not
    # a usable module: require usable module content (a
    # well-formed SEGDEF with a nonzero length and a LEDATA
    # with data -- see _validate_ovl_obj).
    if not o.records:
        raise ArtifactError(
            "OVL.OBJ parses as OMF but carries no records: %s"
            % obj)
    EXPECTED_OVFUNC_OFF = _validate_ovl_obj(o, obj)


def link(tag):
    rsp = "C0M.OBJ RT%s.OBJ /o OVL.OBJ\nT%s.EXE\nT%s.MAP\n" \
          "OVERLAY.LIB CM.LIB\n" % (tag, tag, tag)
    open(os.path.join(WORK, "T%s.RSP" % tag), "w").write(rsp)
    # TLINK's exit status is written to a status file by the
    # batch itself and consumed below: a failed link inside
    # DOSBox must surface here as a failure. The batch tests
    # ERRORLEVEL exactly ONCE and branches on it (GOTO): no
    # command executes between the test and either write, so
    # the marker cannot be produced by a stale or re-tested
    # status.
    # Round 7: TLINK's own output is redirected to a guest
    # linker log (T<tag>.LOG) so its diagnostic survives --
    # round 6 discarded _run_dosbox()'s captured output and
    # preserved only the status marker, so a rejection carried
    # no reason.
    bat = ("@ECHO OFF\nC:\\BC31\\BIN\\TLINK.EXE /m /s @D:\\T%s.RSP"
           " > D:\\T%s.LOG\n"
           "IF NOT ERRORLEVEL 1 GOTO STAOK_%s\n"
           "ECHO FAIL> D:\\T%s.STA\n"
           "GOTO STADONE_%s\n"
           ":STAOK_%s\n"
           "ECHO OK> D:\\T%s.STA\n"
           ":STADONE_%s\n"
           % (tag, tag, tag, tag, tag, tag, tag, tag))
    open(os.path.join(WORK, "T%s.BAT" % tag), "w").write(bat)
    conf = ("[dosbox]\nmemsize=32\n[cpu]\ncycles=max\n[autoexec]\n"
            "mount c \"%s\"\nmount d \"%s\"\nd:\n"
            "call T%s.BAT\nexit\n"
            % (os.path.join(ROOT, "dosbox", "c31"), WORK, tag))
    cp = os.path.join(WORK, "dosbox_link.conf")
    open(cp, "w").write(conf)
    exe_p = os.path.join(WORK, "T%s.EXE" % tag)
    map_p = os.path.join(WORK, "T%s.MAP" % tag)
    sta_p = os.path.join(WORK, "T%s.STA" % tag)
    log_p = os.path.join(WORK, "T%s.LOG" % tag)
    _remove(exe_p, map_p, sta_p, log_p)
    cp_res = _run_dosbox(cp)
    # Surface the guest linker log: the batch-redirected TLINK
    # output when the guest produced it, plus whatever the
    # DOSBox process itself emitted.
    guest_log = ""
    if os.path.exists(log_p):
        guest_log = open(log_p, errors="replace").read().strip()
    dosbox_out = ((cp_res.stdout or "") + (cp_res.stderr or "")
                  ).strip() if cp_res is not None else ""
    log_text = guest_log or dosbox_out
    if log_text:
        print(tag, "linker log:", log_text[:2000])
    _require(sta_p, "TLINK status file for tag %s" % tag)
    sta = open(sta_p, errors="replace").read().strip()
    if sta == "FAIL":
        # An explicit FAIL marker is a TLINK rejection, with
        # the linker log as its diagnostic.
        raise TlinkError(
            "TLINK reported failure for tag %s (status file: "
            "'FAIL'; linker log: %s)"
            % (tag, log_text[:500] or "<empty>"))
    if sta != "OK":
        # Anything else in the status file is not a verdict
        # TLINK ever issued: the status ARTIFACT is malformed,
        # its own outcome class (round 7) -- not a link
        # rejection.
        raise ArtifactError(
            "TLINK status artifact for tag %s is malformed: "
            "content %r is neither 'OK' nor 'FAIL'" % (tag, sta))
    exe = _require_exe(exe_p, "linked EXE for tag %s" % tag)
    mp = _require_map(map_p, "link MAP for tag %s" % tag)
    warn = [l for l in mp.splitlines() if "stub" in l.lower()]
    parsed = parse_mz.parse(exe_p, data=exe)
    seg = _map_segment(mp, "RT_TEXT")
    if seg is None:
        raise MapError(
            "MAP for tag %s has no RT_TEXT segment row" % tag)
    seg_start, seg_len = seg
    # The MAP extent must describe THIS executable: RT_TEXT
    # has to lie inside the parsed load image.
    image_len = parsed["exe_end"] - parsed["exe_start"]
    if seg_start + seg_len > image_len:
        raise MapError(
            "MAP for tag %s places RT_TEXT at [%#x, %#x), "
            "outside the EXE's load image (%#x bytes)"
            % (tag, seg_start, seg_start + seg_len, image_len))
    # Report every call-far;retf site, ATTRIBUTED: a site
    # counts as the probe's synthetic call only if the WHOLE
    # six-byte sequence lies inside RT_TEXT (the synthesised
    # module's own segment, per the MAP) -- a sequence
    # straddling the segment end is not the synthetic call.
    # Each attributed site's target is classified against the
    # EXE's parsed stub table (see _classify_target).
    # Establish what can honestly be established (rounds
    # 8-9; round 7 used a segment-size match among several
    # overlays, and size is not identity). The intended
    # OVERLAY is established by count: the probe links
    # exactly one overlay module, so when the linked image
    # has EXACTLY ONE parsed overlay, that overlay is the
    # intended one, and the stub record's own
    # overlay_seg_num (recorded by parse_mz) must name it.
    # The ENTRY is another matter. Round 8 searched that
    # overlay's payload for _validate_ovl_obj()'s assembled
    # image and treated a unique occurrence P as the
    # contribution's linked placement, promoting a stub to
    # P + object offset to bare [stub]. Round 9 WITHDRAWS
    # that promotion: a unique raw-byte occurrence is not a
    # contribution address -- the linker may modify the
    # contribution in place (fixups), so its linked bytes
    # can differ from the object image while the original
    # sequence occurs once elsewhere incidentally. The
    # unique occurrence is therefore computed only as
    # `corroborated_dest`, passed to the classifier purely
    # to ANNOTATE a "names a stub" result: corroboration,
    # never a verified symbol address. In every other case
    # -- several parsed overlays, no recorded image, or an
    # image that does not occur exactly once --
    # corroborated_dest stays None and classification
    # reports only that the address names a stub.
    ovs = parsed["overlays"]
    expected_overlay = None
    corroborated_dest = None
    if len(ovs) == 1 and EXPECTED_OVFUNC_OFF is not None \
            and EXPECTED_OVL_SEG_IMAGE:
        ov = ovs[0]
        payload = exe[ov["file_offset"]:
                      ov["file_offset"] + ov["segment_size"]]
        places = []
        start = 0
        while True:
            j = payload.find(EXPECTED_OVL_SEG_IMAGE, start)
            if j < 0:
                break
            places.append(j)
            start = j + 1
        if len(places) == 1:
            expected_overlay = 0
            corroborated_dest = places[0] + EXPECTED_OVFUNC_OFF
    sites = []
    other = []
    for m in re.finditer(rb"\x9a(....)\xcb", exe, re.S):
        off, sg = struct.unpack("<HH", m.group(1))
        load = m.start() - parsed["exe_start"]
        ent = "file 0x%x -> %04x:%04x" % (m.start(), sg, off)
        if seg_start <= load and load + 6 <= seg_start + seg_len:
            sites.append(ent + " [%s]"
                         % _classify_target(
                             parsed, sg, off,
                             corroborated_dest=corroborated_dest,
                             expected_overlay=expected_overlay))
        else:
            other.append(ent)
    print(tag, "warnings:", warn, "; RT_TEXT call sites:",
          sites or "NOT FOUND", "; unattributed sites:", other)
    return sites


def _classify_target(parsed, sg, off, corroborated_dest=None,
                     expected_overlay=None):
    """Classify a far-call target against the linked EXE's own
    parsed tables. The strongest result is "names a stub":
    the target names a parsed overlay stub. That result is
    ANNOTATED, never promoted (round 9): when
    `corroborated_dest` is known (link() found the object
    image at exactly one offset P in the single parsed
    overlay's payload, so P + the public's object offset is
    the destination the image occurrence points at) and the
    stub's dest_offset equals it, the annotation says the
    destination is CORROBORATED by that unique image
    occurrence -- corroboration only, explicitly NOT a
    verified symbol address: a unique byte occurrence is
    not a contribution address, because the linker may have
    modified the contribution in place while the original
    sequence occurs once elsewhere. When corroborated_dest
    is known and the stub points elsewhere, the result is
    the plain "names a stub" with the lack of corroboration
    stated. When either expectation is unknown, the address
    still names a stub, but that weaker result is all that
    is reported -- round 6 accepted the first matching stub
    outright when no expectation was supplied. No path here
    returns a bare verified "stub": round 8 did, on the
    payload-image evidence round 9 withdrew.

    What IS checked as before: the stub record's
    overlay_seg_num must equal `expected_overlay` when an
    intended overlay is established (round 7: an equal
    destination offset in a DIFFERENT overlay is a different
    function, not _ovfunc -- a mismatch there is reported
    unresolved, on the stub table's own evidence, not on
    the image). A target that merely numerically fits a
    type-4 (OVERLAY) SegInfo entry is a "type-4 numeric
    match (unresolved)": type-4 entries use the overlay
    manager's address space, not resident extents (parse_mz
    states this explicitly), and no mapping from them to a
    resident call target has been established -- round 5's
    "direct" label claimed one anyway. Duplicate exact stub
    addresses (the same stub segment + offset appearing
    twice in the stub table) are ambiguous (round 8): round
    7 returned the first matching record, so two records
    naming different destinations at one address resolved
    by table order. Anything else is "unresolved" --
    reported as such, never upgraded.
    """
    _matches = [st for st in parsed["stubs"]
                if st["stub_segment"] == sg
                and st["stub_offset"] == off]
    if len(_matches) > 1:
        return ("unresolved (duplicate stub address: %d stub "
                "records name %04x:%04x -- the stub target is "
                "ambiguous)" % (len(_matches), sg, off))
    for st in _matches:
        if True:
            if expected_overlay is not None \
                    and st["overlay_seg_num"] != expected_overlay:
                return ("unresolved (stub destination is in "
                        "overlay %d, not the intended overlay "
                        "%d -- an equal offset in another "
                        "overlay is not _ovfunc)"
                        % (st["overlay_seg_num"], expected_overlay))
            if corroborated_dest is not None \
                    and st["dest_offset"] == corroborated_dest:
                return ("stub (address names a stub; "
                        "destination corroborated by the "
                        "unique payload image occurrence -- "
                        "corroboration only, not a verified "
                        "_ovfunc address: a unique byte "
                        "occurrence is not a contribution "
                        "address)")
            if corroborated_dest is not None:
                return ("stub (address names a stub; "
                        "destination %#x is not corroborated "
                        "by the unique payload image occurrence "
                        "(occurrence + object offset = %#x), "
                        "so reaching _ovfunc is not claimed)"
                        % (st["dest_offset"], corroborated_dest))
            return ("stub (address names a stub; the "
                    "intended overlay identity/entry is not "
                    "fully established, so reaching _ovfunc "
                    "is not claimed)")
    for s in parsed["seginfo"]:
        if s["typ"] == 4 and s["seg"] == sg and off < s["maxoff"]:
            return "type-4 numeric match (unresolved)"
    return "unresolved"


def main():
    import shutil
    global WORK
    os.makedirs(PROBE_DIR, exist_ok=True)
    WORK = tempfile.mkdtemp(prefix="work16-", dir=PROBE_DIR)
    print("probe work dir:", WORK)
    shutil.copy(os.path.join(BC31, "LIB", "C0M.OBJ"), WORK)
    shutil.copy(os.path.join(BC31, "LIB", "CM.LIB"), WORK)
    shutil.copy(os.path.join(BC31, "LIB", "OVERLAY.LIB"), WORK)
    make_ovl(WORK)
    make_obj(os.path.join(WORK, "RTA.OBJ"), True, "RT.C")
    make_obj(os.path.join(WORK, "RTB.OBJ"), False, "RT.C")
    # A tag whose link TLINK fatally rejects (the headerless
    # module can trigger exactly that) is reported as that
    # tag's outcome -- no attributed site -- not as a probe
    # malfunction: the rejection is itself experimental data.
    # The run still fails overall for any tag with no
    # attributed site, per the probe's contract.
    outcomes = {}
    for tag in ("A", "B"):
        try:
            outcomes[tag] = link(tag)
        except TlinkError as e:
            # TLINK rejected the link; the linker diagnostic
            # (guest status) is in the message.
            print(tag, "TLINK rejected the link:", e)
            outcomes[tag] = []
        except MapError as e:
            print(tag, "broken MAP:", e)
            outcomes[tag] = []
        except ArtifactError as e:
            print(tag, "missing/invalid artifact:", e)
            outcomes[tag] = []
        except DosboxError as e:
            print(tag, "DOSBox failure:", e)
            outcomes[tag] = []
        except RuntimeError as e:
            print(tag, "link failed:", e)
            outcomes[tag] = []
    missing = [tag for tag in ("A", "B") if not outcomes[tag]]
    if missing:
        raise SystemExit(
            "probe FAILED: no synthetic call site attributed to "
            "RT_TEXT for tag(s) %s" % ", ".join(missing))


if __name__ == "__main__":
    main()
