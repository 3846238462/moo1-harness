#!/usr/bin/env python3
"""Phase 2 step 1b (v2): build the span inventory from primary records.

Backbone = the attempt sources' own header comments (they state seg,
offset, size, flavour, and often patch/dgroup in code order), merged
with:
  - SPIKE-NOTES.md match records (winning attempt, patch/dgroup)
  - *_orig.bin files (size + content cross-check where present)

(harness/*_structure.md inventories are merged by the NEXT
pipeline step, merge_structure.py -- not here.)

Output: build/manifest_regen.json by default — a REGENERATION
is a re-derivation, not the curated inventory, and must never
overwrite build/manifest_raw.json by accident (round 3 lost
the accumulated inventory that way; it was recovered from a
mirror). Pass --out manifest_raw.json to write the curated
path explicitly, deliberately (paths are anchored at this
tool's own directory, build/, so the spelling is
"--out manifest_raw.json", NOT "--out
build/manifest_raw.json" -- round 6 docstring fix). The write
is ATOMIC (round 6): a uniquely-named temp file in the output
directory, renamed over the target, so an interrupted run can
never leave a truncated inventory behind -- including on the
explicit curated overwrite.

Honesty rules: a candidate whose header offset disagrees with its
filename offset is REJECTED (listed in the run output), not attached
on the filename's say-so. The same check applies to bare-name
candidates: one is attached to a row only when its header offset
is PRESENT and agrees with that row (or with the SPIKE record
that places it) — a header that states no offset cannot verify
a placement, and a missing value is not agreement. When several
candidates for one span give different header sizes,
the span's size is left unresolved (None) and the conflict is
recorded on the row — traversal order never arbitrates, in either
pass. Bare-name candidates that cannot be placed are listed
as dropped, by name, in the run output.

Source-priority rule (the one deliberate exception to "conflicts
never arbitrate"): pass 1 reads the attempt sources' OWN header
comments — the primary record — so a size resolved in pass 1
stands against pass-2 claims (SPIKE records and bare-candidate
headers, which are secondary transcriptions). A disagreeing
pass-2 claim is recorded in the row's size_conflicts; it does
not unset the pass-1 size. Among pass-2 claims themselves there
is no priority: distinct claimed sizes leave the row unresolved.

SPECIAL_SEG (below) is deliberately INCLUDED in this tool: it
is observed layout metadata of the target executables (which
segment each bare-named function was observed in), of the same
kind as the format constants and fingerprints the release
plan's cleanliness claim already allows ("format constants,
fingerprints, and observed layout metadata"). It is required
for standalone operation — there is no adapter file at the
regeneration stage to load it from — and it names no function
contents, only segment placements already stated in the
project's own records.
"""
import glob
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HARN = os.path.join(ROOT, "harness")

SRC_RE = re.compile(
    r"^attempt(\d+)_(?:(s|sm|ov|smov)(\d+)_)?([fh])?([0-9a-f]+)?(.*)\.c$")
SPECIAL_SEG = {
    "calc_angle": ("orion", 33), "calc_angle_do": ("orion", 33),
    "cos": ("orion", 33), "sin": ("orion", 33),
    "getbit": ("orion", 22), "setbit": ("orion", 22),
    "togbit": ("orion", 22), "strlower": ("orion", 22),
    "strupper": ("orion", 22),
    "dist_fast": ("orion", 23), "wrap_dist": ("orion", 23),
    "line_plot": ("orion", 23), "go_line_dist": ("orion", 23),
    "wrap_line_plot": ("orion", 23),
}


def header_info(path):
    t = open(path, errors="replace").read()
    head = t[:2000]
    info = {}
    m = re.search(r"(?:function|frameless unit|entry|span) at "
                  r"0x([0-9a-f]+),\s*(\d+)\s*bytes", head)
    if m:
        info["offset"] = int(m.group(1), 16)
        info["size"] = int(m.group(2))
    m = re.search(r"at seg offset 0x([0-9a-f]+),\s*(\d+)\s*bytes", head)
    if m and "offset" not in info:
        info["offset"] = int(m.group(1), 16)
        info["size"] = int(m.group(2))
    low = head.lower()
    if "frame-patch" in low or "framepatch" in low:
        info["flavour"] = "5-framepatch"
    elif "db transcription" in low or "db-spelled" in low:
        info["flavour"] = "4-transcription"
    elif "hybrid" in low or "inline-asm" in low or "inline asm" in low:
        info["flavour"] = "2-C+asm"
    elif "plain c" in low:
        info["flavour"] = "1-C"
    if "pascal" in low:
        info["variant"] = "pascal"
    elif re.search(r"\bnear\b", low):
        info["variant"] = "near"
    m = re.search(r"--patch in code order:\s*([0-9a-f:,\s]+)", head)
    if m:
        info["patch"] = m.group(1).strip().rstrip(".")
    m = re.search(r"--dgroup in code order:\s*([0-9a-f,\s]+)", head)
    if m:
        info["dgroup"] = m.group(1).strip().rstrip(".")
    m = re.search(r"\(ret=([0-9a-f]*)\)", head)
    if m:
        info["ret"] = m.group(1)
    return info, t


