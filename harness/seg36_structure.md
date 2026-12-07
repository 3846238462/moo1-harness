# SegInfo #36 (seg 0x1b21) — structure map

Segment: paragraph 0x1b21, file base 0x1d810 in ORION.EXE, maxoff 0x86a,
minoff 0x4. Whole segment saved as `seg36.bin`. Census date: Phase 61
(2026-11-29). Census method: prologue scan (`55 8b ec`), TLINK scan
(`0e e8` push-cs calls), near-call scan, EXE-wide far-call census,
jump-target analysis of the f4 span.

## Layout

| Range | Content |
|---|---|
| 0x000–0x003 | Tail fragment of the predecessor segment's last function: bytes `5f 5e 5d cb` (pop di / pop si / pop bp / retf) showing through the segment overlap (minoff = 0x4). Not this segment's surface. |
| 0x004–0x3a1 | **s36_f4** — ONE framed far function, 926 bytes. See below. |
| 0x3a2–0x7b1 | **s36_f3a2** — ONE framed far function, 1040 bytes. Called only via TLINK from s36_f4 (3 sites). ✅ MATCHED Phase 62 (`attempt2_s36_f3a2.c`, attempt 2, plain C, 35 `--patch` targets, no DGROUP), file offset 0x1dbb2. |
| 0x7b2–0x869 | **s36_f7b2** — ONE framed far function, 184 bytes, ends at segment end (maxoff 0x86a) with `… eb 00 5f 5e 8b e5 5d cb`. Called only via TLINK from s36_f4 (10 sites). Single epilogue at 0x864, all jump targets internal, no out-of-line tail block. ✅ MATCHED Phase 63 (`attempt2_s36_f7b2.c`, attempt 2, plain C; `--patch 0468:00a7,0000:02c8` ×3 alternating, `--dgroup 9ae6,9ae6,9ae6`), file offset 0x1dfc2. Shape: best-fit scan — for i in [0,0x300) step 3, sum of squared differences (via 0468:00a7 table fetches from DGROUP 0x9ae6 + 0000:02c8) of the 3 params against table triples; returns i/3 of the minimum. i → SI, best → DI (register-tipped; attempt 1 put bestval in DI instead), bestval/va/vb/vc/vsum at [bp-2/-4/-6/-8/-0xa]. |

## Final accounting (Phase 63) — SegInfo #36 COMPLETE

| Range | Bytes | Status |
|---|---|---|
| 0x000–0x003 | 4 | Predecessor tail fragment (overlap) — not surface |
| 0x004–0x3a1 | 926 | s36_f4 ✅ Phase 61 |
| 0x3a2–0x7b1 | 1040 | s36_f3a2 ✅ Phase 62 |
| 0x7b2–0x869 | 184 | s36_f7b2 ✅ Phase 63 |
| **Total** | **2154 = 0x86a = maxoff** | **All live surface matched** |

Only three `55 8b ec` prologues exist in the whole segment (0x4, 0x3a2,
0x7b2). No other entries were found anywhere in the segment.

## s36_f4 span census (0x4–0x3a1)

- **Single entry.** The span has one prologue (0x4) and one epilogue
  (`5f 5e 8b e5 5d cb` at 0x39c–0x3a1). Every internal jump target lies
  inside the span; the early `jmp 0x39c` at 0x15 is the `return 0` exit,
  and the backward `jmp 0x14b` at 0x37e is a goto-style loop-back into
  the function's own body. No frameless entries, no CS statics, no data
  tables in the span.
- **Far callers:** 3 in the load image, all to 0x1b21:0x0004 (EXE file
  offsets 0x15cf0, 0x165eb, 0x16605). No far call, near call, or TLINK
  call from anywhere targets the span interior.
- **Calls out:** 15 plain far calls (0468:00e6 ×2, 061a:1565, 061a:1590,
  04e5:0954, 09e1:0070 ×2, 088b:00f3, 0db1:0077 ×2, 0db1:0234,
  0db1:0277, 135e:228f, 135e:7b39, 135e:7be5) and 13 TLINK-converted
  same-segment calls, all with the nop BEFORE push cs
  (`90 0e e8 disp`): 10 to s36_f7b2 (sites 0x3c, 0x59, 0x70, 0x87, 0x9e,
  0xb5, 0xcc, 0xe3, 0xfa, 0x111) and 3 to s36_f3a2 (sites 0x221, 0x2d2,
  0x33c).
- **Shape:** compiler C (not hand asm): 1 int param (cached in DI),
  frame 0x26 — 13 int locals + one char[10] array; SI holds the two
  for-loop counters. DGROUP globals accessed: 0x9b60, 0x9b6a (a near
  pointer chased via BX), 0x9b04, 0x9b02, 0x235c, 0x9b0a, 0x2e96.
- Semantics sketch: validates the param, builds a 5-byte table from a
  helper (f7b2) plus nine more helper-derived values, snapshots and
  clears a DGROUP state block, then loops over a linked record
  (DGROUP 0x9b6a + 0x5f6 is the next-record pointer): per record it
  calls the 0x4e5 initializer, reloads state, fills two 16-entry
  tables via 0468:00e6, and draws via f3a2 — once with the record's
  first field set, or up to 9 times with successive 0x46-strided
  field sets when field [0x10] < 3, else once with the second field
  set. Restores 0x235c on exit.
