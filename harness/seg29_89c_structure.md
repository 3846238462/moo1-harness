# Seg #29 (0x0e49) structure map — the 0x89c–0x1956 prologue-scan slice (Phase 40)

Investigation of the 4,283-byte slice of SegInfo #29 (seg 0x0e49,
file base 0x10a90) that the prologue scan could not split: one
`55 8b ec` at 0x89c, no other until 0x1957, and a last byte (0x1956)
that is not a `retf`. Sources: `seg29.bin` (= ORION.EXE file
0x10a90 + seg offset, verified byte-identical over the whole slice),
a linear objdump of the slice (`s29_f89c_dis.txt`, 1,707
instructions), a whole-ORION.EXE scan for far calls into segment
0x0e49, and a TLINK push-cs scan over the whole load image.

File offset ground truth = 0x10a90 + seg offset.

## Verdict up front

The slice is **ONE genuine framed far function** — `s29_f89c`,
4,251 bytes (0x89c–0x1936) — followed by **32 bytes of CS-resident
switch jump tables** (0x1937–0x1956) that belong to it. There are
no hidden functions, no frameless entries, no embedded strings,
and no dead epilogues. The prologue scan failed only because the
function is enormous and its four `switch` tables sit AFTER its
epilogue, so the slice's last byte is table data (`0x0b`, the high
byte of the last table entry 0x0ba2), not code.

This is the largest function in the project so far — 4× the
previous record (s24_f16, 1,027 bytes). Per the Phase 27/30
precedent (f16 was mapped in one phase and matched in its own
later phase), **no matching was attempted in Phase 40**; the map,
original bytes, and disassembly are filed so a dedicated matching
phase can take it on. See "Notes for the matching phase" below.

## Function — s29_f89c: 0x89c–0x1936 (4,251 bytes), file 0x1132c

