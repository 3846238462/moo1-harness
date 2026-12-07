#!/usr/bin/env python3
"""Phase 2 step 1c: census-verify every segment tile against the
manifest inventory (build/manifest_raw.json + SPIKE-NOTES records).

Per segment (both EXEs, resident CODE + overlays):
  C1 coverage: function/data rows tile [0, extent) -- gaps and
     overlaps. The extent is the segment's DECLARED size (SegInfo
     maxoff for resident CODE, segment_size for overlays). A tile
     whose length differs from the declared extent is reported
     as a tile mismatch; the tile length is never used as the
     coverage denominator.
  C2 boundary: every framed row head starts 55 8b ec in the tile,
     except flavours that legitimately lack it (transcription,
     hybrid, frame-patched).
  C3 prologue scan: every 55 8b ec in the tile is classified as
     a sized row head, an interior byte of a sized row, or a
     byte in an uncovered gap -- the three cases are reported
     separately.
  C4 far-call census (byte-pattern HEURISTIC, not an
     instruction-aware call census): every 9a ll hh ss ss site
     in the tile is resolved against the entry tables parsed
     from the EXEs themselves -- resident segments by SegInfo
     entry, overlay stubs by STUB OFFSET (the address a call
     actually names; the stub's destination row is what must
     be a function head). A clean landing must be on a function
     row head; landings on data/head/other rows are flagged.
     Sites strictly inside a sized row are validated too, but
     reported separately (call_interior_bad): a 9a byte inside
     an instruction stream is usually a pattern, not a call,
     so those flags are evidence to adjudicate, not verdicts.
  C5 source presence: every function row (sized or not) must
     name at least one candidate or winner file that exists
     on disk as a FILE (a directory does not count).
  C6 head check: a segment whose first row is a function row
     must start with the framed prologue (same flavour exemption
     as C2); data/head rows at offset 0 are legitimate
     non-prologue starts.

Layout trust (rounds 4-5): the seginfo.json sidecar is not
trusted for layout OR for job identity. main() derives the
job set from parse_mz alone -- every CODE segment and every
overlay (attributed by the stub table's own overlay_seg_num,
in SegInfo order) -- and cross-validates every sidecar entry
against parse_mz (segment, extent, type name, minoff, overlay
sizes and counts); the sidecar's idx values must be exactly
the complete set 0..n-1 (a duplicated entry that silently
replaced another is a hard error, not a warning), and every
tile's CONTENT is verified against the EXE bytes it was
extracted from (resident slice / overlay payload); the
sidecar is used only to LOCATE tile files for identities the
parser already established. Any disagreement aborts before
anything is written. A SPIKE record whose offset disagrees
with its row supplies neither size nor evidence for that row,
and a record with no offset supplies no size either (a
missing offset is not agreement). A size that
merge_structure left unresolved over a recorded conflict is
NEVER backfilled here -- not from the SPIKE record, not from
*_orig.bin: it stays visibly unresolved in the output.
Round-6 provenance/layout hardening: a SPIKE record with NO
offset is not attached as evidence for a row at all (it is
counted and reported separately) -- bare-name attachment let
mkmanifest promote a record whose placement was never
checked. Type-4 (OVERLAY) SegInfo entries never enter the
resident target dict: their segment values live in the
overlay manager's address space, not in resident extents, so
a type-4 value must not overwrite a resident target with the
same numeric segment. Duplicate stub address pairs (same
stub segment + stub offset) abort instead of overwriting
silently. C4 resolves far-call targets by EXACT address pair
in the correct namespace (stub vs resident), and a pair
present in both is reported ambiguous, never resolved by
namespace order. Round-7 stub identity: build_targets stores
EVERY parsed stub identity (from parse_mz) whether or not a
destination inventory row exists -- duplicate detection runs
over the parsed identities, a stub whose destination row is
missing still occupies its stub address (a sentinel row, so a
collision with a resident address is ambiguous, never a
silent resident resolution), and census_segment reports the
missing destination row as a finding AFTER the address has
been resolved in the stub namespace. Duplicate inventory
rows (same exe/seginfo/offset key) and duplicate resident
offsets under one segment value are hard errors, never
last-write-wins; distinct SegInfo entries that share one
resident segment value (the corpus has such groups, all but
one entry row-less) have their row dicts merged, with a
conflicting offset a hard error. A run whose parser-derived job set is empty
(no coverage domain -- e.g. a plain MZ with empty sidecar
tables) is rejected instead of writing a 0/0 census.
Round-8 resident extent check: build_targets validates
every resident row against its OWN segment's parsed extent
before the row enters the resident target map -- a row whose
offset lies outside [minoff, maxoff) of the SegInfo entry it
belongs to is kept out and reported by name (counted, like
the type-4 handling), never silently dropped and never
allowed to pose as a clean resident landing or to collide
with a real stub at the same address. Round 7's own coverage
job already reported such a row invalid in its segment;
the target map disagreed with it.
census.json's _meta records a fingerprint of the inventory
it describes so mkmanifest can refuse stale annotations.
Outputs are written via uniquely-named temp files + rename,
census.json first and the enriched manifest only after the
census has been computed.
"""

