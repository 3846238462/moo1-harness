#!/usr/bin/env python3
"""imagediff.py -- region-grouped whole-image diff between a
produced EXE and the original (BUILD-PLAN section 5).

The two files have different header sizes (the originals carry
+2,048 B of header slack; stock TLINK does not), so load-image
regions are compared at load-relative offsets (file offset
minus each file's own exe_start). The MZ header is compared
field by field and the relocation tables entry by entry, each
at its own location. A near-miss is reported as a near-miss.

The seginfo dataset (orion vs starmap) is chosen by EXACT match
of each dataset's entries against the original's OWN parsed
SegInfo table (same count, same order, every field equal) --
never by substring-matching the file path, and never by a
partial score: a dataset that does not match exactly is not
used at all, an empty table matches nothing, and if two
datasets match exactly the choice is ambiguous and neither is
used.

Verdict: exit 0 ONLY when the two files are byte-for-byte
identical over their whole length -- and that verdict is
reached BEFORE the seginfo sidecar is even loaded, so a
missing or malformed diagnostic sidecar can never block an
identity verdict on identical inputs. All diagnostics parse
the same byte snapshots the comparison used (no file is
re-read). The grouped comparison (header fields, relocation
tables, load-image regions, the FBOV/overlay tail, each file
measured from its own exe_end) runs independently of dataset
selection -- header, relocation, and tail comparisons happen
even when no dataset matches -- and reports SEPARATE totals
per unit (fields, entries, bytes), never one mixed-unit sum.
When the files are not byte-identical the grouped comparison
decides between DIFFERENT (a compared unit differs) and
PARTIAL (no compared unit differs, but unexamined bytes do).

Round-6 accounting rules: the sidecar is SCHEMA-VALIDATED
before any use -- valid JSON with the wrong shape degrades
exactly like a missing sidecar (regions skipped with a note;
header/relocation/tail still compared; never a raise from
the diagnostic path). A region slice that crosses the
load-image end is SPLIT at that boundary: its in-image bytes
count in the region tally and its beyond-image bytes count
only in the tail tally, so no byte is ever counted in both.
"Unexamined" counts ALL bytes of the original file that no
compared unit covers -- header slack and every other
never-compared byte, not just skipped region slices.
Round 7: sidecar field validation is conditional on use (an
entry carrying a positive slice_len must carry every field
the region loop uses, or the sidecar degrades like a missing
one), and region bounds are checked on the clipped range
actually compared, so a nominal slice extending past a file
does not skip its valid in-image prefix.
Usage errors exit 2.
"""

import json
import os
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import parse_mz  # noqa: E402

HDR_FIELDS = ["cblp", "cp", "crlc", "cparhdr", "minalloc",
              "maxalloc", "ss", "sp", "csum", "ip", "cs",
              "lfarlc", "ovno"]

SIZE_CUTOFF = 100000


def relocs(d, hdr):
    out = []
    base = hdr["lfarlc"]
    for i in range(hdr["crlc"]):
        off, seg = struct.unpack_from("<HH", d, base + 4 * i)
        out.append((off, seg))
    return out


def pick_datasets(seginfo, parsed_orig):
    """All dataset keys whose entries EXACTLY match the
    original's parsed SegInfo table (count, order, and every
    compared field). No partial credit: a zero-match or
    near-match dataset must never win by default, an empty
    original table matches nothing (not even an empty
    dataset), and the caller decides what an ambiguous
    (multi-match) result means."""
    want = [(s["seg"], s["maxoff"], s["typ"], s["minoff"])
            for s in parsed_orig["seginfo"]]
    if not want:
        return []
    out = []
    for key, data in seginfo.items():
        ents = [(e["seg"], e["maxoff"], e["typ"], e["minoff"])
                for e in data["entries"]]
        if ents == want:
            out.append(key)
    return out


def pick_dataset(seginfo, parsed_orig):
    """The single exactly-matching dataset key, or None when
    there is not exactly one."""
    m = pick_datasets(seginfo, parsed_orig)
    return m[0] if len(m) == 1 else None


