# Seg #28 (0x0ddc) structure map — offsets 0x10a–0x4f1 (Phase 27, Task C)

Investigation only — no matching attempted. Sources: `seg28.bin`
(= ORION.EXE file 0x103c0 + seg offset, verified byte-identical),
`s28_f10a_dis.txt`, `s28_f2fc_dis.txt`, `s28_f4f1_dis.txt`, a linear
objdump of the whole segment (all branch/call targets collected), and
a whole-ORION.EXE scan for far calls into segment 0x0ddc.

File offset ground truth = 0x103c0 + seg offset.

## Verdict up front

The region holds **two framed far functions** (0x10a, 0x2fc), **one
frameless near helper** (0x4c2), **three CS static words** in the
bytes between them (0x2f6–0x2fb, not padding), and the **start of a
third framed far function at 0x4f1**. The extra `5d cb` epilogues at
0x256 and 0x2f4 are **unreachable duplicate epilogues inside
f10a's byte range** — not function ends and not entry points. f2fc's
two epilogues (0x3bc, 0x4c0) are both real exits of one function.

## Function 1 — f10a: 0x10a–0x2f5 (492 bytes), file 0x104ca

- **Entry shape:** framed far. Prologue `55 8b ec 56 57 06 1e`
  (push bp; mov bp,sp; push si; push di; push es; push ds) — same
  shape as s28_fa at 0xa. 5 params, [bp+6]..[bp+0xe], same
  signature shape as s28_fa. This is the "bit-plane" sibling of
  s28_fa: it writes both VGA sequencer (0x3c4/0x3c5) and graphics
  (0x3ce) ports and ORs a plane-offset into the mask byte.
- **Real exit:** epilogue sequence at **0x1d6–0x1db**
  (`1f 07 5f 5e 5d cb`; the `5d cb` is at 0x1da). Reached by
  `je 0x1d6` at 0x1b8 from the row-end block at 0x1b6
  (pop di; dec bx; je exit).