- **Entry shape:** framed far. Prologue `55 8b ec 83 ec 4e 56 57`
  (push bp; mov bp,sp; sub sp,0x4e; push si; push di). **11
  parameters**, [bp+0x06] through [bp+0x1a] (every word slot in
  that range is referenced). **78 bytes of locals** ([bp-0x02]
  through [bp-0x4e]); the head copies all 11 params into a local
  array at [bp-0x14]..[bp-0x06]-ish slots and seeds four small
  arrays (values 1,2,3,4 at [bp-0x1c].. and a 0x2710/0 pair).
  Param [bp+0x18] is cached in SI at entry (`mov si,[bp+0x18]` —
  the same slot s29_f81b passes as its 11-arg TLINK call's target
  function's corresponding input).
- **Exit:** the single epilogue at **0x1931–0x1936**
  (`5f 5e 8b e5 5d cb`). Reached by fallthrough
  after the final far call's `add sp,0x2e` cleanup at 0x192e and
  by unconditional `jmp 0x1931` from at least 0xa01, 0xd5e, and
  0x184d (early-exit paths).
- **Prologue/epilogue census of the slice:** exactly one
  `55 8b ec` (0x89c) and exactly one `5d cb` (0x1935) in
  0x89c–0x1956. The only other `cb` byte in the slice is the
  epilogue's own at 0x1936. The only `c3` byte (at 0xe55) is the
  displacement byte of `e9 c3 00` (`jmp 0xf1a`) at 0xe54 — not a
  near return. **No dead/duplicate epilogues** (contrast seg #28's
  f10a/f4f1 artifact — this module does not produce them here).
- **Linear disassembly never desyncs:** all 1,707 instructions
  from 0x89c tile contiguously to exactly 0x1937, where code
  stops. Every direct branch/call target (107 distinct) lies
  inside [0x89c, 0x1937) and lands on an instruction boundary;
  none is a secondary entry. (Four apparent "targets" of
  0x1937/0x193f/0x1947/0x194f in a naive scan are the `jmp
  *cs:table[bx]` base addresses, not branch targets.)
- **No embedded data inside the code range:** no printable
  strings (the only ≥4-char ASCII runs are the repeated
  `4a 23 2b 46` / `4e 23 3b 46` byte patterns of the
  `mov ax,[0x234e]` / `cmp ax,[0x234a]` instruction pairs), no
  tables, no padding gaps.
- **Calls out (75 far `9a` sites, no near/TLINK calls inside):**
  - `0468:00a7` ×1 (at 0x8ae, the entry call, 2 args)
  - `0b9f:0410` (seg #22 `swap`) ×6 (0x985, 0x9a2, 0x9bf, 0xa1f,
    0xa2e, 0xa3d — the head's min/max sorting loops)
  - `0000:06c6` ×19 and `0000:0618` ×29 (the repeated draw-call
    idiom of the switch-case bodies; 0618 also appears without
    a 06c6 partner in several blocks), plus `0000:05fe` ×12 in
    the later case blocks
  - `120f:0435` ×4 (0xcfd, 0x1240, 0x1583, 0x18d0) and
    `120f:05b1` ×4 (0xd56, 0x1299, 0x15dc, 0x1929) — the seg
    0x120f helpers, each pair bracketing a case block's final
    multi-arg call (the last, at 0x1929, takes 23 args,
    `add sp,0x2e`)
  (Segment-0 targets are relocated library placeholders, read
  from the original's own call sites as usual.)
- **DGROUP references (40, code order census by address):**
  0x234a ×17, 0x234e ×21, 0x234c ×1, 0x2350 ×1 — the DGROUP clip
  rectangle (the same 0x234a/4c/4e/50 rect s29_f420 uses). All
  are `mov ax,[addr]` / `cmp ax,[addr]` forms. No other DGROUP
  addresses occur; the `0x2710` at 0x8fc is an immediate
  (`mov word [bp-0x28],0x2710`), not a reference.
- **Semantics (sketch):** a big sibling of s29_f420/f5da — a
  clipped multi-case draw routine. Head: fetch a value via
  0468:00a7, copy the 11 params to locals, compute the min
  (0x2710-seeded) and max over the param array, sort/swap via
  0b9f:0410, clip-test against the DGROUP rect (early exit to
  the epilogue on failure at 0x9fd–0xa01), then FOUR parallel
  case blocks (dispatches at 0xa86, 0xfe8, 0x1341, 0x168e —
  below), each walking the same 0000:06c6/0618(/05fe) call
  pattern with per-case constants, each closing with a
  120f:0435 … 120f:05b1 multi-arg call. The four blocks are
  near-identical in shape (offsets ~0xa8b, ~0xfed, ~0x1346,
  ~0x1693 lead-ins) — consistent with one source body compiled
  per switch case or four sibling cases of one switch.

## Switch jump tables — 0x1937–0x1956 (32 bytes), file 0x113c7

Four tables of four 16-bit code offsets each, one per dispatch.
Every dispatch has the identical BCC switch shape:
`dec bx; cmp bx,3; jbe in-range; jmp <default>; shl bx,1;
jmp *cs:table[bx]` — i.e. `switch (v - 1)` with 4 cases and a
default that jumps to the block's merge point.

| Table base | Dispatch site | Default target | Entries (case targets) |
|---|---|---|---|
| 0x1937 | 0x168e | 0x17f7 | 0x1693, 0x16f1, 0x1751, 0x17a6 |
| 0x193f | 0x1341 | 0x14aa | 0x1346, 0x139d, 0x13fa, 0x1457 |
| 0x1947 | 0x0fe8 | 0x1126 | 0x0fed, 0x1039, 0x108e, 0x10dd |
| 0x194f | 0x0a86 | 0x0be3 | 0x0a8b, 0x0ae3, 0x0b43, 0x0ba2 |

All 16 entries lie inside the function body and on instruction
boundaries. The tables are part of s29_f89c's byte range for
matching purposes: a byte-exact reproduction must emit them at
exactly 0x1937–0x1956 (BCC places switch tables in the code
segment after the function when the source uses `switch`, which
is the natural reconstruction — the table bytes then follow from
the case layout, as with the function's own code).

Raw table bytes saved as `s29_f89c_tables.bin`:
[32 bytes, md5 d3fef4652a9465c91956bc2faee8c80c].

## Caller evidence (whole ORION.EXE)

- **Far calls (`9a <off16> 49 0e`) into the slice: NONE.** No far
  call anywhere in ORION.EXE targets any offset in
  [0x89c, 0x1957). (Far calls into seg 0x0e49 exist only for
  0x51, 0x332, 0x74b, 0x7b1, 0x7f2, 0x806, 0x1cf1, 0x23ba,
  0x2817.)
- **TLINK-converted calls (`push cs; call`, whole load image
  scan, all segments): exactly TWO call sites, both targeting
  0x89c and nothing else in the slice:**
  1. seg #29 + 0x88e (inside s29_f81b, Phase 39): bytes
     `90 0e e8 09 00` at 0x88e–0x892 — nop BEFORE `push cs`,
     disp = 0x89c − 0x893 = 0x09; 11 args, cleanup
     `add sp,0x16`.
  2. seg #29 + 0x1a85 (inside the function at 0x1a92,
     s29_f1a92): bytes `0e e8 .. ..` at 0x1a85 — plain
     `push cs; call` with NO nop on either side (the f43
     third placement), target 0x89c.
- **Near calls:** the only other `e8` whose computed target
  lands in the slice is the 0x1a85 call above (it IS the TLINK
  call). A raw `e8` byte at seg #29 + 0x6d1 computes a target of
  0x16d9 but sits inside an instruction operand in s29_f5da
  (not on an instruction boundary in `s29_f5da_dis.txt`) — a
  false positive, not a call.
- So 0x89c is a real far entry with exactly two callers, both
  same-segment TLINK conversions — the same caller shape as
  seg #28's f4f1 (TLINK-only). No offset inside (0x89c, 0x1957)
  is called from anywhere, near or far.

## Boundary map (summary)

| Start | End (incl.) | Size | Entry shape | Exit(s) | Evidence |
|---|---|---|---|---|---|
| 0x89c | 0x1936 | 4,251 | framed far, `55 8b ec 83 ec 4e 56 57`, 11 params, 78-byte frame | single epilogue 0x1931–0x1936 (fallthrough + `jmp` from 0xa01/0xd5e/0x184d) | TLINK calls from 0x88e (f81b) and 0x1a85 (f1a92); single prologue/epilogue census; contiguous 1,707-insn linear sweep; all 107 branch targets internal |
| 0x1937 | 0x1956 | 32 | — (CS switch tables of s29_f89c, 4 tables × 4 entries) | — | `jmp *cs:0x1937/0x193f/0x1947/0x194f[bx]` at 0x168e/0x1341/0xfe8/0xa86; all 16 entries are in-body instruction boundaries |

The next function, at 0x1957 (prologue `55 8b ec 83 ec 18 56 57`),
is outside this slice and untouched.

## Files filed this phase

- `s29_f89c_orig.bin` — the function's 4,251 bytes
  (seg 0x89c–0x1936; file 0x1132c–0x113c6).
- `s29_f89c_dis.txt` — objdump disassembly of those bytes
  (addresses are seg offsets).
- `s29_f89c_tables.bin` — the 32 table bytes (seg
  0x1937–0x1956; file 0x113c7–0x113e6, immediately after the
  function's last byte at file 0x113c6).

## Notes for the matching phase

- Do NOT attempt this as a quick transcription: at 4,251 bytes
  with 75 far calls and 40 DGROUP refs it needs its own
  dedicated phase (or two), like s24_f16 got. The f420 hybrid
  recipe (plain-C structure + asm for the push-in-branch /
  non-C shapes) is the likely route; the four case blocks'
  near-identical shape suggests reconstructing ONE block's
  source shape and reusing it.
- `match.py` searches the whole EXE for the compiled bytes, so
  the switch tables must come out at the right place: a plain-C
  `switch` reconstruction is strongly preferred over asm
  transcription for the dispatch regions, because BCC emits the
  tables itself — an all-asm transcription would have to emit
  the table bytes as data after the epilogue, which the harness
  extraction (one PUBDEF function) may not carry. This is the
  phase's main open mechanism question.
- Patch/DGROUP lists for a future attempt, from this map:
  75 `--patch` targets in code order (see "Calls out" above —
  regenerate from `s29_f89c_dis.txt` at attempt time) and
  `--dgroup` with the 40 clip-rect refs in code order
  (0x234a/0x234e-dominant; regenerate from raw hex, not this
  summary's counts).