import hashlib
import json
import os
import re
import struct
import sys
import tempfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import parse_mz  # noqa: E402

ROWS = json.load(open(os.path.join(HERE, "manifest_raw.json")))
SEGINFO = json.load(open(os.path.join(HERE, "seginfo.json")))
SPIKE = open(os.path.join(ROOT, "SPIKE-NOTES.md"),
             errors="replace").read()
PRO = b"\x55\x8b\xec"
NOHEAD_FLAVOURS = ("4-transcription", "2-C+asm", "5-framepatch")


def spike_records():
    """name -> record parsed from SPIKE-NOTES. The project's own
    parser: find each known function name in backticks, then read
    a bounded window after the mention for its (offset, size),
    winning attempt, source file, and --patch/--dgroup values.
    First mention wins (setdefault semantics)."""
    text = SPIKE
    recs = {}
    name_re = re.compile(
        r"`((?:s|sm|ov|smov)\d+_[fh][0-9a-f]+|f[0-9a-f]{2,4}|"
        r"calc_angle(?:_do)?|angle_dist_cos|angle_dist_sin|cos|sin|"
        r"getbit|setbit|togbit|strlower|strupper|"
        r"dist_fast|wrap_dist|line_plot|go_line_dist|wrap_line_plot)`")
    for m in name_re.finditer(text):
        name = m.group(1)
        win = text[m.start():m.start() + 340]
        r = recs.setdefault(name, {})
        mo = re.search(r"\(0x([0-9a-f]+),\s*([\d,]+)\s*B", win)
        if mo and "offset" not in r:
            r["offset"] = int(mo.group(1), 16)
            r["size"] = int(mo.group(2).replace(",", ""))
        mo = re.search(r"attempt\s*(\d+)", win)
        if mo and "✅" in win[:220]:
            r.setdefault("attempt", int(mo.group(1)))
        mo = re.search(r"(attempt\d+_[A-Za-z0-9_]+\.c)", win)
        if mo:
            r.setdefault("source", mo.group(1))
        mo = re.search(r"--patch\s+([0-9a-f:,\s]+?)(?:`|,\s*--|\))",
                       win)
        if mo and "patch" not in r:
            r["patch"] = mo.group(1).strip().rstrip(",")
        mo = re.search(r"--dgroup\s+([0-9a-f,\s]+?)(?:`|,\s*--|\))",
                       win)
        if mo and "dgroup" not in r:
            r["dgroup"] = mo.group(1).strip().rstrip(",")
    return recs


def orig_bin_len(name):
    p = os.path.join(ROOT, "harness", name + "_orig.bin")
    if os.path.exists(p):
        return os.path.getsize(p)
    return None


def _on_disk(rel):
    """True if a manifest path names an existing FILE, trying
    the path as given (relative to the repo root) and under
    harness/. A directory at the path does not count."""
    if not rel:
        return False
    return os.path.isfile(os.path.join(ROOT, rel)) or \
        os.path.isfile(os.path.join(ROOT, "harness", rel))


