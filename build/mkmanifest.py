#!/usr/bin/env python3
"""mkmanifest.py -- emit build/manifest.csv (BUILD-PLAN section 6,
step 1 format) from manifest_raw.json + census.json.

Columns: exe, seginfo, offset, size, kind, name, flavour,
winning_source, winner_basis, patch, dgroup, note.

Winner resolution: explicit winner, else the candidate named by
the SPIKE record, else the highest-attempt candidate, else NONE.
The basis is reported per row in winner_basis: "explicit
(recorded)" means a winner recorded in the inventory whose
source file exists on disk (this tool reports recorded evidence;
it does not re-run matches -- validation lives in census.py and
the module gates); a recorded winner whose file is missing is
labelled UNVERIFIED. "spike-record" is the record's own
candidate, held to the same presence rule (a named source whose
file is missing is labelled UNVERIFIED, exactly like an explicit
winner); if the record names a candidate the row does not
have, its evidence -- including its attempt number -- does NOT
transfer to another candidate. Attempt-only evidence (a record
with an attempt number but no named source) selects a candidate
only when EXACTLY ONE candidate carries that attempt; with
several, it cannot choose and falls through. "highest-attempt" is an
UNVERIFIED selection (the highest attempt may be a failed one)
and is labelled as such. patch/dgroup are taken from the
selected candidate itself -- never paired in from a different
attempt's record (the SPIKE record's values may only fill a
field the record's own candidate leaves empty).

census.json, when present, is read and cross-checked: a row whose
span the census reports as overlapping gets the fact appended to
its note -- but only when census.json's _meta fingerprint
matches the inventory actually loaded (same canonicalisation
census.py uses: rows minus the 'rec' field). A missing or
mismatched fingerprint means the annotations describe another
inventory version and are skipped with a warning. Duplicate
(exe, seginfo, offset) spans in the inventory are a hard error,
raised before the CSV is touched. The CSV is written via temp
file + rename.
"""
import csv, hashlib, json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLD = os.path.join(ROOT, "build")
rows = json.load(open(os.path.join(BLD, "manifest_raw.json")))
CENSUS = {}
census_path = os.path.join(BLD, "census.json")
if os.path.exists(census_path):
    CENSUS = json.load(open(census_path))
else:
    print("WARNING: build/census.json not found -- winner bases "
          "cannot be cross-checked against the census",
          file=sys.stderr)


def _on_disk(rel):
    """True if rel names an existing FILE, as given (relative to
    the repo root) or under harness/."""
    if not rel:
        return False
    return os.path.isfile(os.path.join(ROOT, rel)) or \
        os.path.isfile(os.path.join(ROOT, "harness", rel))