# Byte offset of each compared header field in the MZ header
# (fields are consecutive 2-byte words starting at offset 2).
HDR_OFFSETS = {name: 2 + 2 * i for i, name in enumerate(HDR_FIELDS)}


def validate_sidecar(si):
    """Schema-check a loaded seginfo sidecar. Returns the
    sidecar unchanged when it has the shape every consumer
    here relies on -- a dict of datasets, each a dict with an
    "entries" list of dicts carrying int seg/maxoff/typ/
    minoff (dataset selection) and, when present, int
    idx/slice_len/file_offset and str typename (the region
    loop) -- and None when it does not. Round 6: round 5 fed
    valid-JSON-but-wrong-schema sidecars straight into
    pick_datasets / the region loop, where a missing key or a
    wrong type raised BEFORE the tail comparison ran; a
    schema failure must degrade exactly like a missing
    sidecar instead. Round 7: the field requirements are
    CONDITIONAL on use -- an entry carrying a positive
    slice_len is an entry the region loop will consume, so it
    must carry every field that loop uses (idx, typename,
    file_offset) with the right types; round 6 treated those
    as optional even then, and a matching entry with
    slice_len 1 and no file_offset passed validation and
    raised KeyError in the loop, again before the tail
    comparison. An entry failing the conditional check is a
    schema failure: degrade like a missing sidecar."""
    if not isinstance(si, dict):
        return None
    for key, data in si.items():
        if not isinstance(data, dict):
            return None
        ents = data.get("entries")
        if not isinstance(ents, list):
            return None
        for e in ents:
            if not isinstance(e, dict):
                return None
            for f in ("seg", "maxoff", "typ", "minoff"):
                if not isinstance(e.get(f), int) \
                        or isinstance(e.get(f), bool):
                    return None
            for f in ("idx", "slice_len", "file_offset"):
                if f in e and (not isinstance(e[f], int)
                               or isinstance(e[f], bool)):
                    return None
            if "typename" in e and not isinstance(e["typename"], str):
                return None
            if isinstance(e.get("slice_len"), int) \
                    and not isinstance(e.get("slice_len"), bool) \
                    and e["slice_len"] > 0:
                # This entry WILL be consumed by the region
                # loop: every field the loop uses is required.
                for f in ("idx", "file_offset"):
                    if not isinstance(e.get(f), int) \
                            or isinstance(e.get(f), bool):
                        return None
                if not isinstance(e.get("typename"), str):
                    return None
    return si


