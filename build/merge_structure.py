#!/usr/bin/env python3
"""Phase 2 step 1b (v3): merge structure-file inventories and head
rows into build/manifest_raw.json.

- Structure bullets give span boundaries + data/head/tail rows for
  the segments whose structure files use the bullet/table formats;
  their function rows fill sizes the source headers lack (never
  overwrite a header size — conflicts are recorded for the census).
  A size left unresolved by a candidate conflict is never filled
  either: the structure value joins the conflict record instead,
  so no later stage silently arbitrates a recorded conflict.
  EVERY structure file for a segment is merged (a segment can have
  several, e.g. a main file and a unitisation supplement).
- A head row [0, minoff) is added for every resident CODE segment
  whose minoff > 0 (bytes owned by the predecessor's tail, plan §2).
- seg20 gets its inventory from a table transcribed from
  build/orion/seg20.c (Phase 317) WHEN that private input is
  supplied; the appends are guarded so a re-run is idempotent,
  and the table's offsets are cross-checked against seg20.c's
  own header listing. Without the input the seg20 step is
  skipped (see the contracts section below). Round 6: the
  table itself is EXTERNAL ADAPTER DATA, not part of this
  tool -- it lives in seg20_table.json (beside the adapter
  file or beside this tool; see load_seg20_table and the
  contracts section), so the published tool contains no
  transcribed game-specific names/offsets/sizes. The offset-0 seg20.c data
  row is a DISTINCT row from the generic [0, minoff) head row --
  both sit at offset 0, and supplements.py later drops the head
  row in favour of the seg20.c row -- so its guard keys on the
  seg20.c identity, not on the offset alone.
- Overlay rows are attributed by their ov<N>_ name, or by the
  enclosing "## Overlay #N" heading when unnamed; size conflicts
  are recorded for overlay rows exactly as for resident rows.
  Grouped bullets are validated as a WHOLE before any of their
  spans is admitted: a name count that disagrees with the span
  count, a name with no parseable offset suffix, or a derived
  offset outside the bullet's declared range rejects the entire
  group with a warning, never a partial merge.

Input / output contracts
------------------------
Inputs:
  build/manifest_raw.json  the inventory being merged into
                           (rows keyed by exe/seginfo/offset;
                           fields read: size, size_conflicts,
                           name; fields written: size,
                           size_conflicts, name, plus appended
                           rows).
  build/seginfo.json       segment table; only CODE entries'
                           minoff is read (head rows).
  harness/seg*_structure.md, harness/ov_structure.md
                           structure inventories in the
                           bullet/table formats parse_structure
                           accepts. Either may be absent: an
                           absent seg*_structure.md set simply
                           contributes no rows, and an absent
                           ov_structure.md skips the overlay
                           step with a warning.
  build/orion/seg20.c      OPTIONAL private adapter input (the
                           reconstructed seg20 module, NOT part
                           of the standalone toolset): when
                           present -- or when --seg20 PATH is
                           given -- the seg20 table is
                           cross-checked against its header
                           listing (a hard gate) and the seg20
                           rows are appended. When absent, the
                           seg20 step is SKIPPED with a warning
                           and the rest of the merge runs
                           standalone.
  seg20_table.json         the seg20 table DATA (transcribed
                           names/offsets/sizes), supplied BY
                           the adapter, never embedded in this
                           tool: --seg20-table PATH, or
                           seg20_table.json beside the --seg20
                           file, or beside this tool. Required
                           when the seg20 step runs (its
                           absence then is a hard error);
                           irrelevant when it does not. Round 7:
                           the adapter object also carries the
                           seg20 offset-zero data row
                           ("offset_zero_row": name/offset/
                           size/kind/notes) -- that row, too,
                           is adapter data, and its absence
                           when the seg20 step runs is a hard
                           error.
Output:
  build/manifest_raw.json  rewritten in place (atomically, via
                           a uniquely-named temp file) with the
                           merged rows; a summary line on
                           stdout. The merge is idempotent: a
                           second run over its own output
                           changes nothing.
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
SEGINFO = json.load(open(os.path.join(HERE, "seginfo.json")))
ROWS = json.load(open(os.path.join(HERE, "manifest_raw.json")))

BULLET = re.compile(
    r"^- \*\*(0x[0-9a-f]+)(?:\s*[–-]\s*(0x[0-9a-f]+))?\s*"
    r"\((\d+)(?:\s*B)?(?:\s*[×x]\s*(\d+))?\)"
    r"(?:\s+([^*]+?))?\*\*\s*[—-]?\s*(.*)$")
TABLE = re.compile(
    r"^\|\s*(0x[0-9a-f]+)\s*[–-]\s*(0x[0-9a-f]+)\s*\|[^|]*\|\s*(.*?)\s*\|")
HEAD27 = re.compile(
    r"^###\s+(\S+?):\s+0x([0-9a-f]+)\s*[–-]\s*0x([0-9a-f]+)\s*"
    r"\((\d+) bytes?\)")
OVHEAD = re.compile(r"^##\s+Overlay #(\d+)")


def parse_structure(path, overlay_headings=False):
    """Return (rows, warnings). Each row: offset, size, name, text;
    with overlay_headings, rows also carry 'ovseg' from the most
    recent '## Overlay #N' heading (or None)."""
    rows = []
    warnings = []
    cur_ov = None
    for ln in open(path, errors="replace"):
        ln = ln.rstrip("\n")
        if overlay_headings:
            mh = OVHEAD.match(ln)
            if mh:
                cur_ov = "ov" + mh.group(1)
                continue
        m = BULLET.match(ln)
        if m:
            lo = int(m.group(1), 16)
            hi = int(m.group(2), 16) if m.group(2) else None
            size = int(m.group(3))
            cnt = int(m.group(4)) if m.group(4) else 1
            names = []
            if m.group(5):
                names = [x.strip() for x in m.group(5).split(",")]
            text = m.group(6) or ""
            if cnt > 1 and len(names) == cnt:
                # Validate the WHOLE group before admitting
                # any span: every name must yield an offset,
                # and every derived span must lie inside the
                # bullet's declared range. A partially valid
                # group is rejected entire -- admitting the
                # parseable half would silently invent the
                # other half's boundaries.
                group = []
                bad = None
                # Round 6: a bullet with no declared range end
                # (hi is None) still gets an upper bound -- the
                # group declares cnt spans of `size` bytes
                # starting at lo, so no derived span may reach
                # past lo + cnt*size. Round 5 checked only the
                # lower bound for such bullets. Duplicate
                # derived offsets within the group are also
                # rejected whole: two names at one offset would
                # collapse into a single row in find_row() and
                # one span would silently vanish.
                eff_hi = hi if hi is not None \
                    else lo + cnt * size - 1
                seen_offs = set()
                for nm in names:
                    # The offset is the hex after the name's
                    # trailing _f/_h marker (s17_f01be -> 0x1be);
                    # the marker letter itself is not a hex
                    # digit of the offset.
                    mo = re.search(r"(?:^|_)[fh]([0-9a-f]+)$", nm)
                    if mo is None:
                        bad = ("grouped bullet name %r has no "
                               "parseable _f/_h offset suffix"
                               % nm)
                        break
                    off = int(mo.group(1), 16)
                    if off in seen_offs:
                        bad = ("grouped bullet name %r repeats "
                               "offset 0x%x already derived in "
                               "this group -- the spans would "
                               "collapse into one row"
                               % (nm, off))
                        break
                    seen_offs.add(off)
                    if off < lo or off + size - 1 > eff_hi:
                        bad = ("grouped bullet name %r derives "
                               "span [0x%x, 0x%x) outside the "
                               "declared range [0x%x, 0x%x]"
                               % (nm, off, off + size, lo,
                                  eff_hi + 1))
                        break
                    group.append((off, nm))
                if bad is not None:
                    warnings.append(
                        "%s: %s -- whole group rejected"
                        % (os.path.basename(path), bad))
                else:
                    for off, nm in group:
                        rows.append(dict(offset=off, size=size,
                                         name=nm, text=text,
                                         ovseg=cur_ov))
            elif cnt > 1:
                warnings.append(
                    "%s: grouped bullet at 0x%x claims %d spans but "
                    "names %d -- rejected, not collapsed"
                    % (os.path.basename(path), lo, cnt, len(names)))
            elif hi is not None and not names:
                rows.append(dict(offset=lo, size=hi - lo + 1, name="",
                                 text=text, ovseg=cur_ov))
            else:
                rows.append(dict(offset=lo, size=size,
                                 name=names[0] if names else "",
                                 text=text, ovseg=cur_ov))
            continue
        m = TABLE.match(ln)
        if m:
            lo, hi = int(m.group(1), 16), int(m.group(2), 16)
            rows.append(dict(offset=lo, size=hi - lo + 1, name="",
                             text=m.group(3), ovseg=cur_ov))
            continue
        m = HEAD27.match(ln)
        if m:
            rows.append(dict(offset=int(m.group(2), 16),
                             size=int(m.group(4)), name=m.group(1),
                             text="structure heading", ovseg=cur_ov))
    return rows, warnings


def kind_of(text, name):
    if name:
        return "function"
    t = text.lower()
    if "data" in t or "table" in t or "statics" in t:
        return "data"
    if "tail" in t:
        return "tail"
    if "head" in t:
        return "head"
    return "data"


def find_row(exe, si, off):
    for r in ROWS:
        if r["exe"] == exe and r["seginfo"] == si and r["offset"] == off:
            return r
    return None


def _record_conflict(r, size, source):
    """Append a size conflict (with its source) unless the
    identical one is recorded."""
    ent = dict(from_structure=size, source=source)
    lst = r.setdefault("size_conflicts", [])
    if ent not in lst:
        lst.append(ent)
        return 1
    return 0


def _seg20_table_candidates(seg20_path=None, table_path=None):
    candidates = []
    if table_path is not None:
        if not os.path.exists(table_path):
            raise SystemExit(
                "--seg20-table input %s does not exist"
                % table_path)
        candidates.append(table_path)
    if seg20_path:
        candidates.append(os.path.join(
            os.path.dirname(os.path.abspath(seg20_path)),
            "seg20_table.json"))
    candidates.append(os.path.join(HERE, "seg20_table.json"))
    return candidates


def _load_seg20_adapter(seg20_path=None, table_path=None):
    """The raw parsed adapter JSON from the first candidate
    file that exists, or None when no adapter data is found
    anywhere."""
    for p in _seg20_table_candidates(seg20_path, table_path):
        if os.path.exists(p):
            try:
                return json.load(open(p)), p
            except ValueError as e:
                raise SystemExit(
                    "seg20 table data in %s is malformed: %s"
                    % (p, e))
    return None, None


def load_seg20_table(seg20_path=None, table_path=None):
    """Load the seg20 inventory table from EXTERNAL adapter
    data (round 6): the transcribed game-specific names /
    offsets / sizes no longer live inside this tool. The table
    is adapter-provided data -- a JSON list of
    [name, offset, size] triples (the "rows" member of the
    adapter object; a bare list is also accepted) -- looked up
    in this order: an explicit --seg20-table PATH;
    seg20_table.json beside the --seg20 adapter file;
    seg20_table.json beside this tool (the private adapter
    data file the project ships to itself,
    build/seg20_table.json -- data, not code, and not part of
    the published tool). Returns a list of
    (name, offset, size) tuples, or None when no table data
    is found anywhere."""
    raw, p = _load_seg20_adapter(seg20_path, table_path)
    if raw is None:
        return None
    rows = raw.get("rows") if isinstance(raw, dict) else raw
    try:
        table = [(str(n), int(o), int(s)) for n, o, s in rows]
    except (ValueError, TypeError) as e:
        raise SystemExit(
            "seg20 table data in %s is malformed: %s" % (p, e))
    if not table:
        raise SystemExit("seg20 table data in %s is empty" % p)
    return table


def load_seg20_offset_zero(seg20_path=None, table_path=None):
    """Load the seg20 OFFSET-ZERO data row from the same
    external adapter data (round 7): round 6 externalised the
    table but main() still embedded this one row -- a name
    and its six-byte size -- as a literal. The adapter object
    carries it as "offset_zero_row": {name, offset, size,
    kind, notes}. Returns that dict, or None when the adapter
    data has no such row (the seg20 step then cannot run:
    the row is adapter data, and the tool does not invent
    it)."""
    raw, p = _load_seg20_adapter(seg20_path, table_path)
    if raw is None or not isinstance(raw, dict):
        return None
    z = raw.get("offset_zero_row")
    if not isinstance(z, dict):
        return None
    try:
        return dict(name=str(z["name"]),
                    offset=int(z["offset"]),
                    size=int(z["size"]),
                    kind=str(z["kind"]),
                    notes=str(z["notes"]))
    except (KeyError, ValueError, TypeError) as e:
        raise SystemExit(
            "seg20 offset-zero row in %s is malformed: %s"
            % (p, e))


def seg20_header_offsets(path=None):
    """Offsets listed in seg20.c's own header comment, for
    cross-checking the external seg20 table (load_seg20_table).
    Returns {name: offset}, or None
    if the file is absent (and no explicit path was demanded).

    Name spellings are normalised: the header may list a name
    as f20f or as s20_f20f; both spellings register under both
    keys. Two declarations of the same name (under either
    spelling) with DIFFERENT offsets are a conflict and abort
    -- keeping the last one would let a typo silently move a
    span."""
    p = path or os.path.join(HERE, "orion", "seg20.c")
    if not os.path.exists(p):
        if path is not None:
            raise SystemExit(
                "--seg20 input %s does not exist" % path)
        return None
    head = open(p, errors="replace").read(2000)
    out = {}
    for m in re.finditer(r"(f[0-9a-f]+|s20_f[0-9a-f]+)\s+0x([0-9a-f]+)",
                         head):
        name, off = m.group(1), int(m.group(2), 16)
        keys = [name]
        if name.startswith("s20_"):
            keys.append(name[4:])
        else:
            keys.append("s20_" + name)
        for k in keys:
            if k in out and out[k] != off:
                raise SystemExit(
                    "seg20.c header declares %s at both 0x%x "
                    "and 0x%x -- conflicting declarations are "
                    "rejected, not arbitrated" % (k, out[k], off))
            out[k] = off
    return out


def main():
    added = filled = conflicts = notfilled = 0
    warnings = []
    structmap = {}
    for path in sorted(glob.glob(os.path.join(HARN, "seg*_structure.md"))):
        mm = re.match(r"seg(\d+)(?:_.*)?_structure\.md",
                      os.path.basename(path))
        if mm:
            structmap.setdefault(int(mm.group(1)), []).append(path)
    for segn, paths in sorted(structmap.items()):
        for path in paths:
            srows, warns = parse_structure(path)
            warnings.extend(warns)
            for srow in srows:
                r = find_row("orion", segn, srow["offset"])
                if r is None:
                    ROWS.append(dict(
                        exe="orion", seginfo=segn, offset=srow["offset"],
                        size=srow["size"], name=srow["name"],
                        kind=kind_of(srow["text"], srow["name"]),
                        candidates=[], inv_source="structure",
                        notes=srow["text"][:120], rec={}))
                    added += 1
                else:
                    if r["size"] is None and r.get("size_conflicts"):
                        # A size the candidates left unresolved
                        # in conflict is NOT quietly resolved by
                        # a structure row: record it, don't fill.
                        conflicts += _record_conflict(
                            r, srow["size"], "structure")
                        notfilled += 1
                    elif r["size"] is None:
                        r["size"] = srow["size"]
                        filled += 1
                    elif r["size"] != srow["size"]:
                        conflicts += _record_conflict(
                            r, srow["size"], "structure")
                    if not r["name"] and srow["name"]:
                        r["name"] = srow["name"]
    # ov_structure bullets (an absent file skips the step with
    # a warning, like every other optional input)
    ovpath = os.path.join(HARN, "ov_structure.md")
    if os.path.exists(ovpath):
        srows, warns = parse_structure(ovpath,
                                       overlay_headings=True)
        warnings.extend(warns)
    else:
        srows = []
        warnings.append(
            "ov_structure.md absent -- overlay structure step "
            "skipped")
    for srow in srows:
        mm = re.match(r"ov(\d+)_", srow["name"])
        si = ("ov" + mm.group(1)) if mm else srow.get("ovseg")
        if si is None:
            warnings.append(
                "ov_structure.md: row at 0x%x has no overlay "
                "attribution -- skipped" % srow["offset"])
            continue
        r = find_row("orion", si, srow["offset"])
        if r is None:
            ROWS.append(dict(
                exe="orion", seginfo=si, offset=srow["offset"],
                size=srow["size"], name=srow["name"],
                kind=kind_of(srow["text"], srow["name"]),
                candidates=[], inv_source="structure:ov", notes="",
                rec={}))
            added += 1
        elif r["size"] is None and r.get("size_conflicts"):
            conflicts += _record_conflict(r, srow["size"],
                                          "structure:ov")
            notfilled += 1
        elif r["size"] is None:
            r["size"] = srow["size"]
            filled += 1
        elif r["size"] != srow["size"]:
            conflicts += _record_conflict(r, srow["size"], "structure:ov")
    # head rows from minoff (resident CODE, both EXEs)
    for exe in ("orion", "starmap"):
        for e in SEGINFO[exe]["entries"]:
            if e["typename"] == "CODE" and e["minoff"] > 0:
                if find_row(exe, e["idx"], 0) is None:
                    ROWS.append(dict(
                        exe=exe, seginfo=e["idx"], offset=0,
                        size=e["minoff"], name="", kind="head",
                        candidates=[], inv_source="seginfo-minoff",
                        notes="predecessor tail / head bytes", rec={}))
                    added += 1
    # seg20 inventory transcribed from build/orion/seg20.c (Phase 317).
    # seg20.c is a PRIVATE adapter input, not part of the
    # standalone toolset: when it is absent (and --seg20 was not
    # given) the seg20 step is skipped with a warning and the
    # rest of the merge stands on its own. When it IS supplied,
    # the cross-check against its header listing is a hard
    # gate: a missing name or a disagreeing offset aborts the
    # merge.
    seg20_path = None
    seg20_table_path = None
    args = sys.argv[1:]
    if "--seg20" in args:
        i = args.index("--seg20")
        if i + 1 >= len(args):
            raise SystemExit("--seg20 needs a path")
        seg20_path = args[i + 1]
    if "--seg20-table" in args:
        i = args.index("--seg20-table")
        if i + 1 >= len(args):
            raise SystemExit("--seg20-table needs a path")
        seg20_table_path = args[i + 1]
    hdr_offs = seg20_header_offsets(seg20_path)
    if hdr_offs is None:
        warnings.append(
            "build/orion/seg20.c not supplied -- seg20 table "
            "step skipped (pass --seg20 PATH to enable it); "
            "the standalone merge is unaffected")
    else:
        seg20_table = load_seg20_table(seg20_path,
                                       seg20_table_path)
        if seg20_table is None:
            raise SystemExit(
                "seg20 adapter input supplied but no seg20 "
                "table data found (looked for --seg20-table, "
                "seg20_table.json beside the adapter file, and "
                "seg20_table.json beside this tool) -- the "
                "table is external adapter data and the seg20 "
                "step cannot run without it")
        for name, off, _size in seg20_table:
            if name not in hdr_offs:
                raise SystemExit(
                    "seg20.c header does not list %s -- the seg20 "
                    "table cannot be cross-checked" % name)
            if hdr_offs[name] != off:
                raise SystemExit(
                    "seg20 table offset for %s (0x%x) disagrees "
                    "with seg20.c header (0x%x)"
                    % (name, off, hdr_offs[name]))
        # The seg20.c offset-0 data row is distinct from the
        # generic head row at the same offset (see module
        # docstring): append it unless a seg20.c row is
        # already there. Round 7: the row itself (name, size,
        # kind, notes) is ADAPTER DATA, loaded from
        # seg20_table.json like the table -- round 6 left it
        # embedded here as a literal. Its absence from the
        # adapter data aborts the seg20 step rather than
        # letting the tool invent it.
        zero = load_seg20_offset_zero(seg20_path,
                                      seg20_table_path)
        if zero is None:
            raise SystemExit(
                "seg20 adapter data carries no offset_zero_row "
                "-- the offset-0 seg20 row is adapter data and "
                "the seg20 step cannot run without it")
        if not any(r["exe"] == "orion" and r["seginfo"] == 20
                   and r["offset"] == zero["offset"]
                   and r.get("inv_source") == "seg20.c"
                   for r in ROWS):
            ROWS.append(dict(exe="orion", seginfo=20,
                             offset=zero["offset"],
                             size=zero["size"],
                             name=zero["name"],
                             kind=zero["kind"],
                             candidates=[], inv_source="seg20.c",
                             notes=zero["notes"],
                             rec={}))
            added += 1
        for name, off, size in seg20_table:
            if find_row("orion", 20, off) is None:
                ROWS.append(dict(exe="orion", seginfo=20,
                                 offset=off, size=size, name=name,
                                 kind="function", candidates=[],
                                 inv_source="seg20.c",
                                 notes="Phase 317 module (already "
                                       "gated)", rec={}))
                added += 1
    man_path = os.path.join(HERE, "manifest_raw.json")
    fd, tmp = tempfile.mkstemp(dir=HERE, prefix=".merge-",
                               suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        json.dump(ROWS, fh, indent=1)
    os.replace(tmp, man_path)
    print("added %d rows, filled %d sizes, %d size conflicts, "
          "%d structure sizes withheld over candidate conflicts"
          % (added, filled, conflicts, notfilled))
    for w in warnings:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