def _inventory_fingerprint(rows):
    """Same canonicalisation census.py uses: SHA-256 over the
    rows with the 'rec' field stripped."""
    proj = [{k: v for k, v in r.items() if k != "rec"}
            for r in rows]
    blob = json.dumps(proj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode()
    return hashlib.sha256(blob).hexdigest()


CENSUS_OK = True
if CENSUS:
    _fp = (CENSUS.get("_meta") or {}).get("manifest_fingerprint")
    if _fp is None:
        print("WARNING: census.json carries no inventory "
              "fingerprint -- overlap annotations skipped",
              file=sys.stderr)
        CENSUS_OK = False
    elif _fp != _inventory_fingerprint(rows):
        print("WARNING: census.json describes a different "
              "inventory version (fingerprint mismatch) -- "
              "overlap annotations skipped", file=sys.stderr)
        CENSUS_OK = False


def pick(r):
    """Return (candidate_or_None, basis)."""
    if r.get("winner"):
        w = r["winner"]
        if _on_disk(w.get("file")):
            return w, "explicit (recorded)"
        return w, "explicit (recorded; source missing -- " \
            "UNVERIFIED)"
    rec = r.get("rec") or {}
    src = rec.get("source")
    if src:
        for c in r["candidates"]:
            if c["file"] == src:
                # The record's own candidate: its evidence is
                # only as good as its presence -- a named source
                # whose file is missing is labelled exactly like
                # a missing explicit winner.
                if _on_disk(c.get("file")):
                    return c, "spike-record"
                return c, "spike-record (recorded; source " \
                    "missing -- UNVERIFIED)"
        # The record names a candidate this row does not have:
        # its evidence -- including its attempt number -- does
        # not transfer to a different candidate. Fall through to
        # the unverified selection.
    elif rec.get("attempt"):
        same = [c for c in r["candidates"]
                if c.get("attempt") == rec["attempt"]]
        if len(same) == 1:
            c = same[0]
            if _on_disk(c.get("file")):
                return c, "spike-record"
            return c, "spike-record (recorded; source " \
                "missing -- UNVERIFIED)"
        # Zero or SEVERAL candidates carry the recorded
        # attempt: attempt-only evidence cannot choose among
        # them (picking the first could transfer one attempt's
        # patch data to another), so it falls through to the
        # unverified selection.
    if r["candidates"]:
        return max(r["candidates"],
                   key=lambda c: (c.get("attempt") or 0)), \
            "highest-attempt (UNVERIFIED)"
    return None, "NONE"


def _seg_key(si):
    return (0, si, "") if isinstance(si, int) else (1, 0, str(si))


seen = {}
dups = []
for r in rows:
    k = (r["exe"], str(r["seginfo"]), r["offset"])
    if k in seen:
        dups.append(k)
    seen[k] = r
if dups:
    raise SystemExit("duplicate spans in inventory: %s"
                     % ", ".join("%s:%s:0x%x" % d for d in dups[:10]))

out = []
for r in sorted(rows, key=lambda r: (r["exe"], _seg_key(r["seginfo"]),
                                     r["offset"])):
    w, basis = pick(r)
    rec = r.get("rec") or {}
    patch = (w or {}).get("patch") or ""
    dgroup = (w or {}).get("dgroup") or ""
    if basis.startswith("spike-record"):
        # The record describes this very candidate; its values may
        # fill fields the candidate leaves empty.
        patch = patch or rec.get("patch") or ""
        dgroup = dgroup or rec.get("dgroup") or ""
    if isinstance(patch, list):
        patch = ",".join(str(x) for x in patch)
    if isinstance(dgroup, list):
        dgroup = ",".join(str(x) for x in dgroup)
    note = (r.get("note") or r.get("notes") or "").replace("\n", " ")
    rep = CENSUS.get("%s:%s" % (r["exe"], r["seginfo"])) \
        if CENSUS_OK else None
    if rep:
        ovl = {o[0] for o in rep.get("overlaps", [])}
        if r["offset"] in ovl:
            note = (note + " " if note else "") + \
                "[census: span overlaps another row]"
    out.append({
        "exe": r["exe"], "seginfo": r["seginfo"],
        "offset": "0x%04x" % r["offset"],
        "size": r["size"] if r["size"] is not None else "",
        "kind": r["kind"], "name": r["name"],
        "flavour": r.get("flavour") or (w or {}).get("flavour") or "",
        "winning_source": (w or {}).get("file", "NONE"),
        "winner_basis": basis,
        "patch": patch, "dgroup": dgroup,
        "note": note})

if not out:
    raise SystemExit("empty inventory -- refusing to write manifest.csv")
_csv_path = os.path.join(BLD, "manifest.csv")
# Uniquely-named temp file: concurrent writers must not share
# a fixed ".tmp" name.
_fd, _tmp = tempfile.mkstemp(dir=BLD, prefix=".manifest-",
                             suffix=".tmp")
with os.fdopen(_fd, "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    wr.writeheader()
    wr.writerows(out)
os.replace(_tmp, _csv_path)
print("manifest.csv rows:", len(out))
none_ct = sum(1 for o in out if o["winning_source"] == "NONE"
              and o["kind"] == "function")
print("function rows without a source:", none_ct)
unv = sum(1 for o in out if "UNVERIFIED" in o["winner_basis"])
print("rows whose winner is an unverified highest-attempt pick:", unv)
