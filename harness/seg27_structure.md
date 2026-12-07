# Seg #27 (0x0db1) structure map — full segment 0x0–0x2b9 (Phase 31)

Investigation of SegInfo #27 (seg 0x0db1, file base 0x10110, span
0x2ba = 698 bytes, ORION.EXE). Sources: `seg27.bin` (= ORION.EXE
file 0x10110 + seg offset, verified byte-identical to the EXE slice;
the duplicate extract `seg27_0db1.bin` is identical), a linear objdump
of the whole segment, the far-call census supplied with the phase
brief (whole-EXE scan for far calls into 0x0db1), and the internal
branch/call-target census from the linear disassembly.

File offset ground truth = 0x10110 + seg offset.

## Verdict up front

The segment is **pure code, no data**: a linear objdump sweep from
0x0 never desyncs across all 698 bytes and the last byte (0x2b9) is
the final `retf` of the last function — there is no tail data block.
It holds **one framed far function** (fe99 at 0x99, already matched
in Phase 24) and **ten frameless far functions**, all ending in a
bare `retf` (`cb`) with no `push bp; mov bp,sp` anywhere except
fe99's prologue at 0x99 (the segment's only `55 8b ec`). The
frameless functions save registers ad hoc (`push ds/es/si/di` in
various orders) or nothing at all. This is a VGA page/display-memory
module: DGROUP 0x235e is the current-page index, DGROUP 0x235c the
computed page segment (0xa000 + (page << 10)), and the tail is a
family of near-identical 0x3e80-byte (16,000-byte) planar copies
between the display page and the off-screen pages at 0xa800/0xac00.

## The head fragment — 0x0–0x0b (12 bytes), file 0x10110

Bytes: `50 9a 4e 07 88 12 59 59 5e 5d cb 00`.

- 0x0–0x0a decodes cleanly as a frameless far **tail fragment**:
  `push ax; lcall 0x1288:0x074e; pop cx; pop cx; pop si; pop bp;
  retf` — it pops SI and BP it never pushed and discards two stack
  words, so it cannot be a standalone entry: it is the closing
  sequence of a function whose head lies outside this segment's
  byte range (a split/overlaid entry, or the linker placed only
  the tail here). **No far call anywhere targets 0x0db1:0x0000**
  (census), and no internal branch/call targets 0x0 either.