- **Internal out-of-line blocks** (reached only by jumps from
  inside f10a; all loop or jump back — none is an entry point):
  - 0x1dc–0x212 — `>= 0xe8` glyph-translate block #1: entered by
    `jae 0x1dc` at 0x1a9; loops back to 0x1a6, exits to 0x182/0x1b6.
    Entry bytes `2c e8 56 1e be 0b 1f ...` (sub al,0xe8; push si;
    push ds; mov si,0x1f0b — a DGROUP font-table fetch).
  - 0x213–0x251 — dh<0 expanded-run block: entered by `jmp 0x213`
    at 0x17f and `jns 0x213` at 0x28a; ends `jmp 0x1b6` at 0x24f.
  - 0x258–0x2ed — second half of the expanded-run path: block at
    0x258 entered by `jae 0x258` at 0x242 (translate block #2,
    loops back to 0x23b); sub-block 0x28f entered by `jae 0x28f`
    at 0x23e (the `>= 0xe0` run escape); sub-block 0x2b2 entered
    by `jae 0x2b2` at 0x29b (translate block #3, `movsb` form);
    ends `jmp 0x1b6` at 0x2ed.
- **Dead epilogues (the 0x256 / 0x2f4 puzzle):** the full epilogue
  sequence `1f 07 5f 5e 5d cb` appears verbatim at **0x252–0x257**
  (`5d cb` at 0x256) and at **0x2f0–0x2f5** (`5d cb` at 0x2f4).
  Both copies sit immediately after an unconditional near
  `jmp 0x1b6` (at 0x24f and 0x2ed respectively). A complete
  branch/call-target census of the segment (every jmp/jcc/loop/
  call in the linear disassembly) contains **no target equal to
  0x252 or 0x2f0**, and the far-call scan (below) found no call
  to them either. They are unreachable duplicate epilogues —
  compiler-emitted return blocks that no flow enters. The same
  artifact recurs in f4f1 (a lone dead `5d cb` at 0x63e, right
  after `jmp 0x5a6` at 0x63b), so this is a systematic feature of
  this module's codegen, not a one-off.
- **End:** byte range ends at 0x2f5 (last byte of the second dead
  epilogue). What follows is data, not a function (next entry).

## CS statics — 0x2f6–0x2fb (6 bytes, three words), file 0x106b6

Not zero padding. These are CS-resident static words shared by
f2fc, the 0x4c2 helper, and f4f1:

- `cs:0x2f6` — written by f2fc at 0x374 (`mov cs:0x2f6,ax`, EMS
  address low word); inc'd at 0x4c5 and read at 0x4cd/0x4dc by the
  0x4c2 helper.
- `cs:0x2f8` — written by f2fc at 0x38e (`mov cs:0x2f8,dx`); read
  by the helper at 0x4d2/0x4e2.
- `cs:0x2fa` — written by f2fc at 0x30d (`mov cs:0x2fa,ax`, from
  the source header's first word); read at 0x3f5 (f2fc) and 0x533
  (f4f1) as the saved SI base (`mov bx,cs:0x2fa`).

## Function 2 — f2fc: 0x2fc–0x4c1 (454 bytes), file 0x106bc

- **Entry shape:** framed far, prologue `55 8b ec 56 57 06 1e`
  (identical to s28_fa/f10a). 4 params: [bp+6], [bp+8], [bp+0xa]
  (source segment), [bp+0xc]. EMS-aware wrapper: reads a header
  from the source segment via `int 67h` (AH=44h page map in/out),
  computes the cs:0x2f6/0x2f8/0x2fa statics, then forks on DI.
- **Fork:** at 0x3a2, `cmp di,0; je 0x3be`.
  - **DI != 0 path (fallthrough):** pushes [bp+0xa], [bp+8],
    [bp+6] and makes the segment's only TLINK-converted call —
    `0e e8 3d 01 90` at 0x3b0 (`push cs; call 0x4f1; nop`) — then
    `add sp,6` and **exit A: epilogue at 0x3b8–0x3bd**
    (`1f 07 5f 5e 5d cb`; `5d cb` at 0x3bc), reached by
    fallthrough, not by any branch.
  - **DI == 0 path (0x3be–0x4c1):** the full in-line blit body —
    an s28_fa-shaped RLE expander plus EMS page-boundary checks
    (`cmp si,0x7c00; jb; call 0x4c2` at 0x3fb/0x401). **Exit B:
    epilogue at 0x4bc–0x4c1** (`5d cb` at 0x4c0), reached by
    `je 0x4bc` at 0x44a and 0x4ad (the two row-end `dec bx`
    tests).
- **End:** 0x4c1. One function with two genuine exits — the two
  epilogues do NOT mark two functions.

## Near helper — 0x4c2–0x4f0 (47 bytes), file 0x10882

- **Entry shape:** frameless NEAR. Entry is a bare `push bx`
  (0x53) at 0x4c2 — no `push bp; mov bp,sp`, no register saves
  beyond BX. Body: EMS page-in for the next 16K page
  (`inc cs:0x2f6`, `int 67h` AH=44h twice), `sub si,0x4000`,
  restore AX from saved CX, `pop bx`, and a **near `ret` (0xc3)
  at 0x4f0** — not a `retf`.
- **Callers (near `call rel16` only):** at 0x401 (inside f2fc's
  DI==0 path) and at 0x53f (inside f4f1). No far call to 0x4c2
  exists anywhere in ORION.EXE. It is a private helper of this
  module, sharing the cs:0x2f6/0x2f8 statics with its callers.

## Function 3 (starts at region end) — f4f1: 0x4f1–0x6d9 (489 bytes), file 0x108b1

- **Entry shape:** framed far but MINIMAL — prologue is only
  `55 8b ec` (push bp; mov bp,sp). No si/di/es/ds pushes at all:
  the body immediately sets DS = DGROUP (0x1f0b) itself and never
  restores it, and its epilogue is a bare `5d cb`. Params
  [bp+6], [bp+8]; SI is additionally an implicit register input
  (the source pointer f2fc computed — f4f1 tests
  `cmp si,0x7c00` before ever setting SI). This is the f10a-shaped
  blit (both VGA ports, mask OR) adapted to the EMS layout.
- **Exits:** main epilogue `5d cb` at **0x5c6–0x5c7** (reached by
  `je 0x5c6` at 0x5a8); a dead `5d cb` fragment at 0x63e–0x63f
  (after `jmp 0x5a6` at 0x63b — same dead-epilogue artifact as
  f10a); final bytes 0x6d8–0x6d9 (`5d cb`) close the segment at
  its maxoff 0x6da.
- **Only caller:** f2fc's TLINK-converted `push cs; call` at
  0x3b0 (above). No far call to 0x0ddc:0x04f1 exists in ORION.EXE.

## Far-call evidence (whole ORION.EXE scan for `9a <off16> dc 0d`)

Exactly four far calls into segment 0x0ddc exist in ORION.EXE:

| Caller (file) | Caller (load / segment) | Target | Meaning |
|---|---|---|---|
| 0x10e7e | load 0xe87e, SegInfo #29 + 0x3ee | 0x0ddc:0x000a | s28_fa |
| 0x10e90 | load 0xe890, SegInfo #29 + 0x400 | 0x0ddc:0x010a | **f10a — real far entry** |
| 0x10ea2 | load 0xe8a2, SegInfo #29 + 0x412 | 0x0ddc:0x02fc | **f2fc — real far entry** |
| 0x130d5 | load 0x10ad5, SegInfo #29 + 0x2645 | 0x0ddc:0x02fc | **f2fc — second caller** |

- The first three calls sit in ONE SegInfo #29 caller function:
  it pushes 5 args and calls s28_fa if a local mode word is 0,
  else f10a (an if/else sibling dispatch — the two are mode
  variants of the same blit), then calls f2fc immediately after.
- **No far call anywhere targets 0x4c2, 0x4f1, 0x252, 0x2f0, or
  any other offset inside 0x10a–0x4f1.** Within the segment, the
  only calls are the two near calls to 0x4c2 and the one
  TLINK-converted push-cs call to 0x4f1.

## Boundary map (summary)

| Start | End (incl.) | Size | Entry shape | Exit(s) | Evidence |
|---|---|---|---|---|---|
| 0x10a | 0x2f5 | 492 | framed far, `55 8b ec 56 57 06 1e`, 5 params | real: 0x1d6–0x1db; dead copies at 0x252, 0x2f0 | far call from SegInfo #29 + 0x400; prologue scan |
| 0x2f6 | 0x2fb | 6 | — (CS statics 0x2f6/0x2f8/0x2fa) | — | cs: refs at 0x30d/0x374/0x38e/0x3f5/0x4c5–0x4e2/0x533 |
| 0x2fc | 0x4c1 | 454 | framed far, `55 8b ec 56 57 06 1e`, 4 params | A: 0x3b8–0x3bd (fallthrough); B: 0x4bc–0x4c1 (je ×2) | far calls from SegInfo #29 + 0x412 and + 0x2645 |
| 0x4c2 | 0x4f0 | 47 | frameless near, entry `push bx` only | near `ret` 0xc3 at 0x4f0 | near calls at 0x401, 0x53f; no far call |
| 0x4f1 | 0x6d9 | 489 | framed far, minimal `55 8b ec` only, 2 params + SI input | main 0x5c6; dead fragment 0x63e; final 0x6d8 | TLINK push-cs call at 0x3b0; no far call |

## Notes for future matching phases

- f10a and f4f1 are the same blit family as s28_fa (Phase 27
  Task B) with the dual-port mask-OR variant; f10a's byte range
  for a future match is the full 492 bytes including its two
  dead epilogues — a transcription must reproduce them in place
  (they fall out of an exact layout transcription automatically).
- f2fc is a wrapper + fallback body in one function; its match
  must reproduce the TLINK `push cs; call 0x4f1; nop` via `db`
  (f315/fc11 pattern) and the cs:0x2f6/0x2f8/0x2fa statics.
- The 0x4c2 helper is near-called, so a standalone `match.py`
  extraction (which expects a far PUBDEF) does not fit it
  directly; it likely needs the multi-function probe pattern
  (cf. f1e3, Phase 13) together with one of its callers.
