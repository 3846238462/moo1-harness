# Seg #24 (0x0c87) structure map — offsets 0x0–0x418 (Phase 30)

Investigation of the last unmatched region of SegInfo #24 (seg 0x0c87,
file base 0xee70, segment span 1,192 bytes / 0x4a8). Sources:
`seg24.bin` (= ORION.EXE file 0xee70 + seg offset, verified
byte-identical), a linear objdump of the whole segment,
`s24_f16_dis.txt`, and a whole-ORION.EXE scan for far calls into
segment 0x0c87. File offset ground truth = 0xee70 + seg offset.

Already matched before this phase (Phases 26–27): f1 (0x1, 21 bytes),
f419 (0x419, 41), f442 (0x442, 91), f49d (0x49d, 11).

## Verdict up front

The region 0x16–0x418 is **ONE genuine framed far function** —
`s24_f16`, 1,027 bytes — not a cluster of hidden functions. It has
exactly one prologue, exactly one epilogue, no embedded data, and no
internal entry point. The single byte at seg offset 0x0 is a lone
`retf` (`cb`): not a function, not data anyone reads — an orphan
return byte (segment-alignment filler / null far entry) that nothing
calls, near or far.

## The byte at 0x0 — `cb` (file 0xee70)

- Byte value `0xcb` = `retf`. It sits alone before f1's prologue at
  0x1.
- **No far call anywhere in ORION.EXE targets 0x0c87:0x0000** (whole-
  EXE scan for `9a <off16> 87 0c`, below). No near call, branch, or
  TLINK push-cs call inside the segment targets 0x0 either (the
  branch/call-target census of the linear disassembly contains no
  0x0).
- It is therefore not an entry point. Read as code it is a complete
  do-nothing far return; most plausibly it is the segment's leading
  filler byte (the linker placed the first real function at offset
  1) whose value happens to be `cb`, or a deliberate one-byte null
  far routine. Either way it is **not matchable surface**: there is
  no frame, no caller, and no source shape to reconstruct. It stays
  as the segment's 1-byte prefix, outside every function.

## Function — s24_f16: 0x16–0x418 (1,027 bytes), file 0xee86

- **Entry shape:** framed far. Prologue `55 8b ec 81 ec 86 01 56 57`
  (push bp; mov bp,sp; sub sp,0x186; push si; push di). **No
  parameters** — the body never touches `[bp+6]` or above; all
  `[bp+x]` references are locals. Returns int (early `return 0`).
- **Frame (390 bytes of locals):** a `long` at [bp-4] (words
  [bp-4]/[bp-2]), an int `v` at [bp-6], an int counter `i` at
  [bp-8], and three char buffers: 350 bytes at [bp-0x166], 16 bytes
  at [bp-0x176], 16 bytes at [bp-0x186].
- **Exit:** the single epilogue at **0x413–0x418**
  (`5f 5e 8b e5 5d cb`; the `5d cb` is at 0x417). Reached by the
  early-exit `jmp 0x413` at 0x28 (the `if (g24d2 == 1) return 0;`
  guard, same DGROUP flag word 0x24d2 that f1 tests and f49d sets)
  and by fallthrough after the final call at 0x40e.