def census_segment(exe, si, entry, tile, rows, targets,
                   stub_targets=None):
    """si: seginfo index (int) or 'ovN'. entry: parsed segment
    facts (resident: maxoff; overlay: segment_size). tile:
    segment bytes (may differ in length from the declared
    extent -- reported, not trusted). targets maps (exe,
    segment value) -> {offset: row} for RESIDENT segments;
    stub_targets maps (exe, stub segment value) ->
    {stub_offset: row} for overlay stubs -- the two namespaces
    are kept in separate dicts so a resident row can never be
    accepted under stub semantics or vice versa.
    """
    if isinstance(si, int):
        total = entry["maxoff"]
    else:
        total = entry["segment_size"]
    rep = dict(rows=len(rows), covered=0, total=total, gaps=[],
               overlaps=[], nosize=[], nocand=[], pro_bad=[],
               pro_interior=0, pro_gap=0, call_bad=[],
               call_interior=0, call_interior_bad=[], call_noise=0,
               invalid=[],
               tile_len=len(tile),
               tile_mismatch=len(tile) != total,
               head=dict(at0=False, bad=False))
    if rep["tile_mismatch"]:
        rep["tile_note"] = ("tile is %d bytes, declared extent %d"
                             % (len(tile), total))
    sized = []
    for r in rows:
        if r["size"] is None:
            rep["nosize"].append(r["offset"])
            continue
        lo, hi = r["offset"], r["offset"] + r["size"]
        if r["offset"] < 0 or r["size"] < 0 or lo >= total \
                or hi > total:
            rep["invalid"].append(
                dict(offset=r["offset"], size=r["size"],
                     name=r["name"]))
            continue
        sized.append((lo, hi, r))
    # Overlap sweep: sort by start and track the running maximum
    # reach -- a span that starts before the max reach overlaps,
    # however many spans intervene (adjacent-only comparison
    # misses a large span covering two disjoint smaller ones).
    # Zero-length spans cover nothing and cannot overlap.
    intervals = sorted((lo, hi) for lo, hi, _ in sized if hi > lo)
    maxreach = 0
    for lo, hi in intervals:
        if lo < maxreach:
            rep["overlaps"].append([lo, min(hi, maxreach) - lo])
        if hi > maxreach:
            maxreach = hi
    # Coverage from the union of valid intervals.
    cov = 0
    cur_lo = cur_hi = None
    for lo, hi in intervals:
        if cur_lo is None:
            cur_lo, cur_hi = lo, hi
        elif lo <= cur_hi:
            cur_hi = max(cur_hi, hi)
        else:
            cov += cur_hi - cur_lo
            rep["gaps"].append([cur_hi, lo - cur_hi])
            cur_lo, cur_hi = lo, hi
    if cur_lo is not None:
        cov += cur_hi - cur_lo
        if cur_hi < total:
            rep["gaps"].append([cur_hi, total - cur_hi])
    elif total > 0:
        rep["gaps"].append([0, total])
    if intervals and intervals[0][0] > 0:
        rep["gaps"].insert(0, [0, intervals[0][0]])
    rep["covered"] = cov
    heads = {}
    for lo, hi, r in sized:
        heads.setdefault(lo, []).append(r)

    def flavour_of(r):
        if r.get("winner"):
            return r["winner"].get("flavour") or ""
        if r.get("flavour"):
            return r["flavour"]
        fl = {c.get("flavour") for c in r["candidates"]}
        return fl.pop() if len(fl) == 1 else ""

    for lo, hi, r in sized:
        if r["kind"] != "function":
            continue
        if flavour_of(r) in NOHEAD_FLAVOURS:
            continue
        if tile[lo:lo + 3] != PRO:
            rep["pro_bad"].append(lo)
    for r in rows:
        if r["kind"] != "function":
            continue
        files = [c["file"] for c in r["candidates"]]
        if r.get("winner"):
            files.append(r["winner"]["file"])
        if not files or not any(_on_disk(f) for f in files):
            rep["nocand"].append(r["offset"])
    pos = 0
    while True:
        i = tile.find(PRO, pos)
        if i < 0 or i >= total:
            break
        pos = i + 1
        if i in heads:
            continue
        inside = any(lo < i < hi for lo, hi, _ in sized)
        if inside:
            rep["pro_interior"] += 1
        else:
            rep["pro_gap"] += 1
    for m in re.finditer(rb"\x9a(....)", tile, re.S):
        off, seg = struct.unpack("<HH", m.group(1))
        i = m.start()
        if i >= total:
            continue
        interior = any(lo < i < hi for lo, hi, _ in sized)
        if interior:
            rep["call_interior"] += 1
        # Every site is target-validated; interior sites report
        # into their own list (see the module docstring's C4
        # note) instead of being skipped.
        bad = rep["call_interior_bad"] if interior else rep["call_bad"]
        # Round 6: resolve the EXACT address pair in the
        # correct namespace. Round 5 selected the stub
        # namespace by segment value alone, so a resident call
        # whose segment value also named a stub segment was
        # judged against stub offsets it never claimed. A pair
        # present in BOTH namespaces is ambiguous and is
        # flagged as such, never resolved by namespace order.
        stub_map = stub_targets.get((exe, seg)) \
            if stub_targets is not None else None
        res_map = targets.get((exe, seg))
        in_stub = stub_map is not None and off in stub_map
        in_res = res_map is not None and off in res_map
        if in_stub and in_res:
            bad.append(
                [i, "%04x:%04x ambiguous: exact pair in both "
                    "stub and resident namespaces" % (seg, off)])
            continue
        if in_stub:
            tgt, is_stub = stub_map, True
        elif in_res:
            tgt, is_stub = res_map, False
        elif stub_map is None and res_map is None:
            # A far call to a segment value that appears nowhere
            # in the binary's own entry tables is byte-pattern
            # noise (a 9a byte inside other data), not a call.
            rep["call_noise"] += 1
            continue
        else:
            # The segment value is known in some namespace but
            # the exact offset is a target in none of them.
            bad.append([i, "%04x:%04x" % (seg, off)])
            continue
        row = tgt[off]
        if is_stub:
            # The call names an overlay stub by its stub offset;
            # the stub's destination row must be a function head.
            if row["kind"] == "stub-destination-missing":
                # Round 7: the address resolved in the STUB
                # namespace (that resolution is what makes a
                # resident collision ambiguous above); only now
                # is the missing destination row itself the
                # finding -- a coverage-style flag, not a silent
                # pass and not a resident resolution.
                bad.append(
                    [i, "%04x:%04x stub destination row missing: "
                        "overlay ov%d offset %#x has no inventory "
                        "row" % (seg, off, row["stub_dest_overlay"],
                                 row["stub_dest_offset"])])
                continue
            if row["kind"] == "function":
                continue
        elif row["offset"] == off and row["kind"] == "function":
            continue
        bad.append(
            [i, "%04x:%04x lands on %s row" % (seg, off,
                                               row["kind"])])
    # C6: an offset-0 FUNCTION row must start with the prologue,
    # unless its effective flavour legitimately lacks one (the
    # C2 exemption); data/head rows at 0 are legitimate
    # non-prologue starts.
    rows_at0 = [r for r in rows if r["offset"] == 0]
    rep["head"]["at0"] = bool(rows_at0)
    if tile[:3] != PRO and any(
            r["kind"] == "function"
            and flavour_of(r) not in NOHEAD_FLAVOURS
            for r in rows_at0):
        rep["head"]["bad"] = True
    return rep