def body_flavour(t):
    m = re.search(r"\{(.*)\}\s*$", t, re.S)
    body = m.group(1) if m else ""
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    lines = [ln.strip() for ln in body.splitlines()]
    lines = [ln for ln in lines
             if ln and ln not in ("__asm {", "asm {", "}")]
    if lines and all(ln.startswith("db ") for ln in lines):
        return "4-transcription"
    return None


def _seg_key(si):
    return (0, si, "") if isinstance(si, int) else (1, 0, str(si))


def main():
    spans = {}   # (exe, seginfo, offset) -> row
    nosrc = []
    rejected = []        # (file, reason)
    hdr_sizes = {}       # span key -> {size: [files]}

    def row_for(exe, si, off):
        k = (exe, si, off)
        if k not in spans:
            spans[k] = dict(exe=exe, seginfo=si, offset=off, size=None,
                            name="", kind="function", candidates=[],
                            inv_source="")
        return spans[k]

    # ---- pass 1: attempt sources ----
    for path in sorted(glob.glob(os.path.join(HARN, "attempt*.c"))):
        fn = os.path.basename(path)
        m = SRC_RE.match(fn)
        if not m:
            continue
        att = int(m.group(1))
        info, t = header_info(path)
        bf = body_flavour(t)
        if bf and "flavour" not in info:
            info["flavour"] = bf
        elif bf == "4-transcription" and info.get("flavour") in (None,):
            info["flavour"] = bf
        cand = dict(file=fn, attempt=att,
                    flavour=info.get("flavour", "C"),
                    variant=info.get("variant", ""),
                    hdr_size=info.get("size"),
                    hdr_off=info.get("offset"),
                    patch=info.get("patch", ""),
                    dgroup=info.get("dgroup", ""),
                    ret=info.get("ret", ""))
        if m.group(2) and m.group(5):
            pre, segn = m.group(2), int(m.group(3))
            exe = "starmap" if pre in ("sm", "smov") else "orion"
            si = ("ov%d" % segn) if pre in ("ov", "smov") else segn
            off = int(m.group(5), 16)
            if "offset" in info and info["offset"] != off:
                rejected.append(
                    (fn, "header offset 0x%x != filename offset 0x%x"
                     % (info["offset"], off)))
                continue
            r = row_for(exe, si, off)
            r["candidates"].append(cand)
            if info.get("size"):
                hdr_sizes.setdefault((exe, si, off), {}) \
                    .setdefault(info["size"], []).append(fn)
            pre_name = {"s": "s", "sm": "sm", "ov": "ov", "smov": "smov"}
            r["name"] = "%s%d_%s%s" % (pre_name[pre], segn,
                                       m.group(4) or "", m.group(5))
            r["inv_source"] = "source-headers"
        else:
            stem = fn[:-2].split("_", 1)[1]
            cand["stem"] = stem
            nosrc.append(cand)

    # Resolve header sizes: a single distinct size wins; conflicting
    # sizes leave the span unresolved and are recorded on the row.
    nconflict = 0
    for k, by_size in hdr_sizes.items():
        r = spans[k]
        if len(by_size) == 1:
            r["size"] = next(iter(by_size))
        else:
            r["size_conflicts"] = [
                dict(size=s, files=fs) for s, fs in
                sorted(by_size.items())]
            nconflict += 1

    # ---- pass 2: special/bare names via SPIKE records ----
    # A bare-name candidate attaches only with PRESENT, agreeing
    # offsets: by name (its header offset must equal the named
    # row's offset), via a SPIKE record in its SPECIAL_SEG
    # segment (its header offset must equal the record's
    # offset), or by its own header offset within its special
    # segment. A header stating no offset verifies none of
    # these placements and the candidate is rejected, not
    # attached on trust. Sizes from this pass are CLAIMS,
    # resolved afterwards under the source-priority rule in the
    # module docstring. Anything still unplaced is reported as
    # dropped.
    spike = open(os.path.join(ROOT, "SPIKE-NOTES.md"),
                 errors="replace").read()
    dropped = []
    claims = {}   # id(row) -> [(size, source)]

    def claim(r, size, source):
        if size:
            claims.setdefault(id(r), []).append((size, source))

    for cand in nosrc:
        stem = cand["stem"]
        r = None
        for row in spans.values():
            if row["name"] == stem:
                r = row
                break
        if r is not None:
            if cand.get("hdr_off") is None:
                rejected.append(
                    (cand["file"],
                     "header states no offset; placement by "
                     "name on the row %s cannot be verified"
                     % stem))
                continue
            if cand["hdr_off"] != r["offset"]:
                rejected.append(
                    (cand["file"],
                     "header offset 0x%x != offset 0x%x of the "
                     "row named %s" % (cand["hdr_off"], r["offset"],
                                       stem)))
                continue
        elif stem in SPECIAL_SEG:
            exe, si = SPECIAL_SEG[stem]
            mm = re.search(r"`%s` \(0x([0-9a-f]+),\s*(\d+)\s*B"
                           % re.escape(stem), spike)
            if mm:
                soff = int(mm.group(1), 16)
                if cand.get("hdr_off") is None:
                    rejected.append(
                        (cand["file"],
                         "header states no offset; placement "
                         "via the SPIKE record for %s cannot be "
                         "verified" % stem))
                    continue
                if cand["hdr_off"] != soff:
                    rejected.append(
                        (cand["file"],
                         "header offset 0x%x != SPIKE offset "
                         "0x%x for %s" % (cand["hdr_off"], soff,
                                          stem)))
                    continue
                r = row_for(exe, si, soff)
                r["name"] = stem
                r["inv_source"] = "spike-records"
                claim(r, int(mm.group(2)), "spike-records")
            elif cand.get("hdr_off") is not None:
                r = row_for(exe, si, cand["hdr_off"])
                r["name"] = stem
                r["inv_source"] = "source-headers"
        if r is not None:
            r["candidates"].append(cand)
            claim(r, cand.get("hdr_size"), cand["file"])
            if not r["name"]:
                r["name"] = stem
        else:
            dropped.append((cand["file"], stem))

    # Resolve pass-2 size claims under the source-priority
    # rule (module docstring): a pass-1 size stands (disagreeing
    # claims join the conflict record); a row with a recorded
    # pass-1 conflict is never resolved by a later claim;
    # otherwise one distinct claimed size wins and several
    # leave the row unresolved.
    nconflict2 = 0
    for r in spans.values():
        cl = claims.get(id(r))
        if not cl:
            continue
        if r.get("size_conflicts"):
            have = {c.get("size") for c in r["size_conflicts"]}
            for s, src in cl:
                if s not in have and s != r["size"]:
                    r["size_conflicts"].append(
                        dict(size=s, files=[src]))
                    have.add(s)
            continue
        if r["size"] is not None:
            for s, src in cl:
                if s != r["size"]:
                    r.setdefault("size_conflicts", []).append(
                        dict(size=s, files=[src]))
            continue
        distinct = {s for s, _ in cl}
        if len(distinct) == 1:
            r["size"] = distinct.pop()
        else:
            by_size = {}
            for s, src in cl:
                by_size.setdefault(s, []).append(src)
            r["size_conflicts"] = [
                dict(size=s, files=fs) for s, fs in
                sorted(by_size.items())]
            nconflict2 += 1

    rows = sorted(spans.values(),
                  key=lambda r: (r["exe"], _seg_key(r["seginfo"]),
                                 r["offset"]))
    out_path = os.path.join(HERE, "manifest_regen.json")
    args = sys.argv[1:]
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            raise SystemExit("--out needs a path")
        out_path = args[i + 1]
        if not os.path.isabs(out_path):
            out_path = os.path.join(HERE, out_path)
    # Atomic write via a uniquely-named temp file + rename
    # (round 6), like census/mkmanifest/merge_structure: a
    # direct json.dump to the target could leave a truncated
    # file if the run is interrupted -- worst of all on the
    # explicit curated overwrite.
    _fd, _tmp = tempfile.mkstemp(dir=os.path.dirname(out_path),
                                 prefix=".mkinventory-",
                                 suffix=".tmp")
    with os.fdopen(_fd, "w") as _fh:
        json.dump(rows, _fh, indent=1)
    os.replace(_tmp, out_path)
    per = {}
    for r in rows:
        k = (r["exe"], str(r["seginfo"]))
        per[k] = per.get(k, 0) + 1
    print("span rows:", len(rows), "; bare/special candidates:",
          len(nosrc))
    for k in sorted(per, key=lambda x: (x[0], x[1])):
        print(" ", k, per[k])
    if rejected:
        print("REJECTED candidates (offset disagreement):")
        for fn, why in rejected:
            print(" ", fn, "--", why)
    if dropped:
        print("DROPPED bare candidates (could not be placed):")
        for fn, stem in dropped:
            print(" ", fn, "(stem %s)" % stem)
    if nconflict or nconflict2:
        print("spans with conflicting header sizes (left unresolved):",
              nconflict + nconflict2)
    print("wrote", out_path)
    if os.path.basename(out_path) != "manifest_raw.json":
        print("note: this is a regeneration; the curated "
              "build/manifest_raw.json was NOT overwritten "
              "(pass --out manifest_raw.json to do that "
              "deliberately)")


if __name__ == "__main__":
    main()