- **Prologue/epilogue census of the region:** exactly one
  `55 8b ec` (at 0x16) and exactly one `5d cb` (at 0x417) in
  0x16–0x418; no `5f 5e 5d cb`, no `5e 5f 5d cb`, no bare `c3`, and
  no other `cb` except the epilogue's own at 0x418. There are no
  dead duplicate epilogues here (contrast seg #28's f10a/f4f1) —
  nothing to reproduce in place.
- **Branch/call-target census** (every jmp/jcc/loop/call target in
  the linear disassembly of the region): 0x4b, 0x8b, 0x9f, 0xce,
  0xe8 (the string-loop body/test), 0x1d8/0x1ee, 0x2eb/0x30f,
  0x351/0x375 (the three for-loop heads/tests), and 0x413 (the
  epilogue). Every target is an internal flow point of the one
  function; **no target is a secondary entry**. The linear sweep
  never desyncs across all 1,027 bytes — the region is pure code
  with no embedded data or jump tables.
- **What it does (semantics):** a file-writing setup routine. It
  builds three file-name strings in its buffers (strcpy-shaped far
  calls to 0x0000:0x3009, strcat-shaped calls to 0x0000:0x2fa1, a
  name-mangling call 0x0000:0x2673, existence test 0x042f:0x0008 in
  a while loop), opens a file (call 0x0000:0x21ab, result kept in
  SI), then writes a long series of fixed words/longs through one
  4-arg writer (0x0000:0x2478 — (&value, size 2 or 4, 1, fp)
  shape), interleaved with two same-segment helpers: a 4-iteration
  loop calling f419(j, buf350) and a 200-iteration loop calling
  f442(j, buf350), each followed by a 0xc0- or 0x140-byte writer
  call. It closes with calls to 0x0000:0x1eee (fp), 0x1288:0x03b6
  and 0x0db1:0x001e.
- **Far calls (42 `9a` sites, code order):** 0x0db1:0x000c,
  0x1288:0x039e, then the string-loop group (0x3009 ×3, 0x2673 ×2,
  0x2fa1 ×3, 0x042f:0x0008, 0x21ab), 27 writer calls to
  0x0000:0x2478, and the tail trio 0x0000:0x1eee, 0x1288:0x03b6,
  0x0db1:0x001e. (Byte-pattern hits with segment 0x50fe are false
  positives inside `lea`/`push` displacements, not calls.)
- **TLINK-converted calls (2):** at 0x2f1 and 0x357 the pattern is
  `90 0e e8 <disp> 59 59` — nop BEFORE `push cs` (the fc11
  placement), near call, then `pop cx; pop cx` arg cleanup.
  Displacements (relative to the byte after the call, i.e.
  site+5): 0x419 − 0x2f6 = 0x123 → f419; 0x442 − 0x35c = 0xe6 →
  f442. Both callees are this segment's matched Phase 26
  functions, called as (j, buf350).
- **DGROUP references (6, code order):** `cmp word [0x24d2],1` at
  0x1f (the flag word), then five `mov ax,<addr>` string-address
  loads at 0x3a (0x24d4), 0x54 (0x24e1), 0x9f (0x24e3), 0xc0
  (0x24dc), 0xe8 (0x24ea). No other DGROUP forms occur (the `a1`
  byte hits are inside far-call operands).

## Far-call evidence (whole ORION.EXE scan for `9a <off16> 87 0c`)

Exactly five far calls into segment 0x0c87 exist in ORION.EXE:

| Caller (file) | Target | Meaning |
|---|---|---|
| 0x5b4c | 0x0c87:0x049d | s24_f49d (Phase 27) |
| 0x15c50 | 0x0c87:0x0001 | s24_f1 |
| 0x15c65 | 0x0c87:0x0016 | **s24_f16 — real far entry** |
| 0x16569 | 0x0c87:0x0001 | s24_f1 (second caller) |
| 0x16579 | 0x0c87:0x0016 | **s24_f16 — second caller** |

No far call targets 0x0000, or any offset inside 0x16–0x418 other
than 0x16 itself. The two f16 callers pair it with an f1 call
immediately nearby — the same caller pattern as f1/f49d's flag
protocol (f1 tests the 0x24d2 flag f49d sets; f16 returns 0 early
when the flag is set).

## Boundary map (summary)

| Start | End (incl.) | Size | Entry shape | Exit(s) | Evidence |
|---|---|---|---|---|---|
| 0x0 | 0x0 | 1 | — (lone `retf` byte) | — | no far/near/TLINK call or branch targets it |
| 0x16 | 0x418 | 1,027 | framed far, `55 8b ec 81 ec 86 01 56 57`, 0 params, 390-byte frame | single epilogue 0x413–0x418 (early `jmp` + fallthrough) | far calls from file 0x15c65 and 0x16579; single prologue/epilogue census; all branch targets internal |

## Matching outcome (Phase 30)

`s24_f16` ✅ **EXACT MATCH, attempt 2** — winning source
`attempt2_s24_f16.c`, plain-C reconstruction (the two TLINK calls
to f419/f442 spelled via asm blocks, fc11 pattern), options
`--patch` with the 42 far-call targets in code order (0db1:000c,
1288:039e, 0000:3009 ×3, 0000:2673 ×2, 0000:2fa1 ×3, 042f:0008,
0000:21ab, 0000:2478 ×27, 0000:1eee, 1288:03b6, 0db1:001e) and
`--dgroup 24d2,24d4,24e1,24e3,24dc,24ea`. Verified by a fresh
`match.py` run (exit 0, EXACT MATCH at file offset 0xee86) AND by
`cmp` of the patched compiled bytes against `s24_f16_orig.bin` —
identical, all 1,027 bytes. Attempt 1 (same source, buffers/scalars
declared in the wrong order) compiled 1,018 bytes: the frame
layout rule learned is that BCC allocates non-array locals first
in declaration order (first declared closest to bp), then arrays
in declaration order — declaring `lng, v, i` then
`bufC[350], bufB[16], bufA[16]` reproduces the original frame
exactly.

**SegInfo #24 is now fully accounted for:** f1 (21), s24_f16
(1,027), f419 (41), f442 (91), f49d (11) all matched — 1,191 of
1,192 bytes — plus the lone orphan `retf` byte at 0x0, which is
not a function and has no caller.