def build_targets(parsed):
    """(targets, stub_targets) from the EXEs' own entry tables:
    resident SegInfo entries (in table order, which is the
    manifest's seginfo index) plus FBOV stub destinations.
    targets maps (exe, segment value) -> {offset: row};
    stub_targets maps (exe, stub segment value) ->
    {stub_offset: row}, keyed by STUB offset -- the address an
    encoded far call actually names -- with the value being
    the overlay row at the stub's destination offset. The
    stub's overlay comes from the stub record's own
    overlay_seg_num (parse_mz derives it from the stub table
    itself, in SegInfo order) -- never from the sidecar. The
    two maps are separate dicts: resident offsets and stub
    offsets are different namespaces and are never merged into
    one dict.

    Round 6: type-4 (OVERLAY) SegInfo entries are kept OUT of
    the resident dict entirely -- their segment values are in
    the overlay manager's address space (parse_mz says so
    explicitly), so letting one into the resident dict allowed
    a type-4 value to overwrite a resident target that shares
    the numeric segment. Collisions between a type-4 value and
    a resident segment are counted and printed (the resident
    entry stands; the type-4 entry contributes nothing here).
    Duplicate stub address pairs -- the same (stub segment,
    stub offset) twice -- raise ValueError instead of the
    second silently overwriting the first.

    Round 7: stub identity comes from the PARSED stub table,
    not from the inventory. Every parsed stub is recorded in
    `stub_ids` first; duplicate detection runs over those
    identities, so a first stub with no destination row can no
    longer hide a duplicate. A parsed stub whose destination
    row is missing still enters stub_targets, as a sentinel
    row of kind "stub-destination-missing": the stub address
    is occupied (so it collides with a resident address as
    ambiguous), and census_segment reports the missing row
    after resolving the address. Last-write-wins is gone from
    the other maps too: a duplicate inventory key in by_key,
    or two entries under one resident segment value claiming
    the same offset with different rows, raises ValueError.
    Distinct SegInfo entries sharing one resident segment
    value have their row dicts MERGED (the corpus has such
    groups -- e.g. several maxoff-0 DATA entries ahead of the
    real extent, all row-less -- so merging changes nothing
    there, while replacing silently dropped rows).

    Round 8: resident rows are validated against their own
    segment's parsed extent ([minoff, maxoff) of the SegInfo
    entry the row belongs to) BEFORE entering the map; an
    out-of-extent row is excluded and reported by name in a
    printed note, like the type-4 handling -- not a silent
    drop, and never a clean resident landing or a false
    collision with a stub at the same address."""
    by_key = {}
    for r in ROWS:
        k = (r["exe"], str(r["seginfo"]), r["offset"])
        if k in by_key and by_key[k] is not r:
            raise ValueError(
                "duplicate inventory row: %s seginfo %s offset "
                "%#x appears twice -- the target maps cannot "
                "arbitrate between two rows" % k)
        by_key[k] = r
    targets = {}
    stub_targets = {}
    stub_ids = {}
    merged_segs = 0
    type4_segs = []
    out_of_extent = []
    for exe, p in parsed.items():
        for idx, s in enumerate(p["seginfo"]):
            if s["typ"] == 4:
                type4_segs.append((exe, s["seg"]))
                continue
            d = {}
            for (e2, si, off), r in by_key.items():
                if e2 == exe and si == str(idx):
                    # Round 8: a resident row is a target
                    # only inside its OWN segment's parsed
                    # extent. Round 7 inserted every row, so
                    # a row exactly at maxoff -- reported
                    # invalid by this tool's own coverage job
                    # -- was still accepted as a clean
                    # resident landing for a call to that
                    # address, or created a false collision
                    # with a real stub there.
                    if not (s["minoff"] <= off < s["maxoff"]):
                        out_of_extent.append(
                            (exe, idx, s["seg"], off, r["name"]))
                        continue
                    d[off] = r
            key = (exe, s["seg"])
            if key in targets:
                merged_segs += 1
                base = targets[key]
                for off, r in d.items():
                    if off in base and base[off] is not r:
                        raise ValueError(
                            "resident segment %#x of %s is "
                            "claimed by two SegInfo entries whose "
                            "rows disagree at offset %#x -- the "
                            "resident target is ambiguous"
                            % (s["seg"], exe, off))
                    base[off] = r
            else:
                targets[key] = d
        for st in p["stubs"]:
            oi = st["overlay_seg_num"]
            ident = (exe, st["stub_segment"], st["stub_offset"])
            if ident in stub_ids:
                raise ValueError(
                    "duplicate stub address pair: %s stub "
                    "segment %#x offset %#x appears twice -- "
                    "the stub target is ambiguous"
                    % (exe, st["stub_segment"], st["stub_offset"]))
            stub_ids[ident] = st
            d = stub_targets.setdefault(
                (exe, st["stub_segment"]), {})
            r = by_key.get((exe, "ov%d" % oi, st["dest_offset"]))
            if r is None:
                r = dict(offset=st["dest_offset"], size=None,
                         kind="stub-destination-missing", name="",
                         candidates=[], winner=None, flavour="",
                         stub_dest_overlay=oi,
                         stub_dest_offset=st["dest_offset"])
            d[st["stub_offset"]] = r
    if out_of_extent:
        print("note: %d resident inventory row(s) fall "
              "outside their own segment's parsed extent "
              "[minoff, maxoff) and were kept out of the "
              "resident target dict: %s"
              % (len(out_of_extent),
                 ", ".join("%s seginfo %d (seg %#x) offset "
                           "%#x row %r"
                           % (e, i, sg, o, n)
                           for e, i, sg, o, n in
                           out_of_extent[:8]))
              + (" ..." if len(out_of_extent) > 8 else ""))
    if merged_segs:
        print("note: %d SegInfo entr(ies) share a resident "
              "segment value with an earlier entry; their row "
              "dicts were merged (conflicting offsets would "
              "have raised)" % merged_segs)
    type4_collisions = sum(1 for k in type4_segs if k in targets)
    if type4_collisions:
        print("note: %d type-4 (OVERLAY) SegInfo segment "
              "value(s) collide with a resident segment and "
              "were kept out of the resident target dict"
              % type4_collisions)
    return targets, stub_targets


