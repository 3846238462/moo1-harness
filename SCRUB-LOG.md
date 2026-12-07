# Scrub log — tranche-1 release preparation

The scrub was performed on **copies** inside this staging tree only. The
private working-tree originals were not modified: `SPIKE-NOTES.md`
(md5 `12f4cbc2df7a469ebb58bfe7d01f4888` before and after) and
`harness/README.md` (md5 `4303873a0d59a3bbff1ed91e9aaa1e49` before and
after) are byte-identical to their pre-scrub state.

Hashes below are MD5 of the actual removed byte string (parsed from its
hex form), computed at scrub time. Every removed string was grep-verified
absent from the whole staging tree afterwards.

## S1 — full-function byte strings in `docs/SPIKE-NOTES.md` (copy of `SPIKE-NOTES.md`)

Each backtick-quoted byte string was replaced in place with a
`[N bytes, md5 …]` reference; the surrounding prose is unchanged.

| Original line | Size | MD5 of removed bytes |
|---|---|---|
| 169 (dist_maxabs candidate v1) | 53 bytes | `8bf2eacbcd2cc7553dd2b760bfee461b` |
| 170 (dist_maxabs candidate v2) | 39 bytes | `f24471b375985671afa6d28478bd854d` |
| 171 (dist_maxabs candidate v3) | 53 bytes | `df0480a1a23bf6303e9f70480f53cd24` |
| 207 (dist_fast compiled bytes) | 75 bytes | `8211f97c2ceae73a52216dd9cabadbaa` |

Prologue/epilogue fragments of ≤ ~20 bytes elsewhere in the journal were
left in place, per the audit.

## S2 — candidate-C code fences in `docs/SPIKE-NOTES.md`

Two code fences containing reconstructed-source fragments were removed
entirely and replaced with a one-line bracketed note
(`[Reconstructed-source fragment (<name>) removed for the release.]`):

| Fence | Fence size (chars) | MD5 of removed fence text |
|---|---|---|
| `dist_fast` | 299 | `8696a430f0de62371d9baa7cf267c4c2` |
| `wrap_dist` | 354 | `54b72c15615c992200102550a2bbdab2` |

The toolchain smoke-test fence (`helper`/`main`, returning 42) was kept —
it is the project's own test program, not game source.

## S3 — Borland startup byte quotations in `docs/SPIKE-NOTES.md`

The two ~49-byte Borland C0M startup quotations (original lines 56 and
130) were trimmed to their first 16 byte tokens, followed by an ellipsis;
the surrounding analysis prose is unchanged.

| Original line | Removed tail | MD5 of removed tail bytes |
|---|---|---|
| 56 | 32 tokens | `f6ecc56339b61fc84c19224e45dc56f4` |
| 130 | 33 tokens | `907522def43c13a8af73889fa34e652f` |

## S4 — `harness/README.md` (staged copy)

The audit described one 53-byte compiled-candidate string in this file
(the same string as SPIKE-NOTES line 169). In the current working file
that string is present only as a 21-byte prefix followed by an ellipsis
(line 54) — the full 53-byte string does not occur in the file. The
21-byte prefix quotation was replaced with the full string's reference:
`[53 bytes, md5 8bf2eacbcd2cc7553dd2b760bfee461b]`.

## F1 — complete tiny functions in `harness/seg17_structure.md`

Post-review additions (December 7, 2026, after the round-9 double
CLEAR, under Nova's delegated publication decision): the completion
sweep flagged two *complete* tiny functions quoted as contiguous hex
dumps from harness output. Each was replaced in place with a
`[N bytes, md5 …]` reference; the surrounding prose is unchanged.
MD5s are of the actual removed byte strings, parsed from their hex
form, computed at scrub time, and grep-verified absent from the whole
staging tree afterwards.

| Function | Size | MD5 of removed bytes |
|---|---|---|
| s17_f0915 (Phase 166 matches) | 14 bytes | `e372ed0805f7069fae818166a9493f6e` |
| s17_f1012 (Phase 166 matches) | 21 bytes | `975ffb68e07107601224c4825481cbe1` |

## F2 — switch jump table bytes in `harness/seg29_89c_structure.md`

The 32-token spaced-hex quotation of s29_f89c's CS-resident switch
jump tables (segment offsets 0x1937–0x1956) was replaced with a
`[32 bytes, md5 …]` reference; the table of case targets (in-segment
offsets — structural metadata) and the surrounding analysis are
unchanged. MD5 of the removed byte string:
`d3fef4652a9465c91956bc2faee8c80c`, grep-verified absent afterwards.

## F3 — lookup-table value column in `harness/seg34_structure.md`

The 26-value list giving the value column of the 104-byte embedded
lookup table (segment offsets 0x006–0x06d; records
`{0x00, value, key_lo, 0x00}`, keys 0xa0–0xb9) was replaced with a
`[26 bytes, md5 …]` reference; the record shape, key range, and
surrounding analysis are unchanged. MD5 of the removed value bytes,
in key order: `835ec46b7060d91bdce3765671cf93ba`, grep-verified
absent afterwards.

## Inventory snapshots (frozen copies)

The seven files under `build/` listed below are frozen snapshots as of
**December 7, 2026**, copied byte-exact from the working tree (MD5
verified against the sources at copy time):

`manifest.csv`, `manifest_raw.json`, `census.json`, `seginfo.json`,
`dgroup-orion.json`, `dgroup-starmap.json`, `census-report.md`.