def main(argv):
    if len(argv) < 3:
        print("usage: imagediff.py PRODUCED.EXE ORIGINAL.EXE",
              file=sys.stderr)
        return 2
    prod_path, orig_path = argv[1], argv[2]
    seginfo_json = os.path.join(HERE, "seginfo.json")
    prod = open(prod_path, "rb").read()
    orig = open(orig_path, "rb").read()
    print("produced %d bytes, original %d bytes"
          % (len(prod), len(orig)))
    # The identity verdict comes FIRST, before any parsing or
    # sidecar load: byte-identical inputs are identical no
    # matter what state the diagnostics are in.
    if prod == orig:
        print("VERDICT: IDENTICAL (byte-for-byte over the whole "
              "file, %d bytes)" % len(orig))
        return 0
    # Parse the snapshots just read -- the diagnostics below
    # describe exactly the bytes being compared, never a
    # re-read of the files.
    po = parse_mz.parse(orig_path, data=orig)
    pp = parse_mz.parse(prod_path, data=prod)
    print("exe_start: produced %#x, original %#x"
          % (pp["exe_start"], po["exe_start"]))
    print("== MZ header fields (orig -> produced) ==")
    hdr_diff = 0
    for f in HDR_FIELDS:
        a, b = po["hdr"][f], pp["hdr"][f]
        mark = "" if a == b else "   <-- DIFF"
        if a != b:
            hdr_diff += 1
        print("  %-18s %#06x -> %#06x%s" % (f, a, b, mark))
    ro, rp = relocs(orig, po["hdr"]), relocs(prod, pp["hdr"])
    print("== relocations: orig %d, produced %d ==" % (len(ro),
                                                       len(rp)))
    prefix = 0
    for a, b in zip(ro, rp):
        if a != b:
            break
        prefix += 1
    print("  identical in-order prefix entries: %d" % prefix)
    # The tables are compared IN ORDER: a reordering is a
    # difference (the files differ there), even when the
    # multisets agree. The multiset figures are kept as a
    # diagnostic alongside.
    reloc_diff = sum(1 for a, b in zip(ro, rp) if a != b) \
        + abs(len(ro) - len(rp))
    co, cp_ = Counter(ro), Counter(rp)
    only_o = sum((co - cp_).values())
    only_p = sum((cp_ - co).values())
    if co != cp_:
        print("  only in orig: %d, only in produced: %d "
              "(multiset difference)" % (only_o, only_p))
    if reloc_diff:
        print("  in-order differing entries: %d" % reloc_diff)
    # Dataset selection gates ONLY the region section below;
    # header, relocation, and tail comparisons run regardless.
    exe = None
    try:
        si = json.load(open(seginfo_json))
    except (OSError, ValueError) as e:
        si = None
        print("note: seginfo sidecar unavailable (%s) -- region "
              "diagnostics skipped" % e)
    if si is not None and validate_sidecar(si) is None:
        si = None
        print("note: seginfo sidecar has an unexpected schema "
              "-- treated as unavailable, region diagnostics "
              "skipped (header, relocation, and tail "
              "comparisons still run)")
    if si is not None:
        matches = pick_datasets(si, po)
        if len(matches) == 1:
            exe = matches[0]
            print("dataset: %s (chosen by exact SegInfo match, "
                  "not by path)" % exe)
        elif len(matches) > 1:
            print("note: seginfo datasets %s ALL exactly match "
                  "the original's SegInfo table -- ambiguous, "
                  "region diagnostics skipped"
                  % ", ".join(sorted(matches)))
        else:
            print("note: no seginfo dataset exactly matches "
                  "the original's SegInfo table -- region "
                  "diagnostics skipped")
    # Coverage accounting (round 6): every compared unit
    # records the ORIGINAL-file byte ranges it actually
    # examined; "unexamined" at the end is every byte of the
    # original that no unit covered (header slack included),
    # not just skipped region slices.
    covered = [(HDR_OFFSETS[f], HDR_OFFSETS[f] + 2)
               for f in HDR_FIELDS]
    if po["hdr"]["crlc"]:
        covered.append((po["hdr"]["lfarlc"],
                        po["hdr"]["lfarlc"]
                        + 4 * po["hdr"]["crlc"]))
    region_diff = 0
    region_cmp = 0
    n_compared = n_noslice = n_cutoff = n_invalid = 0
    if exe is not None:
        print("== load-image regions (load-relative) ==")
        for e in si[exe]["entries"]:
            sl = e.get("slice_len") or 0
            if sl <= 0:
                n_noslice += 1
                continue
            if sl > SIZE_CUTOFF:
                n_cutoff += 1
                print("  seg%02d-%s SKIPPED: slice_len %d over "
                      "cutoff %d"
                      % (e["idx"], e["typename"], sl, SIZE_CUTOFF))
                continue
            rel = e["file_offset"] - po["exe_start"]
            o_end = e["file_offset"] + e["slice_len"]
            name = "seg%02d-%s" % (e["idx"], e["typename"])
            # Round 7: bounds are checked on the CLIPPED range
            # actually compared, not on the nominal full slice.
            # Round 6 checked the full slice first, so a slice
            # whose nominal extent ran past the produced file
            # was skipped whole even when its in-image prefix
            # was valid and comparable. The clip below is the
            # round-6 split at the load-image end, additionally
            # clipped to each file's actual length; only when
            # NO in-image byte survives the clip (the slice
            # starts before the load image, or at/past either
            # file's end or image end) is the region invalid.
            if rel < 0:
                n_invalid += 1
                print("  %-18s INVALID: region [%d, %d) outside "
                      "file bounds" % (name, e["file_offset"],
                                        o_end))
                continue
            # Round 6: a slice crossing the load-image end is
            # SPLIT at the boundary. Only its in-image bytes
            # count in the region tally; the beyond-image bytes
            # are compared (and counted) solely in the tail
            # tally below. Round 5 counted the whole slice in
            # the region tally AND its tail bytes again in the
            # tail tally.
            in_image = max(0, min(
                sl, po["exe_end"] - e["file_offset"],
                pp["exe_end"] - (pp["exe_start"] + rel),
                len(orig) - e["file_offset"],
                len(prod) - (pp["exe_start"] + rel)))
            if in_image <= 0:
                n_invalid += 1
                print("  %-18s INVALID: region [%d, %d) outside "
                      "file bounds" % (name, e["file_offset"],
                                        o_end))
                continue
            cross = in_image < sl
            seg_o = orig[e["file_offset"]:
                         e["file_offset"] + in_image]
            seg_p = prod[pp["exe_start"] + rel:
                         pp["exe_start"] + rel + in_image]
            n = min(len(seg_o), len(seg_p))
            diffs = [i for i in range(n) if seg_o[i] != seg_p[i]]
            dcount = len(diffs) + abs(len(seg_o) - len(seg_p))
            region_diff += dcount
            region_cmp += len(seg_o)
            covered.append((e["file_offset"],
                            e["file_offset"] + in_image))
            n_compared += 1
            label = name + (
                " (spans load-image end: %d of %d slice bytes "
                "in-image; the rest count in the tail tally "
                "only)" % (in_image, sl) if cross else "")
            if dcount:
                first = [hex(i) for i in diffs[:6]]
                print("  %-18s %6d/%6d diff  first: %s"
                      % (label, dcount, len(seg_o),
                         " ".join(first)))
            else:
                print("  %-18s      0/%6d" % (label, len(seg_o)))
    # Each file's tail (FBOV header + overlay payloads, or any
    # other trailing bytes) is measured from ITS OWN exe_end,
    # whether or not the original parsed as FBOV -- and whether
    # or not a dataset was selected.
    tail_diff = 0
    tail_cmp = 0
    seg_o = orig[po["exe_end"]:]
    seg_p = prod[pp["exe_end"]:]
    if seg_o or seg_p:
        n = min(len(seg_o), len(seg_p))
        diffs = sum(1 for i in range(n) if seg_o[i] != seg_p[i])
        tail_diff = diffs + abs(len(seg_o) - len(seg_p))
        tail_cmp = len(seg_o)
        covered.append((po["exe_end"], len(orig)))
        print("  %-18s %6d/%6d diff" % ("tail-after-image",
                                        tail_diff, len(seg_o)))
    if exe is not None:
        print("regions compared: %d (%d entries have no slice, "
              "%d over cutoff, %d invalid)"
              % (n_compared, n_noslice, n_cutoff, n_invalid))
    # Unexamined = every byte of the original file outside the
    # union of compared ranges (header slack, skipped/invalid/
    # no-slice region bytes, and anything else never compared).
    _cov = 0
    _cur = None
    for a, b in sorted(covered):
        a = max(a, 0)
        b = min(b, len(orig))
        if b <= a:
            continue
        if _cur is None:
            _cur = [a, b]
        elif a <= _cur[1]:
            _cur[1] = max(_cur[1], b)
        else:
            _cov += _cur[1] - _cur[0]
            _cur = [a, b]
    if _cur is not None:
        _cov += _cur[1] - _cur[0]
    unexamined = len(orig) - _cov
    print("TOTAL (grouped diagnostic, per unit): header fields "
          "differing: %d; relocation entries differing: %d; "
          "region bytes differing: %d of %d compared; tail bytes "
          "differing: %d of %d compared; unexamined bytes "
          "(original file, all causes): %d"
          % (hdr_diff, reloc_diff, region_diff, region_cmp,
             tail_diff, tail_cmp, unexamined))
    if hdr_diff or reloc_diff or region_diff or tail_diff:
        print("VERDICT: DIFFERENT")
        return 1
    print("VERDICT: PARTIAL -- no differences in the compared "
          "units, but the files are not byte-identical "
          "(unexamined bytes differ: header slack, unsectioned "
          "regions, or length)")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