- 0x0b is a lone `00` byte — alignment padding before f0c at 0x0c.
- Not matchable surface: no entry, no frame, no caller. Recorded
  as an orphan tail fragment + 1 pad byte (12 bytes unaccounted
  by any function, same status as seg #24's orphan `retf`).

## Function entries (far-call census + internal evidence)

Far calls into 0x0db1 in the whole EXE (per brief): 0x0c (×4),
0x1e (×14), 0x34 (×1), 0x43 (×6), 0x77 (×7), 0x99 (fe99),
0x234 (×1), 0x277 (×1). Internal near calls (all TLINK-style
`push cs; call rel16; nop` unless noted): f43 → f1e (plain near
call at 0x6f, no push-cs), f77 → fe99 (0x86) and f77 → f15f (0x90).
No other internal calls exist; every other call in the segment is
a far `lcall` out (mostly to seg 0x1288).

### s27_f0c: 0x0c–0x1d (18 bytes), file 0x1011c — MATCHED Phase 31
- **Entry shape:** frameless far, no pushes at all. Body only.
- **Body:** `ax = [0x235e]; ah = al; al = 0; ax <<= 2; ax +=
  0xa000; [0x235c] = ax; retf` — recompute the current page
  segment from the page index and store it to DGROUP 0x235c.
- **Exit:** single `retf` at 0x1d. Evidence: 4 far callers.

### s27_f1e: 0x1e–0x33 (22 bytes), file 0x1012e — MATCHED Phase 31
- **Entry shape:** frameless far, no pushes.
- **Body:** `ax = 1 - [0x235e]` (the other page), same
  shift/add/store sequence as f0c → sets 0x235c to the OTHER
  page's segment. **Exit:** `retf` at 0x33.
- Evidence: 14 far callers (the most-called function in the
  segment) + the internal near call from f43 at 0x6f.

### s27_f34: 0x34–0x42 (15 bytes), file 0x10144 — MATCHED Phase 31
- **Entry shape:** frameless far, no pushes.
- **Body:** `ax = [0x235c]; if (ax == 0xa000) return 0; return 1;`
  — TWO `retf` exits: at 0x3f (return 1, reached by fallthrough
  after `mov ax,1`) and at 0x42 (return 0, reached by `je 0x40`
  at 0x3a; body `sub ax,ax`). Evidence: 1 far caller.

### s27_f43: 0x43–0x76 (52 bytes), file 0x10153
- **Entry shape:** frameless far; saves `push es; push ds; push
  si; push di` (06 1e 56 57).
- **Body:** flips the page: `[0x235e] = 1 - [0x235e]`, computes
  `bx = newpage << 6` and programs the CRTC start-address-high
  register (port 0x3d4 idx 0x0c, value = bl), far-calls
  0x0405:0x00fb, then near-calls f1e (0x1e) to refresh 0x235c,
  pops in reverse (di, si, ds, es), `retf` at 0x76.
- Evidence: 6 far callers; internal near call at 0x6f
  (`e8 ac ff`, disp −0x54 → 0x1e).

### s27_f77: 0x77–0x98 (34 bytes), file 0x10187
- **Entry shape:** frameless far; saves `push ds; push es; push
  si; push di` (1e 06 56 57).
- **Body:** dispatcher — far-calls 0x1288:0x010c; if AX == 0,
  TLINK-calls f15f (0x15f), else TLINK-calls fe99 (0x99); pops,
  `retf` at 0x98. Both TLINK calls carry the trailing `nop`
  (at 0x89 and 0x93). Evidence: 7 far callers.

### fe99: 0x99–0x15e (198 bytes), file 0x101a9 — ALREADY MATCHED (Phase 24)
- The segment's only framed far function (`55 8b ec`, sub sp,0xa).
  Winning source `harness/attempt3_fe99.c` (14 --patch targets
  into seg 0x1288, --dgroup 235e). Not redone this phase.

### s27_f15f: 0x15f–0x1ad (79 bytes), file 0x1026f
- **Entry shape:** frameless far; saves `push ds; push es; push
  si; push di` (1e 06 56 57). No far caller — reached only by
  f77's TLINK call at 0x90.
- **Body:** far-calls 0x1288:0x039e, computes the current page
  segment inline (same idiom as f0c), DS = page, ES = the other
  page (`0xa400 - ax + 0xa000`), VGA sequencer/graphics setup
  (0x3c4/2 = 0x0f, 0x3ce/8, 0x3cf = 0), `rep movsb` 0x3e80 bytes,
  port reset 0xff, far-calls 0x1288:0x03b6, pops, `retf` 0x1ad.
  The larger sibling of the four 67-byte copies below (extra
  calls + computed ES).

### The four 67-byte copy siblings (frameless far, same skeleton)
Common skeleton: saves `1e 06 56 57`; `ax = 1 - [0x235e]`, page
segment = 0xa000 + (ax << 10) style shift pair; DS/ES assigned
from {page, fixed}; SI = DI = 0; same VGA port setup; `rep movsb`
0x3e80; port 0xff; pops `5f 5e 07 1f`; `retf`. They differ ONLY in
which side gets the computed page segment and the fixed segment:

| Start | End | Fixed seg | DS | ES | Far callers |
|---|---|---|---|---|---|
| 0x1ae (s27_f1ae) | 0x1f0 | 0xa800 | other-page | 0xa800 | none (internal only / none found) |
| 0x1f1 (s27_f1f1) | 0x233 | 0xa800 | 0xa800 | other-page | none found |
| 0x234 (s27_f234) | 0x276 | 0xac00 | cur-page | 0xac00 | ×1 |
| 0x277 (s27_f277) | 0x2b9 | 0xac00 | 0xac00 | cur-page | ×1 |

(f1ae/f1f1 use `1 - [0x235e]` for the computed side; f234 uses the
current page `[0x235e]` directly for DS, f277 for ES.) Ends: each
ends exactly where the next begins; f277's `retf` at 0x2b9 is the
segment's last byte (maxoff 0x2ba). No data follows.

## Epilogue/exit census
`cb` (retf) at: 0x0a (head fragment), 0x1d, 0x33, 0x3f, 0x42
(f34's two exits), 0x76, 0x98, 0x15e (fe99's `5d cb`), 0x1ad,
0x1f0, 0x233, 0x276, 0x2b9. No `c3` (near ret) and no `5d cb`
anywhere except fe99's epilogue. Every `cb` is accounted for as
a function exit above — no hidden entries, no dead epilogues
(contrast seg #28).

## Boundary map (summary)

| Start | End (incl.) | Size | Entry shape | Exit(s) | Evidence |
|---|---|---|---|---|---|
| 0x0 | 0x0a | 11 | frameless tail fragment (pops si/bp it never pushed) | retf 0x0a | no caller, near or far |
| 0x0b | 0x0b | 1 | — (00 pad byte) | — | — |
| 0x0c | 0x1d | 18 | frameless far, no saves | retf 0x1d | far ×4 |
| 0x1e | 0x33 | 22 | frameless far, no saves | retf 0x33 | far ×14; near call f43+0x6f |
| 0x34 | 0x42 | 15 | frameless far, no saves | retf 0x3f, 0x42 | far ×1 |
| 0x43 | 0x76 | 52 | frameless far, push es/ds/si/di | retf 0x76 | far ×6 |
| 0x77 | 0x98 | 34 | frameless far, push ds/es/si/di | retf 0x98 | far ×7 |
| 0x99 | 0x15e | 198 | framed far `55 8b ec`, sub sp,0xa | 5d cb 0x15d | fe99, matched Phase 24 |
| 0x15f | 0x1ad | 79 | frameless far, push ds/es/si/di | retf 0x1ad | TLINK call f77+0x90 only |
| 0x1ae | 0x1f0 | 67 | frameless far, push ds/es/si/di | retf 0x1f0 | no far caller found |
| 0x1f1 | 0x233 | 67 | frameless far, push ds/es/si/di | retf 0x233 | no far caller found |
| 0x234 | 0x276 | 67 | frameless far, push ds/es/si/di | retf 0x276 | far ×1 |
| 0x277 | 0x2b9 | 67 | frameless far, push ds/es/si/di | retf 0x2b9 | far ×1 |

Total accounted: 11 + 1 + 18 + 22 + 15 + 52 + 34 + 198 + 79 +
67×4 = 698 bytes = the whole segment. **No data anywhere.**

## Relation to the parked seg #25 frameless trio
Different shape, and the difference matters: seg #27's frameless
functions are **far-called from all over the EXE** (real far
entries with known callers) and their bodies are plain
register/DGROUP code with no bp frame references — so a
transcription compiled as a C function and frame-patched (drop
`55 8b ec`, `5d cb` → `cb`) reproduces them exactly (proven this
phase for f0c/f1e/f34). The parked seg #25 trio has no far callers
at all and a DS-juggling shape; nothing learned here un-parks it.

## Matching outcome (Phase 31)
- `s27_f0c` ✅ probe-MATCH (18 bytes, file 0x1011c)
- `s27_f1e` ✅ probe-MATCH (22 bytes, file 0x1012e)
- `s27_f34` ✅ probe-MATCH (15 bytes, file 0x10144)
All three via `probe_s27_head.c` / `probe_s27_head.py` (one
compile, frame patch per function, DGROUP fixups patched in code
order). Remaining unmatched in seg #27: f43 (52), f77 (34),
f15f (79), f1ae/f1f1/f234/f277 (67 each) — all frameless far,
all expected to yield to the same probe pattern (f43/f77/f15f
additionally need their near/TLINK call displacements spelled
as `db`, per the f2fc/f4f1 precedents); the 0x0 tail fragment
is not matchable surface.