def inventory_fingerprint(rows):
    """SHA-256 over the canonical inventory content, excluding
    the 'rec' field census itself attaches. mkmanifest strips
    'rec' the same way, so the fingerprint binds census.json's
    annotations to the inventory version they describe."""
    proj = [{k: v for k, v in r.items() if k != "rec"}
            for r in rows]
    blob = json.dumps(proj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode()
    return hashlib.sha256(blob).hexdigest()


def _atomic_dump(obj, path):
    # A uniquely-named temp file per writer: two concurrent
    # census runs must not share a fixed ".tmp" name and
    # interleave their writes.
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path),
                               prefix=".census-", suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        json.dump(obj, fh, indent=1)
    os.replace(tmp, path)


def _validate_layout(parsed, exe_bytes):
    """Cross-validate the seginfo.json sidecar against parse_mz
    (the parser of record): entry counts, COMPLETE and UNIQUE
    idx sets (a duplicated sidecar entry that silently replaced
    another segment is a hard error -- the count alone cannot
    see it), per-entry segment / extent / type / minoff,
    overlay counts and sizes. Returns nothing; raises
    SystemExit on any disagreement."""
    for exe in ("orion", "starmap"):
        p = parsed[exe]
        entries = SEGINFO[exe]["entries"]
        if len(entries) != len(p["seginfo"]):
            raise SystemExit(
                "seginfo.json lists %d %s entries, parse_mz "
                "parsed %d -- sidecar disagrees with the parser "
                "of record" % (len(entries), exe, len(p["seginfo"])))
        idxs = sorted(e["idx"] for e in entries)
        if idxs != list(range(len(entries))):
            raise SystemExit(
                "seginfo.json %s entry idx values are not the "
                "complete set 0..%d (a duplicated or missing "
                "idx would silently drop a segment from the "
                "census): %s" % (exe, len(entries) - 1, idxs))
        if len(SEGINFO[exe]["overlays"]) != len(p["overlays"]):
            raise SystemExit(
                "seginfo.json lists %d %s overlays, parse_mz "
                "parsed %d" % (len(SEGINFO[exe]["overlays"]), exe,
                               len(p["overlays"])))
        for e in entries:
            s = p["seginfo"][e["idx"]]
            if s["seg"] != e["seg"] or s["maxoff"] != e["maxoff"] \
                    or s["minoff"] != e["minoff"] \
                    or parse_mz.TYPES.get(s["typ"]) != e["typename"]:
                raise SystemExit(
                    "seginfo.json %s entry %d (seg %#x maxoff %#x "
                    "minoff %#x %s) disagrees with parse_mz (seg "
                    "%#x maxoff %#x minoff %#x %s)"
                    % (exe, e["idx"], e["seg"], e["maxoff"],
                       e["minoff"], e["typename"], s["seg"],
                       s["maxoff"], s["minoff"],
                       parse_mz.TYPES.get(s["typ"])))
            if e["typename"] == "STUB":
                oi = e["overlay_idx"]
                if not (0 <= oi < len(p["overlays"])):
                    raise SystemExit(
                        "seginfo.json %s entry %d names overlay "
                        "%d, parse_mz parsed %d"
                        % (exe, e["idx"], oi, len(p["overlays"])))
                if SEGINFO[exe]["overlays"][oi]["segment_size"] \
                        != p["overlays"][oi]["segment_size"]:
                    raise SystemExit(
                        "seginfo.json %s overlay %d size %d "
                        "disagrees with parse_mz (%d)"
                        % (exe, oi,
                           SEGINFO[exe]["overlays"][oi]
                           ["segment_size"],
                           p["overlays"][oi]["segment_size"]))


def main():
    # Read each EXE ONCE and parse that exact snapshot: the
    # layout, the tiles' expected content, and the targets all
    # describe the same bytes.
    exe_bytes = {exe: open(os.path.join(ROOT, "game",
                                         exe.upper() + ".EXE"),
                           "rb").read()
                 for exe in ("orion", "starmap")}
    parsed = {exe: parse_mz.parse(os.path.join(ROOT, "game",
                                                exe.upper() + ".EXE"),
                                  data=exe_bytes[exe])
              for exe in ("orion", "starmap")}
    _validate_layout(parsed, exe_bytes)
    # The JOB SET is derived from parse_mz alone: every parsed
    # CODE segment with a nonzero extent, and every parsed
    # overlay (attributed by SegInfo order -- parse_mz appends
    # one overlay per STUB entry, in table order, and each
    # stub record carries that same overlay_seg_num). The
    # sidecar is consulted only to LOCATE the tile file for an
    # identity the parser already established, and its
    # stub->overlay attribution must agree with the derived
    # one. Every tile's CONTENT is verified against the EXE
    # bytes; a missing, unreadable, or stale tile aborts
    # before any output file is touched.
    jobs = []   # (key, exe, si, entry, tile, rows)
    for exe in ("orion", "starmap"):
        p = parsed[exe]
        d = exe_bytes[exe]
        sidecar = {e["idx"]: e for e in SEGINFO[exe]["entries"]}
        ov_seen = 0
        for idx, s in enumerate(p["seginfo"]):
            tname = parse_mz.TYPES[s["typ"]]
            if tname == "CODE" and s["maxoff"] > 0:
                e = sidecar.get(idx)
                if e is None:
                    raise SystemExit(
                        "no seginfo.json entry for parsed %s "
                        "segment %d -- cannot locate its tile"
                        % (exe, idx))
                tile = open(os.path.join(HERE, "tiles",
                                         e["slice_file"]), "rb").read()
                want = d[p["exe_start"] + s["seg"] * 16:
                         p["exe_start"] + s["seg"] * 16
                         + s["maxoff"]]
                if tile != want:
                    raise SystemExit(
                        "tile %s content disagrees with %s.EXE "
                        "(%d bytes vs the %d-byte load-image "
                        "slice at segment %#x)"
                        % (e["slice_file"], exe.upper(), len(tile),
                           len(want), s["seg"]))
                entry = dict(idx=idx, seg=s["seg"],
                             maxoff=s["maxoff"], minoff=s["minoff"],
                             typename="CODE")
                rows = [r for r in ROWS
                        if r["exe"] == exe and r["seginfo"] == idx]
                jobs.append(("%s:%d" % (exe, idx), exe,
                             idx, entry, tile, rows))
            elif tname == "STUB":
                oi = ov_seen
                ov_seen += 1
                e = sidecar.get(idx)
                if e is None:
                    raise SystemExit(
                        "no seginfo.json entry for parsed %s "
                        "stub segment %d -- cannot locate its "
                        "tile" % (exe, idx))
                if e["overlay_idx"] != oi:
                    raise SystemExit(
                        "seginfo.json attributes %s stub entry "
                        "%d to overlay %d, parse_mz derives "
                        "overlay %d from the stub table"
                        % (exe, idx, e["overlay_idx"], oi))
                ov = p["overlays"][oi]
                tile = open(os.path.join(HERE, "tiles",
                                         e["tile_file"]), "rb").read()
                want = d[ov["file_offset"]:
                         ov["file_offset"] + ov["segment_size"]]
                if tile != want:
                    raise SystemExit(
                        "tile %s content disagrees with %s.EXE "
                        "(%d bytes vs the %d-byte overlay payload)"
                        % (e["tile_file"], exe.upper(), len(tile),
                           len(want)))
                oentry = dict(idx=idx, typename="STUB",
                              segment_size=ov["segment_size"])
                rows = [r for r in ROWS
                        if r["exe"] == exe
                        and r["seginfo"] == "ov%d" % oi]
                jobs.append(("%s:ov%d" % (exe, oi), exe,
                             "ov%d" % oi, oentry, tile, rows))
    # No coverage domain, no census (round 6): a plain MZ whose
    # parsed tables schedule no jobs at all (no CODE segments,
    # no overlays) would otherwise write a writable 0/0 census
    # that downstream stages cannot distinguish from a real
    # one. Reject the input before anything is written.
    _domain = sum(e.get("maxoff", e.get("segment_size", 0))
                  for _k, _x, _s, e, _t, _r in jobs)
    if not jobs or _domain <= 0:
        raise SystemExit(
            "census has no coverage domain: parse_mz derived "
            "%d job(s) covering %d bytes from the EXEs -- the "
            "input's segment tables are empty, so there is "
            "nothing to census and no census is written"
            % (len(jobs), _domain))
    targets, stub_targets = build_targets(parsed)
    # Attach SPIKE records and resolve sizes (documented
    # priority: header size > spike record > *_orig.bin
    # length). This runs only after every input above has been
    # read and validated. A record whose offset disagrees with
    # the row it was joined to (by bare name) supplies NEITHER
    # size NOR evidence: the row's rec is emptied and the
    # disagreement counted. A record with NO offset supplies no
    # size (a missing offset is not agreement). A row whose
    # size was left unresolved over a recorded size conflict
    # is never backfilled from either source: the conflict
    # stays visible in the output instead of being silently
    # arbitrated by this stage.
    recs = spike_records()
    mismatched = 0
    offsetless = 0
    withheld = 0
    for r in ROWS:
        rec = recs.get(r["name"], {})
        if rec and rec.get("offset") is None:
            # Round 6: an offset-less record is NOT attached
            # as evidence. Round 5 attached it by bare name
            # (only a present, disagreeing offset cleared it),
            # and mkmanifest could then promote its source /
            # attempt / patch fields for a row whose placement
            # the record never verified. Counted and reported
            # separately, like a disagreement.
            offsetless += 1
            rec = {}
        elif rec.get("offset") is not None \
                and rec["offset"] != r["offset"]:
            mismatched += 1
            rec = {}
        r["rec"] = rec
        if r["size"] is None and r.get("size_conflicts"):
            withheld += 1
            continue
        if r["size"] is None and "size" in rec \
                and rec.get("offset") == r["offset"]:
            r["size"] = rec["size"]
        if r["size"] is None:
            r["size"] = orig_bin_len(r["name"])
    report = {}
    for key, exe, si, e, tile, rows in jobs:
        report[key] = census_segment(exe, si, e, tile, rows,
                                     targets, stub_targets)
    # Rows in segments the census never visits: counted, not
    # silently dropped from the report.
    visited = set()
    for key in report:
        exe, si = key.split(":")
        visited.add((exe, si))
    unvisited = [r for r in ROWS
                 if (r["exe"], str(r["seginfo"])) not in visited]
    report["_meta"] = dict(
        manifest_fingerprint=inventory_fingerprint(ROWS),
        manifest_rows=len(ROWS),
        unvisited_rows=len(unvisited))
    _atomic_dump(report, os.path.join(HERE, "census.json"))
    _atomic_dump(ROWS, os.path.join(HERE, "manifest_raw.json"))
    print("spike records:", len(recs),
          "records whose offset disagrees with the row's:",
          mismatched,
          "offset-less records not attached as evidence:",
          offsetless,
          "conflicted sizes left unresolved (never backfilled):",
          withheld)
    if unvisited:
        print("WARNING: %d manifest rows sit in segments the census "
              "never visits" % len(unvisited))
    tot_cov = tot = 0
    for key in sorted(report):
        if key == "_meta":
            continue
        rep = report[key]
        tot_cov += rep["covered"]
        tot += rep["total"]
        extra = ""
        if rep["tile_mismatch"]:
            extra += " TILELEN=%d" % rep["tile_len"]
        if rep["invalid"]:
            extra += " INVALID=%d" % len(rep["invalid"])
        print("%-14s rows=%3d cover=%6d/%6d gaps=%d ovl=%d nosize=%d "
              "nocand=%d proflags=%d callflags=%d callint=%d "
              "callintbad=%d headbad=%d%s"
              % (key, rep["rows"], rep["covered"], rep["total"],
                 len(rep["gaps"]), len(rep["overlaps"]),
                 len(rep["nosize"]), len(rep["nocand"]),
                 len(rep["pro_bad"]), len(rep["call_bad"]),
                 rep["call_interior"],
                 len(rep["call_interior_bad"]),
                 1 if rep["head"]["bad"] else 0, extra))
    print("TOTAL covered %d/%d" % (tot_cov, tot))


if __name__ == "__main__":
    main()
