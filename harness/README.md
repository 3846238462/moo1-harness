# One-function matching harness

Compiles one C function with Borland C++ 3.1 (**medium model, `-mm -P-`** —
the game was built -mm, not -ml; see SPIKE-NOTES.md Phase 10)
under DOSBox 0.74-3, extracts the function's bytes from the OMF object
file, and compares them byte-for-byte against the original ORION.EXE /
STARMAP.EXE. Exit code 0 = exact match, 1 = no match, 2 = build/parse
error.

## Run

```sh
cd ~/workspace/moo1-decomp/harness
python3 match.py myfunc.c myfunc            # ORION.EXE, default flags
python3 match.py myfunc.c myfunc --exe STARMAP
python3 match.py myfunc.c myfunc --cflags "-mm -P- -O2"
python3 match.py myfunc.c myfunc --no-build # reuse work/FUNC.OBJ
python3 match.py myfunc.c myfunc --obj /path/to/FUNC.OBJ
```

The C file should contain (only) the function to match. The function name
is used to find its PUBDEF in the .OBJ; the name itself does not affect the
code bytes (only the symbol).

## How it works

1. `match.py` copies `FUNC.C` into `work/` (DOSBox D: drive) and writes
   `work/HBUILD.BAT`, then runs DOSBox headless with `dosbox.conf`
   (C: = the BC++ 3.1 tree at `../dosbox/c31`, D: = `work/`).
2. `BCC -mm -P- -c FUNC.C` produces `work/FUNC.OBJ`. `-P-` compiles as C
   (BCC defaults .C files to C++); medium model (`-mm`) makes functions
   `far` and data pointers `near` by default, matching the originals.
   (Phases 5–9 used `-ml`; Phase 10 proved the game is `-mm` and all five
   matched functions re-verified byte-identical under `-mm`.)
3. The OMF parser reads PUBDEF (0x90) for the function name and LEDATA
   (0xA0) for the segment bytes. (OMF record length includes the checksum
   byte — the classic off-by-one if you add 1 again.)
4. The bytes are searched in the whole target EXE (load image + overlay
   region). Hits are mapped to a location via `../parse_mz.py`
   (SegInfo # / overlay # + offset).
5. On a miss it also tries the core (prologue `55 8b ec` and epilogue
   `5d cb`/`5d c3` stripped) and the first 12 bytes, to show whether the
   function exists with a different body.

## Results so far (2026-11-22)

Candidate: `dist_maxabs` — 1oom `util_math_dist_maxabs`
(`1oom/src/util_math.c:266`), pure 4-int Chebyshev distance, no calls,
no globals. All three attempts compiled cleanly; **none matched** in
either exe, not even as a core and not even with wildcard `[bp+X]`
offsets (parameter-order-insensitive search).

- v1: direct 1oom translation, no optimisation — 53 bytes.
  [53 bytes, md5 8bf2eacbcd2cc7553dd2b760bfee461b]
  dx→DX, dy→BX, sequential (dx,abs,dy,abs).
- v2: same source, `-O2` — 39 bytes, `neg dx`/`neg bx` directly.
  The originals use the unoptimised `mov ax,R; neg ax; mov R,ax` abs
  idiom, so the originals were built WITHOUT optimisation. v2 ruled out.
- v3: restructured (both subtractions first, then both abs) — 53 bytes,
  dx→DX, dy→BX, interleaved like the originals, still no match.

Conclusion: the original almost certainly has NO standalone
`dist_maxabs` function in this shape — 1oom's version is likely a
refactoring invention; the original inlined the max-abs at call sites or
used a different helper. The toolchain and harness themselves are proven
(compile → extract → search all work end to end).

## Phase 5 — FIRST EXACT MATCH: `dist_fast` (2026-11-22)

**`dist_fast` matched byte-for-byte (75 bytes) — the project is VIABLE.**
Winning source is `attempt4_dist_fast.c`: plain `int dx, dy, d;` locals,
both subtractions before the abs checks, if/else assigning `d`, `return d`.
Flags: `-ml -P-` (default, no optimisation). Match at ORION.EXE file
offset 0xea67 (SegInfo #23, load 0xc467).

Attempts: (1) 1oom phrasing as-is — no match (sequential abs order;
ternary builds the sum in AX). (2) Explicit `d` local + if/else — no
match, but the 39-byte tail matched exactly (SI detour confirmed). (3)
`register int dx, dy, d;` — byte-identical to attempt 2; `register` is
a no-op at -O0. (4) Attempt 2 + both subtractions first — EXACT MATCH.

Lessons: the original's source structure differs from 1oom's (statement
order, explicit `d` local + if/else vs ternary); match from the
disassembly, using 1oom for semantics only. Register allocation at -O0
with a division present: BX, CX, SI (DX reserved for `cwtd`); without
a division: DX, BX.

## Phase 6 — `line_plot` EXACT MATCH (2026-11-22)

**`line_plot` matched byte-for-byte (385 bytes, ORION load 0xc513).**
Winning source is `attempt3_line_plot.c`. The crux was two sequences no
C phrasing produces in BC++ 3.1: the slope's inline `div`
(`mov dx,[bp-2]; mov ax,0; mov bx,[bp-4]; div bx`) and the err test's
bare `jae` (`mov ax,err; add ax,slope; jae +3; inc/dec; mov err,ax`).
Probes proved BC++ 3.0/3.1 **never** inline long/int division (always a
library call, at -O0/-O1/-O2) and no unsigned `if` reuses CF for a bare
`jae` — but **inline asm reproduces both sequences byte-for-byte**
(`probe_asm3.c`). Inline-asm rules learned: a variable named `dx`
collides with the DX register (rename to `dxx`); labels inside asm
blocks are not recognised — use a **C label** between two asm blocks.
Removing the slope library call also fixed the register allocation
(pointers→SI/DI, len→CX, err→stack). Attempts 1–2 (447 bytes, len→SI
and err→DI) failed on allocation; attempt 3 matched.

## Phase 7 — wraparound helper (`wrap_dist`) EXACT MATCH (2026-11-22)

**`wrap_dist` matched byte-for-byte (97 bytes, ORION load 0xc4b2).**
Winning source is `attempt2_wrap_dist.c`. Semantics decoded from the
disassembly only (no 1oom counterpart): `min(min(|x1−x0|,
|x1±w−x0|), |y1−y0|)` — toroidal Chebyshev distance. Attempt 1 was
97/97 bytes with only 3 bytes off, both comparison-direction flips:
the wdx branch is `if (x1 < x0)` (cmp x1,x0; jge) and the min step is
`if (dx > wdx)` (cmp dx,wdx; jle). **Lesson: BC++ 3.1's cmp operand
order follows the source comparison's operand order — a swapped cmp +
flipped jump opcode means flip the comparison direction.**

## Phase 8 — `go_line_dist` AND `wrap_line_plot` EXACT MATCHES (2026-11-22)

**`go_line_dist` matched byte-for-byte (251 bytes, ORION load 0xc36c;
the "0xc400" in earlier notes was mid-function).** Winning source is
`attempt2_go_line_dist.c`. The function starts at 0xc36c, not 0xc400.
Semantics from 1oom's `util_math_go_line_dist` (semantics only — the
original differs: int return with early `return 0;` x2 and falls off
the end; operates directly on `*x0ptr`/`*y0ptr` with no x,y locals;
branches on `*x0ptr` vs `x1` instead of on dx's sign; the halve path
pushes dx/2, dy/2 directly without storing them back). This is the
first matched function WITH calls — 7 far calls (abs x2 → 0x0000:0x02c8,
calc_angle → 0x120f:0x01f7, cos → 0x120f:0x02fd x2, sin →
0x120f:0x038b x2). BCC emits their targets as zeros in the .OBJ, so
`match.py` gained a `--patch seg:off,...` option: it patches each
`9A 00000000` placeholder in source order with the target taken from
the original binary's own call sites. The match is then exact modulo
those whole-program link-layout addresses; the function's own codegen
is matched byte-for-byte. Attempt 1 (253 bytes) used two separate
`if`s for the early exits; the compiler then placed the shared
`return 0` block after the FIRST check with a backward jump, 2 bytes
longer than the original. Attempt 2 combined them into one
`if ((dist <= 0) || ((*x0ptr == x1) && (*y0ptr == y1))) return 0;`
— the compiler jumps forward to one shared block after BOTH checks,
exactly like the original.

**`wrap_line_plot` matched byte-for-byte (477 bytes, ORION load
0xc694).** Winning source is `attempt2_wrap_line_plot.c`. No 1oom
counterpart: semantics purely from the disassembly. 7 params
(x0, y0, x1, y1, tblx, tbly, w); wraparound preamble
`if (abs(w - x1 + x0) < abs(x1 - x0)) x1 = x1 - w;` (note the
expression starts with w: the original computes ((w - x1) + x0));
same branch structure as `line_plot` with inline asm for the slope
`div` and the bare-`jae` err tests; len in SI, tblx in DI; plus a
fixup loop at the end (`for (i = 0; i < len; i++) if (tblx[i] < 0)
tblx[i] += w;`). 2 far calls to abs (→ 0x0000:0x02c8, patched).
Attempt 1 was 474/477 bytes with a single 3-byte diff: `x1 -= w`
compiles to in-place `sub [mem],reg`, the original has the
load-compute-store `x1 = x1 - w` form. **Lesson: `-=` and `x = x - y`
are NOT the same codegen — when a diff is a load-compute-store vs an
in-place op, spell out the assignment.**

## Scoreboard (ORION.EXE)

- SegInfo #23 (seg 0x0c36): `dist_fast` (0xc467, 75 bytes) ✅ (Phase 5),
  `wrap_dist` (0xc4b2, 97 bytes) ✅ (Phase 7), `line_plot` (0xc513, 385 bytes)
  ✅ (Phase 6), `go_line_dist` (0xc36c, 251 bytes) ✅ (Phase 8),
  `wrap_line_plot` (0xc694, 477 bytes) ✅ (Phase 8).
- SegInfo #33 (seg 0x120f): `calc_angle`, `calc_angle_do`, `cos`, `sin` —
  ❌ all NO MATCH (Phase 9, three blockers still open).
- SegInfo #22 (seg 0x0b9f): `swap` (0x410, 34 bytes) ✅, `strupper` (0x167,
  54 bytes) ✅, `strlower` (0x19d, 54 bytes) ✅ (Phase 11, all attempt 1);
  `set_xy` (0x72, 17 bytes) ✅, `set4` (0x536, 29 bytes) ✅ (Phase 12,
  `--dgroup`, both attempt 1); `f1d3` (0x1d3, 40 bytes) ✅ (Phase 15,
  attempt 1); `f22c` (0x22c, 39 bytes) ✅, `f253` (0x253, 40 bytes) ✅,
  `f1fb` (0x1fb, 49 bytes) ✅ (Phase 16, all attempt 1); `f2f1` (0x2f1, 97
  bytes) ✅, `f352` (0x352, 79 bytes) ✅, `f3a1` (0x3a1, 55 bytes) ✅
  (Phase 17, all attempt 1 — far-pointer variants: zero segment
  normalized to DS via asm block); `getbit`
  (0x4ab, 55 bytes) ❌ NO MATCH (Phase 11, AT LIMIT — systematic codegen
  gap).
- SegInfo #20 (seg 0x0b0d): `f14a` (0x14a, 35 bytes) ✅ (Phase 12, attempt 1,
  `--patch` + `--dgroup` together); `f16d` (0x16d, 34 bytes) ✅, `f18f`
  (0x18f, 53 bytes) ✅, `f1c4` (0x1c4, 31 bytes) ✅, `f1e3` (0x1e3, 44 bytes)
  ✅ (Phase 13; f1e3 via multi-function probe, see Phase 13 in README);
  `f06` (0x06, 198 bytes) ✅, `fcc` (0xcc, 126 bytes) ✅ (Phase 14, both
  attempt 2). **Segment #20 is now FULLY matched — all 7 functions.**
- SegInfo #25 (seg 0x0cd1): `f76c` (0x76c, 423 bytes) ✅ (Phase 15,
  attempt 2).
- **Total: 25 functions, 2,816 bytes.**
- Next candidates: seg #25's other functions (0x315, 0x3c4, 0x457, 0x509,
  0x5bc, 0x692, 0x95f, 0xa0f, 0xac8); the remaining seg #22 family members
  (0x3d8, 0x465, 0x432 memmove-ish); seg #26
  map-drawing functions (call 0xcd1:0x76c).

## Phase 9 — trig helpers in segment 0x120f — NO MATCH (2026-11-22)

Segment 0x120f is SegInfo #33, CODE, RESIDENT (seg base load 0x120f0,
file offset 0x146F0); full segment in `seg120f.bin`. Layout: 8 stale
pad bytes, then tan_0 (0x08), tan_22 (0x1e), sin (0x35), tan_45 (0xe9),
tan_67 (0x115), cos (0x143) — all six tables match 1oom's values exactly.
`calc_angle` at 0x1f7 (89 bytes), `calc_angle_do` at 0x250 (173 bytes),
`cos` at 0x2fd (142 bytes), `sin` at 0x38b (142 bytes).

**Mechanism found — tables into the code segment:** `-zRFUNC_TEXT -zTCODE`
renames `_DATA` to the code segment's name and sets its class to CODE
(User's Guide ch. 5, pp. 164–165). The tables then sit at exactly the
original offsets. Caveat: the compiler still generates DS-relative loads
for them — placement is solved, access codegen is not.

**Mechanism found — `__fastcall`:** BC++ 3.1 accepts `__fastcall`;
it passes the 1st arg in AX and the 2nd in DX (near call, no cleanup).
It gets `calc_angle` to 88/89 bytes. But it always spills params to
stack homes and always frames, so it cannot reproduce the original's
frameless `calc_angle_do` (args dx→BX, dy→AX, no frame).

**Formal attempts (flags `-ml -P- -zRFUNC_TEXT -zTCODE`, tables inlined):**
- `calc_angle_do` (`attempt1_calc_angle_do.c`, `__fastcall __near`):
  NO MATCH, 174 vs 173 bytes. 4 formulations tried (far / `__near` /
  `register` / `__fastcall`) — AT LIMIT.
- `calc_angle` (`attempt1_calc_angle.c`, `__fastcall` callee):
  NO MATCH, 88 vs 89 bytes. 4 formulations tried — AT LIMIT.
- `cos` (`attempt1_cos.c`): NO MATCH, 140 vs 142 bytes. 2 formulations.
- `sin` (`attempt1_sin.c`): NO MATCH, 134 vs 142 bytes. 2 formulations.

**Three blockers (all must be solved together):** (1) the DS=CS switch
(`mov ax,cs; mov ds,ax` + `lodsw`) — no tested pure-C mechanism
generates it (`__cs` arrays error; `__cs` pointers give a CS: override,
never the switch; `#pragma codeseg` is code-only; `-zR` renames the
segment but not the access); (2) the inline `mul` + high word — BC++
3.1 NEVER inlines long multiplication (library call at -O0/-O1/-O2),
so the original's `mul bx; mov ax,dx` must be inline asm; (3) the
frameless `__fastcall` callee — `__fastcall` always frames/spills.
Inline asm cannot reproduce the prologue either: the compiler pushes
SI/DI for asm use but never DS/ES. Most likely the helpers are assembly
routines (or use inline asm the compiler cannot reproduce in pure C).
Full detail, probes, and byte diffs: SPIKE-NOTES.md Phase 9.

## Phase 10 — startup bytes reproduced: the game is MEDIUM model (-mm)

The 51-byte startup gap (Phase 3/4) is closed: the game was built with
`BCC -mm`, not `-ml`. The C0.ASM source (from `STARTUP.ZIP` on the 3.1
floppies) shows both mystery blocks are guarded by `IF LDATA EQ false`
(`LDATA` is true only for compact/large/huge): the heap-minimum block
(`ExpandDS`) and the `__checknull` copyright-checksum routine
(`sub ax,0D5Ch`). Object proof: `2d 5c 0d` is in C0M.OBJ/C0S.OBJ and
absent from C0L/C0C/C0H.OBJ. Build proof: a `-mm` test program reproduces
the game's startup [0:0x1C0] opcode-for-opcode (call disp 0x188, target
0x1B0; checksum at 0x18d, byte-identical; 35 diffs, all layout
immediates), runs and returns 42, and its DGROUP[0:47] sums to 0x0d5c.
STARMAP matches the same way. **The overlay/VROOMM hypothesis for the
startup bytes is dead.** All five matched functions re-verified
byte-identical under `-mm`; `match.py` default is now `-mm -P-`. In
`-mm`, plain `char *` is NEAR — future matches can drop explicit `near`.
Full detail: SPIKE-NOTES.md Phase 10; build files in `../startup/`.

## Phase 11 — new segment 0x0b9f: 3 matches, getbit parked (2026-11-22)

SegInfo #22 (seg 0x0b9f, 2,428 bytes, 29 functions: BIOS/string/memory
helpers) — `swap` (0x410, 34 bytes), `strupper` (0x167, 54 bytes),
`strlower` (0x19d, 54 bytes), all ✅ attempt 1 with the natural C phrasing.
`getbit` (0x4ab, 55 bytes) ❌ AT LIMIT: the original's `lodsb`, loop-shift
(`shr al,1; loop` on a 16-bit CX count) and double `push si` are a
systematic codegen gap, not a phrasing gap — same pattern in siblings
`setbit`/`togbit`. Parked until that mechanism is understood. Full detail:
SPIKE-NOTES.md Phase 11.

## Phase 12 — `--dgroup` harness option + 3 more matches (2026-11-22)

**`--dgroup off,off,...`:** functions referencing DGROUP globals can't
byte-match from a standalone compile — BCC emits the globals' standalone
DGROUP offsets (+FIXUPP) while the original has the whole-program link
offsets. `match.py` now parses the .OBJ FIXUPP records (plus LNAMES +
GRPDEF to find the DGROUP group) and patches each DGROUP reference IN
CODE ORDER (ascending byte offset; BCC emits FIXUPP subrecords in
descending order, so the sort matters) with the offsets taken from the
original's own references. DGROUP fixups look like `c4 <off> 14 01 03`
(frame = group 1 = DGROUP); far-call fixups (`cc <off> 56 <extidx>`)
are excluded by the filter (no frame datum, target is an EXTDEF index).
Count mismatch is a clean error (exit 2). Combines with `--patch`.

Matches (all attempt 1): `set_xy` (seg 0x0b9f + 0x72, 17 bytes,
`--dgroup 24b2,24b4`), `set4` (seg 0x0b9f + 0x536, 29 bytes,
`--dgroup 24bc,24b6,24b8,24ba` — stores in the odd order c, a, b, d),
`f14a` (SegInfo #20, seg 0x0b0d + 0x14a, 35 bytes, `--patch 0468:00e6
--dgroup 9ade` together: a loop calling a far function with a DGROUP
global argument). Full detail: SPIKE-NOTES.md Phase 12.

## What the originals' codegen actually looks like

The neighbouring small math helpers in ORION.EXE segment 0x0c36
(SegInfo #23) were located and disassembled (objdump i8086):

- load 0xc467: `dist_fast` — 1oom `util_math_dist_fast`
  (`(dx>dy) ? (dx+dy/2) : (dy+dx/2)`). dx→BX, dy→CX, `cwtd; sub; sar`
  division idiom, result returned via SI. Unoptimised BC++ 3.1 codegen.
- load 0xc4b2: 5-param wraparound helper — `min(min(|x1-x0|,
  |x1±w−x0|), |y1−y0|)`, params in SI/DI, abs idiom as above.
- load 0xc513: `line_plot` — 1oom `util_math_line_plot` (4 int + 2 int*
  params, locals on the stack, unsigned `div` for slope).
- load 0xc400: `go_line_dist` — pointer params, far-calls segment 0x120f.

**Next targets:** the trig helpers in segment 0x120f (`calc_angle`,
`calc_angle_do`, `cos`, `sin` — Phase 9, three blockers still open), then
the rest of util_math.c, then outward.

## Files

- `match.py` — the harness (this file's script). `--patch` (Phase 8):
  comma-separated `seg:off` targets applied in order to each
  `9A 00000000` far-call placeholder; use for functions that call other
  functions far (targets are whole-program link layout, taken from the
  original's own call sites). `--dgroup` (Phase 12): comma-separated
  hex DGROUP offsets applied in code order to each DGROUP reference
  found via the .OBJ FIXUPP records; use for functions that reference
  DGROUP globals (offsets are whole-program link layout, taken from the
  original's own references). The two options combine.
- `dosbox.conf` — DOSBox config (C: = BC++ 3.1 tree, D: = work/).
- `work/` — DOSBox D: drive: FUNC.C, HBUILD.BAT, FUNC.OBJ, BUILD.LOG.

## Phase 13 — finish segment #20: 4 more matches (2026-11-22)

- `f16d` (0x16d, 34 bytes) ✅ attempt 1 (`attempt1_f16d.c`, `--patch 0468:00e6
  --dgroup 9ade`): f14a's twin with `callee(g, i, 0)`.
- `f1c4` (0x1c4, 31 bytes) ✅ attempt 2 (`attempt1_f1c4.c`, `--patch
  0b9f:0465 --dgroup 9ae6,9ae4`): 5-arg far call into the seg #22 0x465
  helper. Attempt 1 failed on a misread of objdump's signed-displacement
  display — the DGROUP immediates are 0x9ae6/0x9ae4, not 0x9a1a/0x9a1c.
  Always verify DGROUP addresses from raw hex.
- `f18f` (0x18f, 53 bytes) ✅ attempt 1 (`attempt1_f18f.c`, `--dgroup
  9ae6`): the `rep stosb` clear is an inline-asm body — `n = b - a + 1` in C,
  then asm computing `n*3`/`a*3`, loading ES from the DGROUP global
  0x9ae6, `mov al,0`, `rep stosb`. Compiler reproduces it byte-for-byte,
  including the prologue `push di`.
- `f1e3` (0x1e3, 44 bytes) ✅ attempt 2 (multi-function probe
  `probe_f1e3.c` + `probe_f1e3.py`): same 5-arg call with the globals
  swapped, then `f14a(0, 0xff)` via the same-segment `push cs` + near call
  idiom (`e8 3f ff`, `pop cx; pop cx` cleanup). `match.py` can't extract
  from multi-function files, so the probe builds the whole segment in
  original order and extracts f1e3 by PUBDEF offset — TASM resolves the
  near-call displacement, which comes out identical because the intervening
  functions compile to their original sizes.

**Total: 15 functions, 1,670 bytes.** Remaining in seg #20: 0x06 (198 bytes)
and 0xcc (~125 bytes).

## Phase 14 — segment #20 finished: 2 more matches (2026-11-22)

- `f06` (0x06, 198 bytes) ✅ attempt 2 (`attempt2_f06.c`, `--patch
  04e5:0022,09e1:0070 --dgroup 9afc,34c0,34c0,9b12,9b12,9b10,9b10,9b0e,9b0e,
  9ae0,34c0,9ae6`): screen function — far call, DGROUP assignment chain
  (`g + 0x30 / + 0x10 / + 0x10 / + 0x100`), if/else for start/count, then a
  big inline-asm block (3x-unrolled `lodsb`/`cmp`/`stosb` loop with a
  compare-and-mark, `loop` back to a C label), then `callee2(0, 0)`.
  Attempt 1 was 198 bytes with only 6 differing bytes (fc↔fe): the two
  locals were allocated in the opposite slots — fix was declaring them in
  reverse order (`int count, start;`), since the compiler lays locals out
  in reverse declaration order like globals.
- `fcc` (0xcc, 126 bytes) ✅ attempt 2 (`attempt2_fcc.c`, `--patch
  0b32:03f7,0468:00a7,0468:00a7,0468:00a7,0468:00a7,0b32:03f7 --dgroup
  9ae0,9ae0,9ae0,9ae0`): `ff(0,0,0,0,50)`, then a `for (i = 1; i < 24; i++)`
  loop with a hoisted `t = i * 4` and four far calls `gg(g9ae0, t+k)`.
  Attempt 1 (no `t`, `i*4` recomputed) was 134 bytes — the original holds
  `i*4` in DI once. New lesson: BCC -O0 keeps a simple for-loop counter in
  a register (SI) with no stack slot, and a hoisted temp goes to DI.

**Total: 17 functions, 1,994 bytes. Segment #20 is now FULLY matched.**

## Phase 15 — seg #25's VGA line drawer + seg #22 memcpy (2026-11-22)

- `f76c` (0x76c in seg 0x0cd1, 423 bytes) ✅ attempt 2 (`attempt2_f76c.c`,
  `--dgroup 235e`): VGA planar line drawer. Key mechanism: TASM encodes
  reg-reg mov/xor/sub/add/cmp in the (r/m, reg) form (89/30/29/01/39)
  while BCC's codegen uses (reg, r/m) (8b/32/2b/03/3b) — spell such
  instructions via `db` in the compiler's encoding; TASM emits the 4-byte
  81 form for `and cx,3` where the original has the 3-byte 83 form.
  Full detail: SPIKE-NOTES.md Phase 15.
- `f1d3` (0x1d3 in seg 0x0b9f, 40 bytes) ✅ attempt 1 (`attempt1_f1d3.c`):
  memcpy-shaped — `if (n == 0) return 0;` then asm (push es/si/di, ES=DS,
  `rep movsb`, pop di/si/es), falls off the end. The compiler pushes si/di
  in the prologue for the asm mentions — exactly the original's prologue.

## Phase 16 — seg #22 memcpy/memset family: 3 more matches (2026-11-22)

All attempt 1, all the f1d3 shape (`if (n == 0) return 0;` + one asm
block, falls off the end, prologue `55 8b ec 56 57` from the register
tracker): `f22c` (0x22c, 39 bytes) — memset-to-zero, 2 params
(`mov al,0; rep stosb`); `f253` (0x253, 40 bytes) — memset with value,
3 params (dst, n, val) — note the original's param order is (dst, n, val),
not the library's (dst, val, n); `f1fb` (0x1fb, 49 bytes) — copy-with-max,
dst[i] = max(dst[i], src[i]), loop `lodsb; cmp es:[di],al; jb skip; stosb;
dec di; skip: inc di; loop loop_top` with C labels between asm blocks
(`jb`/`loop` resolve with exact rel8 displacements, no `db` needed).
Originals: `f22c_orig.bin`, `f253_orig.bin`, `f1fb_orig.bin`. Full detail:
SPIKE-NOTES.md Phase 16.

**Total: 22 functions, 2,585 bytes.**

## Phase 17 — seg #22 far-pointer family: 3 more matches (2026-11-22)

All attempt 1, all FAR-pointer variants of the f1d3 family (far pointers
as (offset, segment) int pairs; zero segment normalized to DS via an asm
block — `mov ax,ds` has no pure-C spelling, and `seg` is a reserved word
in TASM so the parameter was named `sg`/`dseg`/`sseg`): `f2f1` (0x2f1, 97
bytes) — row-delete/scroll-up memmove, `if ((unsigned)(row+1) >=
(unsigned)nrows) return 0;` (unsigned guard, signed `imul`s), locals
off1=[bp-2], off2=[bp-4], `if (off2 != 0)` around the asm block;
`f352` (0x352, 79 bytes) — far copy-with-max (f1fb shape, both segments
normalized); `f3a1` (0x3a1, 55 bytes) — far memset-to-zero (f22c shape).
Originals: `f2f1_orig.bin`, `f352_orig.bin`, `f3a1_orig.bin`. Full detail:
SPIKE-NOTES.md Phase 17.

**Total: 25 functions, 2,816 bytes.**

## Phase 18 — seg #22 family complete: 3 more matches (2026-11-22)

All attempt 1. `f3d8` (0x3d8, 56 bytes) — far memset with value (f253
shape; val goes to AX for `rep stosb`, so the segment goes to BX);
`f465` (0x465, 70 bytes) — far memcpy (f1d3 shape; both segments
normalized; the helper seg #20's f1c4/f1e3 call, so the call graph now
has both ends matched); `f432` (0x432, 51 bytes) — NOT the family
shape: a near byte-wise buffer swap, `if (dst == src) return 0;`
guard, loop `mov bl,es:[di]; movsb; dec si; mov es:[si],bl; inc si;
loop loop_top` (BL holds the old source byte across the `movsb`).
Originals: `f3d8_orig.bin`, `f465_orig.bin`, `f432_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 18.

**Total: 28 functions, 2,993 bytes.**

## Phase 19 — seg #25 VGA trio: 3 more matches (2026-11-22)

All attempt 1 (f315 needed one fix inside attempt 1 — an omitted
7-byte `mov word ptr cs:0x16e,0` line, caught by the aligned diff).
`f3c4` (0x3c4, 147 bytes) — VGA planar copy, no params, per-plane
`rep movsw` forward and `movsw` backward; `fac8` (0xac8, 147 bytes) —
VGA glyph blit, 2 params (x, y), mask from a DGROUP table at 0x24f0 +
(x & 3), 4 planes with the mask doubling and wrapping at 16;
`f315` (0x315, 175 bytes) — VGA wipe/fade, 200 bytes strided by 80
per row, 1000-iteration nop delay, calls same-segment helpers 0x913
and 0x920 as TLINK-converted far calls (`push cs; call; nop` spelled
via `db`, displacements computed from the original offsets).
Originals: `f3c4_orig.bin`, `fac8_orig.bin`, `f315_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 19.

**Total: 31 functions, 3,462 bytes.**

## Phase 20 — seg #25 driver trio: 3 more matches (2026-11-22)

All attempt 1. `fdab` (0xdab, 48 bytes), `fddb` (0xddb, 48 bytes) —
twins looping 40x over same-segment helpers f95f(i) / fa0f(i);
`fceb` (0xceb, 53 bytes) — loop body calls f3c4() then f457(i).
All three end with the same tail: far call 0x0db1:0x0043, then the
0x1288 trio as `f074e(f065c(), f0667())` (BCC evaluates args
right-to-left, so f0667 is called first). Cleanup form follows arg
count: 1 arg → `pop cx`, 2 args → `pop cx; pop cx`, 5 args →
`add sp,10`. Frameless trio (0x000, 0x913, 0x920) parked: no frame,
no far calls to them in either EXE, likely hand asm or linker thunks.
Originals: `fdab_orig.bin`, `fddb_orig.bin`, `fceb_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 20.

**Total: 34 functions, 3,611 bytes.**

## Phase 21 — seg #25 planar-copy trio: 3 more matches (2026-11-29)

All attempt 1, all `--dgroup 235e`, all re-verified by fresh `match.py`
runs (exit 0). The f3c4/f315 pure-asm transcription recipe applied
cleanly — no new mechanisms. `f457` (0x457, 178 bytes, file 0xf767) —
1 param doubled in place → cs:0x174, segA/segB, two 100× `movsw` loops;
`f509` (0x509, 179 bytes, file 0xf819) — 2 params → cs:0x178/0x176,
ds=es=segA, forward `rep movsw` + backward `movsw` loops counted by
dx=cs:0x176; `f5bc` (0x5bc, 214 bytes, file 0xf8cc) — 3 params,
segA/segB, two `movsw` loops counted by cx=cs:0x176 with si ±2
adjustments. Confirmations: CS-memory forms with an si/di destination
still need `db` (tracker fires on the token, not the form) — e.g.
`mov si,cs:0x178` = `2e 8b 36 78 01`; the same loads into cx/dx are
fine as text. Explicit `[bp+6]` operand text reproduces `8b 46 xx`
exactly. Originals: `f457_orig.bin`, `f509_orig.bin`, `f5bc_orig.bin`.
Full detail: SPIKE-NOTES.md Phase 21.

**Correction:** f18e is 391 bytes (0x18e–0x314, epilogue at 0x30d),
not the 135 bytes the Phase 20 scan listed. Original + disassembly
saved (`f18e_orig.bin`, `f18e_dis.txt`); it gets its own phase.

**Total: 37 functions, 4,182 bytes.**

## Phase 22 — seg #25: f692, f95f, fa0f — 3 more matches (2026-11-29)

All attempt 1, all `--dgroup 235e`, all re-verified by fresh `match.py`
runs (exit 0). `f692` (0x692, 218 bytes, file 0xf9a2) — f315-family
wipe/fade variant, second caller of the parked frameless helpers
0x913/0x920 via the TLINK `db` pattern (disps 0x273 / 0x1bd);
mid-body si/di save/restore also spelled via `db`. `f95f` (0x95f, 176
bytes, file 0xfc6f) and `fa0f` (0xa0f, 185 bytes, file 0xfd1f) — the
f457-family helpers fdab/fddb call 40×; both call graphs now matched
at both ends. No new mechanisms. Originals: `f692_orig.bin`,
`f95f_orig.bin`, `fa0f_orig.bin`. Full detail: SPIKE-NOTES.md Phase 22.

**Total: 40 functions, 4,761 bytes.**

## Phase 23 — seg #25 C-with-calls trio: 3 more matches (2026-11-29)

All attempt 1, all re-verified by fresh `match.py` runs. These three
are plain C with far calls (fdab/fceb pattern), NOT the pure-asm VGA
family. `fb5b` (0xb5b, 99 bytes, file 0xfe6b, `--patch
0cd1:0ac8,088b:0a36,0804:0020,0804:0020`) — a nested call as an
argument reproduces a bare `push ax` via right-to-left evaluation.
`fbbe` (0xbbe, 83 bytes, file 0xfece, `--patch
0cd1:076c,1288:0667,1288:065c,1288:074e`) — nested loops calling
f76c, step spelled `j = j + 0x14`. `fc11` (0xc11, 88 bytes, file
0xff21, `--patch 1288:0667,1288:065c,1288:074e`) — triple loop; its
TLINK-converted call to fc69 has the nop BEFORE `push cs`
(`90 0e e8 37 00`), the second placement of that pattern. Step
phrasing must be read per function (`j = j + 0x14` vs `+= 0x14` in
siblings). Originals: `fb5b_orig.bin`, `fbbe_orig.bin`, `fc11_orig.bin`.
Full detail: SPIKE-NOTES.md Phase 23.

**Total: 43 functions, 5,031 bytes.**

## Phase 24 — seg #25 framed functions finished: 3 more (2026-11-29)

`fc69` (0xc69, 130 bytes, file 0xff79) ✅ attempt 1, plain C,
`--patch 0cd1:076c` ×4 — fc11's helper, draws a rectangle's four
edges with f76c. `fd20` (0xd20, 139 bytes, file 0x10030) ✅ attempt 1,
plain C with the fdab tail, `--patch
0cd1:0509,0cd1:05bc,0db1:0043,1288:0667,1288:065c,1288:074e`.
`fe99` (0xe99, 198 bytes, file 0x101a9) ✅ attempt 3 — a hybrid whose
frame has a genuinely orphaned slot ([bp-8], allocated but never
referenced; BCC drops unused locals, so attempts 1–2 shifted the
frame) and whose condition is a saved-temporary pattern no C
conjunction phrasing produces; solved by a full f315-style
transcription (no C locals, `sub sp`/`[bp-x]` via `db`, far calls as
`db 9a` placeholders — `--patch` patches raw-byte placeholders in
code order just like compiler-emitted ones; 14 patches + `--dgroup
235e`). Originals: `fc69_orig.bin`, `fd20_orig.bin`, `fe99_orig.bin`.
Full detail: SPIKE-NOTES.md Phase 24.

**Total: 46 functions, 5,498 bytes.** Seg #25 framed functions are
all matched except f18e (391 bytes); frameless trio stays parked.

## Phase 25 — f18e: seg #25 framed functions complete (2026-11-29)

`f18e` (0x18e, 391 bytes, file 0xf49e) ✅ attempt 1, `--dgroup 235e`,
pure-asm transcription — the recipe scaled to the segment's largest
function first try (both TLINK calls, CS-indexed loads, and imm8/jmp
forms via `db`; `[bp-x]` immediate stores safe as text). **SegInfo
#25's 20 framed functions are now all matched**; only the parked
frameless trio (0x000/0x913/0x920) remains there. SegInfo #26's load
span overlaps seg #25's tail — its map-drawing f76c callers were the
Phase 20–24 matches. Next untouched segment: SegInfo #24 (seg
0x0c87). Original: `f18e_orig.bin`. Full detail: SPIKE-NOTES.md
Phase 25.

**Total: 47 functions, 5,889 bytes.**

## Phase 26 — seg #24 opened: 3 more matches (2026-11-29)

`s24_f1` (0x1, 21 bytes, file 0xee71) ✅ attempt 2, `--dgroup 24d2
--patch 0439:000a` — DGROUP flag check + far call; the tail call must
be a bare statement, not `return f();` (+2 bytes for a jump-to-jump).
`s24_f419` (0x419, 41 bytes, file 0xf289) ✅ attempt 1, no options —
C local + one asm block making a BIOS `int 0x10` call (first
interrupt/segment-move forms matched; all fine as text). `s24_f442`
(0x442, 91 bytes, file 0xf2b2) ✅ attempt 1, `--dgroup 235c` — VGA
planar copy whose doubled si/di pushes are the compiler's tracker
prologue PLUS explicit asm pushes, both plain text; and its
`mov si,ax` is the TASM `89` form — the reg-reg encoding choice is
per-function, read the raw byte. Originals: `s24_f1_orig.bin`,
`s24_f419_orig.bin`, `s24_f442_orig.bin`. Full detail: SPIKE-NOTES.md
Phase 26.

**Total: 50 functions, 6,042 bytes.**

## Phase 27 — s24_f49d, s28_fa matched; seg #28 mapped (2026-11-29)

`s24_f49d` (0x49d, 11 bytes, file 0xf30d) ✅ attempt 1, `--dgroup
24d2` — plain-C DGROUP flag setter; seg #24 framed functions now all
matched except f16. `s28_fa` (seg #28 + 0xa, 256 bytes, file 0x103ca)
✅ attempt 2, `--dgroup 235c` — VGA RLE blit transcription; attempt 1
was one byte off because the run loop repeats the `stosb`, not the
`lodsb` (check loop targets against semantics). Seg #28's middle is
mapped (`seg28_structure.md`): f10a is 492 bytes with two UNREACHABLE
duplicate epilogues (a module codegen artifact — reproduce in place),
f2fc is 454 bytes with two real exits, 0x2f6–0x2fb are CS statics,
0x4c2 is a 47-byte frameless near helper (multi-function probe
territory), f4f1 is 489 bytes with one dead epilogue. Originals
re-extracted at mapped sizes. Full detail: SPIKE-NOTES.md Phase 27.

**Total: 52 functions, 6,309 bytes.**

## Phase 28 — seg #28: f10a, f2fc matched (2026-11-29)

Both ✅ attempt 1, pure-asm transcriptions, re-verified by fresh
`match.py` runs. `s28_f10a` (0x10a, 492 bytes, file 0x104ca,
`--dgroup 235c,9ae2,9ae2,9ae2`) — dead duplicate epilogues reproduced
in place (mid-function ones as `pop ds`/`pop es` text + `db 5f 5e 5d
cb`; a final one lets the tracker epilogue supply the same bytes).
`s28_f2fc` (0x2fc, 454 bytes, file 0x106bc, `--dgroup
0,229c,235c,229c`) — two real exits; near call to the 0x4c2 helper
and TLINK call to f4f1 both spelled as `db` with computed
displacements; its row-end block exists twice with different jump
encodings, transcribed per copy. The recipe now scales past 450
bytes with no new mechanisms. Originals: `s28_f10a_orig.bin`,
`s28_f2fc_orig.bin`. Full detail: SPIKE-NOTES.md Phase 28.

**Total: 54 functions, 7,255 bytes.**

## Phase 29 — seg #28 complete: f4f1 + near helper (2026-11-29)

`s28_f4f1` (0x4f1, 489 bytes, file 0x108b1) ✅ attempt 1, `--dgroup
235c,229c` — bare `55 8b ec` prologue preserved by spelling EVERY
si/di mention via `db` (tracker never fires); si-riding DGROUP refs
as raw `db` bytes. `s28_h4c2` (0x4c2, 47 bytes, file 0x10882) ✅ —
the frameless NEAR helper, matched via the multi-function probe
(`probe_s28_h4c2.py`, Phase 13 pattern): transcribe the body as a C
function, patch away exactly the compiler frame (`55 8b ec` prefix,
`5d cb` → `c3`), compare — identical, with the caller's bytes
cross-checked in the same compile. **SegInfo #28 is complete.**
Originals: `s28_f4f1_orig.bin`, `s28_f4c2_orig.bin`. Full detail:
SPIKE-NOTES.md Phase 29.

**Total: 56 functions, 7,791 bytes.**

## Phase 30 — seg #24 complete: f16 matched (2026-11-29)

`s24_f16` (0x16, 1,027 bytes, file 0xee86) ✅ attempt 2 — the whole
0x16–0x418 region is ONE framed far function (structure map:
`seg24_structure.md`), a file-writing setup routine matched as plain
C with a 42-target `--patch` list, `--dgroup
24d2,24d4,24e1,24e3,24dc,24ea`, and its two TLINK calls to
f419/f442 spelled via asm blocks (nop-before-push-cs placement).
Attempt 1's frame was wrong: **BCC allocates non-array locals first
(declaration order, first closest to bp), then arrays** — declare
scalars before buffers. Its loop tests are unsigned (`jae`/`jb`) —
the source used `(unsigned)` casts. The byte at seg offset 0x0 is an
orphan `retf` with no caller. **SegInfo #24 is complete** (1,191 of
1,192 bytes). Original: `s24_f16_orig.bin`. Full detail:
SPIKE-NOTES.md Phase 30.

**Total: 57 functions, 8,818 bytes.**

## Phase 31 — seg #27 mapped; frameless-far probe matches (2026-11-29)

SegInfo #27 is pure code (map: `seg27_structure.md`): one framed
function (fe99, matched Phase 24), nine frameless far functions, and
an 11-byte tail fragment at 0x0 with no caller (not matchable
surface). Three frameless functions matched via the frame-patch
probe (`probe_s27_head.py`): `s27_f0c` (18 bytes, file 0x1011c),
`s27_f1e` (22 bytes, file 0x1012e), `s27_f34` (15 bytes, file
0x10144) — compile as a C function, drop the `55 8b ec` prefix,
`5d cb`→`cb`, patch DGROUP fixups; identical. **The frameless-FAR
shape is proven matchable** when the body has no bp-relative refs
and real far callers exist — which is exactly why the seg #25 trio
(no callers, DS juggling) stays parked. Attempts 1–2 failed only on
reg,reg encodings (this module uses reg,r/m forms throughout).
Originals: `s27_f0c_orig.bin`, `s27_f1e_orig.bin`, `s27_f34_orig.bin`.
Full detail: SPIKE-NOTES.md Phase 31.

**Total: 60 functions, 8,873 bytes.**

## Phase 32 — seg #27 dispatchers matched (probe) (2026-11-29)

`s27_f43` (52 bytes, file 0x10153), `s27_f77` (34 bytes, file
0x10187), `s27_f15f` (79 bytes, file 0x1026f) ✅ — all frameless far,
matched via `probe_s27_mid.py` (2 attempts). **Extended frame
patch**: BCC auto-wraps any body touching SI/DI in its own save pair
(`56 57` after the frame prefix, `5f 5e` before `5d cb`) — for
frameless SI/DI bodies the patch drops the 5-byte prefix
`55 8b ec 56 57` and replaces the 4-byte suffix with bare `cb`.
Also: TLINK converted calls have a THIRD nop placement — none at all
(f43's call to f1e: `0e e8 ac ff`). Originals: `s27_f43_orig.bin`,
`s27_f77_orig.bin`, `s27_f15f_orig.bin`. Full detail: SPIKE-NOTES.md
Phase 32.

**Total: 63 functions, 9,038 bytes.**

## Phase 33 — seg #27 copy siblings ×3 matched (probe) (2026-11-29)

`s27_f1ae` (file 0x102be), `s27_f1f1` (file 0x10301), `s27_f234`
(file 0x10344) ✅ — all 67 bytes, attempt 1, via `probe_s27_copy.py`
with the Phase 32 extended frame patch; the originals' own explicit
pushes/pops are body, the compiler's frame + SI/DI save pair are
stripped; one DGROUP fixup each (→ 0x235e). The siblings are f15f's
tail with fixed segment assignments; f234 computes the OTHER page
like f1ae/f1f1 (Phase 31 map corrected). Originals:
`s27_f1ae_orig.bin`, `s27_f1f1_orig.bin`, `s27_f234_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 33.

**Total: 66 functions, 9,239 bytes.**

## Phase 34 — seg #27 complete; seg #29 opened (2026-11-29)

`s27_f277` (67 bytes, file 0x10387) ✅ probe, attempt 1 — ES =
computed other page via AX, DS = fixed 0xac00 via AX (Phase 31 map
corrected again). **SegInfo #27 is fully matched** (10 functions).
`s29_fa` (0xa, 71 bytes, file 0x10a9a) ✅ attempt 1, plain C,
`--patch 0468:00bb,0468:00bb,0b9f:0465` — a plain multiplication of
two call results reproduces the push/imul evaluation exactly.
`s29_f51` (0x51, 132 bytes, file 0x10ae1) ✅ attempt 1, `--patch
0468:00fb` ×5 — five calls + f18f-pattern asm `rep stosb` tail; its
0xde0a argument is a plain immediate, not a DGROUP ref (judge refs
from raw bytes, not value plausibility). Originals:
`s27_f277_orig.bin`, `s29_fa_orig.bin`, `s29_f51_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 34.

**Total: 69 functions, 9,509 bytes.**

## Phase 35 — seg #29: fd5, f15a, f1f8 matched (2026-11-29)

`s29_fd5` (0xd5, 133 bytes, file 0x10b65) ✅ attempt 1, `--patch
0468:00fb` ×5 — f51 sibling whose fill byte comes from a param.
`s29_f15a` (0x15a, 158 bytes, file 0x10bea) ✅ attempt 2 and
`s29_f1f8` (0x1f8, 164 bytes, file 0x10c88) ✅ attempt 2, both
`--patch 0468:00bb,0468:00bb` — hybrid plain-C header (locals in
slot order) + asm blit tail. Lesson: the tails' row-offset adds are
`add si,ax` / `add di,ax` (01 c6 / 01 c7 — SI/DI accumulate), not
the reverse; both attempt 1s were exactly those two modrm bytes
backwards. No DGROUP options needed for any of the three. Originals:
`s29_fd5_orig.bin`, `s29_f15a_orig.bin`, `s29_f1f8_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 35.

**Total: 72 functions, 9,964 bytes.**

## Phase 36 — seg #29: f29c, f2fb, f332 matched (2026-11-29)

`s29_f29c` (0x29c, 95 bytes, file 0x10d2c) ✅ attempt 1, hybrid,
`--patch 0468:00bb,0468:00bb`. `s29_f2fb` (0x2fb, 55 bytes, file
0x10d8b) ✅ attempt 1, pure C, `--patch 0b9f:0465,0b32:0608`.
`s29_f332` (0x332, 238 bytes, file 0x10dc2) ✅ attempt 2, `--patch
0b9f:0465,0468:00fb,0b32:0608,0ddc:000a,0ddc:010a,0ddc:02fc`.
Lesson: a ternary call argument materialises in AX (14 bytes) where
the original pushes memory operands inside the branches (13) —
transcribe that one call as asm with `push word ptr [bp-x]` (TASM
rejects the bare form) and a `db 9a` placeholder. f2fb/f332 share a
callee-filled 9-int record shape gated at offset 0xe. Originals:
`s29_f29c_orig.bin`, `s29_f2fb_orig.bin`, `s29_f332_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 36.

**Total: 75 functions, 10,352 bytes.**

## Phase 37 — seg #29: f420, f5da, f74b matched (2026-11-29)

`s29_f74b` (0x74b, 102 bytes, file 0x111db) ✅ attempt 1, plain C —
an `unsigned int` param reproduces the `jb` guard and unsigned
`div` remainder. `s29_f420` (0x420, 442 bytes, file 0x10eb0) ✅
attempt 2, hybrid, 6 patches + 14 `--dgroup` refs (the DGROUP clip
rect 0x234a–0x2350). `s29_f5da` (0x5da, 369 bytes, file 0x1106a) ✅
attempt 1, hybrid with an EMS `int 0x67` path, `--dgroup 229c`.
**Lesson: `register` CAN tip a contested allocation** — f420
attempt 1 cached the params in SI/DI and slotted the locals;
declaring the two locals `register int` flipped it exactly. (In the
small Phase 5/6 functions it was a no-op; it's a heuristic nudge,
not a guarantee — f5da's locals won registers unadorned.) Originals:
`s29_f420_orig.bin`, `s29_f5da_orig.bin`, `s29_f74b_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 37.

**Total: 78 functions, 11,265 bytes.**

## Phase 38 — seg #29 tiny wrappers ×3 matched (2026-11-29)

`s29_f7b1` (23 bytes, file 0x11241) ✅ attempt 1, void wrapper,
`--patch 0468:00fb` — BCC's natural constant pushes (`xor/push` for
0, `mov/push` for 4) are byte-exact. `s29_f7c8` (21 bytes, file
0x11258) ✅ attempt 2 and `s29_f7dd` (21 bytes, file 0x1126d) ✅
attempt 2, both `--patch 0468:00bb`. Lesson: **a `jmp +0` before the
epilogue marks an int-returning wrapper** (`return callee(...);`) —
the void phrasing compiles 2 bytes short, everything else identical.
Originals: `s29_f7b1_orig.bin`, `s29_f7c8_orig.bin`,
`s29_f7dd_orig.bin`. Full detail: SPIKE-NOTES.md Phase 38.

**Total: 81 functions, 11,330 bytes.**

## Phase 39 — seg #29: f7f2, f806, f81b matched (2026-11-29)

`s29_f7f2` (20 bytes, file 0x11282) ✅ and `s29_f806` (21 bytes,
file 0x11296) ✅, both attempt 1, int-returning wrappers,
`--patch 0468:00bb`. `s29_f81b` (129 bytes, file 0x112ab) ✅
attempt 3, `--patch 0468:00bb,0468:00bb` — body fully asm-spelled;
its two TLINK-converted big calls target 0x1a92 and **0x89c** (so
0x89c is a real entry, head of the big scan region). Lessons:
`xor ax,ax` has the same encoding ambiguity as mov (`31 c0` TASM vs
`33 c0` original — db-spell it); and asm-invisible param uses break
BCC's register caching — spell the entry load and the consuming
calls in asm when the original cached a param in SI/DI. Originals:
`s29_f7f2_orig.bin`, `s29_f806_orig.bin`, `s29_f81b_orig.bin`. Full
detail: SPIKE-NOTES.md Phase 39.

**Total: 84 functions, 11,500 bytes.**

## Phase 40 — seg #29's 0x89c region mapped (2026-11-29)

Investigation only, no matches. The 4,283-byte prologue-scan slice
is ONE framed far function, `s29_f89c` (0x89c–0x1936, 4,251 bytes,
11 params, single epilogue), plus 32 bytes of switch jump tables
trailing it (four BCC `switch(v-1)` tables × 4 entries, dispatched
via `jmp *cs:table[bx]`). It has NO far callers — only two TLINK
call sites, both to 0x89c. 75 far calls out, 40 DGROUP refs (all the
clip rect). Matching it needs a plain-C `switch` reconstruction so
BCC emits the tables at the right offsets — a dedicated phase.
Map: `seg29_89c_structure.md`; original: `s29_f89c_orig.bin`;
tables: `s29_f89c_tables.bin`. Lessons: decode past-epilogue
`jmp *cs:` tables before assuming hidden functions; an entry census
must include the push-cs scan. Full detail: SPIKE-NOTES.md Phase 40.

**Total: 84 functions, 11,500 bytes (unchanged).**

## Phase 41 — s29_f89c matched: the 4,251-byte giant (2026-11-29)

`s29_f89c` (0x89c, 4,251 bytes + 32 table bytes, file 0x1132c) ✅
attempt 4 — plain-C reconstruction with real `switch` statements
(BCC emits the jump tables in the original's reverse order), 75
`--patch` calls + 40 `--dgroup` refs (lists saved:
`s29_f89c_patch.txt`, `s29_f89c_dgroup.txt`). **Verification
nuance:** match.py has no self-segment-fixup mode and exits 1; the
extended verifier (`verify_s29_f89c.py`) shows the ONLY differing
bytes are 40 bytes inside the 20 self-segment FIXUPP words (4
dispatch operands + 16 table entries), each exactly orig = compiled
+ 0x89c — the link-layout standard of every patch match. New
lessons: `x %= c` loads operands in the opposite order from
`x = x % c`; any asm access to a register variable demotes it; a
switch case that must end in `jmp +0` drops its `break;` for
`db 0xeb, 0x00`. Full detail: SPIKE-NOTES.md Phase 41.

**Total: 85 functions, 15,751 bytes.**

## Phase 42 — seg #29: f1cf1, f1a92 matched; f1957 modulo TLINK (2026-11-29)

`s29_f1cf1` (57 bytes, file 0x12781) ✅ attempt 1, plain C nested
calls, `--patch 0468:00bb,0468:00bb,1189:0265`. `s29_f1a92` (607
bytes, file 0x12522) ✅ attempt 1, plain C, 16 trig-segment calls
(`--patch` list in `s29_f1a92_patch.txt`). `s29_f1957` (315 bytes)
❌ not counted: attempt 3 is byte-exact except ONE site at 0x1a85 —
compiled far call `9a 9c 08 49 0e` vs the original's TLINK-converted
`0e e8 13 ee` (302-byte common prefix, 9-byte common suffix, parent
verified). A db-spelled tail can't finish it: **an asm block's mere
presence in a live range demotes register candidates**, even naming
nothing. Recorded separately as matched-modulo-TLINK-conversion
(extended tally 88 / 16,730) pending a ruling on the standard.
Also corrected: the f89c TLINK caller is f1957, not f1a92. Full
detail: SPIKE-NOTES.md Phase 42.

**Total: 87 functions, 16,415 bytes.**

## Phase 43 — seg #29: f1d2a, f1e57, f1fbf matched (2026-11-29)

`s29_f1d2a` (301 bytes, file 0x127ba) ✅ attempt 1, plain C,
`--patch 0468:00bb,0468:00bb,1189:0265` + f420's exact 14-ref
clip-rect `--dgroup` list. `s29_f1e57` (360 bytes, file 0x128e7) ✅
attempt 2, plain C, `--patch 0468:00bb ×6,1189:03dc`; `s29_f1fbf`
(360 bytes, file 0x12a4f) ✅ attempt 2 — exact twin, same source,
final callee `1189:0516`. Lesson: sibling ternaries in one function
can be shaped differently (width ternary carries arithmetic in its
branches; height ternary is a raw min with arithmetic factored
after, false value hB−1) — read each branch's bytes individually.
Full detail: SPIKE-NOTES.md Phase 43.

**Total: 90 functions, 17,436 bytes.**

## Phase 44 — seg #29: f2127, f224f, f226f matched (2026-11-29)

`s29_f2127` (296 bytes, file 0x12bb7) ✅ attempt 1, plain C,
`--patch 0468:00bb,0468:00bb,1189:0561 ×5`. `s29_f224f` (32 bytes,
file 0x12cdf) ✅ attempt 3 and `s29_f226f` (51 bytes, file 0x12cff)
✅ attempt 4 — both all-asm wrappers (f81b pattern) with their
TLINK calls to f22a2 db-spelled, no options. Lessons: BCC's inline
asm reg-reg encodings differ from its C codegen (db-spell ambiguous
forms); asm has no usable internal labels (db-spell short jumps);
naming registers in asm steers/demotes C allocation — plain params
+ one whole-body asm block is the reliable wrapper shape. Full
detail: SPIKE-NOTES.md Phase 44.

**Total: 93 functions, 17,815 bytes.**

## Phase 45 — seg #29: f22a2, f23ba, f2493 matched (2026-11-29)

All three ✅ attempt 1. `s29_f22a2` (280 bytes, file 0x12d32),
`--patch 1189:04a0,1189:0469`; `s29_f23ba` (217 bytes, file
0x12e4a), `--patch 0468:00bb,0468:00bb,1189:062d,1189:0583`;
`s29_f2493` (117 bytes, file 0x12f23), `--patch
0000:3009,05f2:0146,0468:00fb,0468:00fb --dgroup
9b56,98f4,9adc,98f4,9adc,9adc`. Lessons: byte-sized locals pack
byte-exact in declaration order (cumulative-size allocation); a
memory-only asm block in a dead-end branch does NOT demote register
caching — the Phase 42 hazard is asm tails on the main path with
registers live across them. Full detail: SPIKE-NOTES.md Phase 45.

**Total: 96 functions, 18,429 bytes.**

## Phase 46 — seg #29: f2508, f2676, f27e9 matched (2026-11-29)

All three ✅. `s29_f27e9` (22 bytes, file 0x13279) attempt 1;
`s29_f2676` (371 bytes, file 0x13106) attempt 3; `s29_f2508` (366
bytes, file 0x12f98) attempt 4 (options in the winning sources /
SPIKE-NOTES). New mechanisms: **callee-clean `pascal` library
calls** reproduce no-cleanup far calls byte-exactly (swapped arg
order, long args push high-word-first); register-local SI/DI
assignment follows `register` declaration order; long-compare
constants must be read per-word (`> 65536L`, not `> 1L`); a
variable BCC won't cache can be eliminated and spelled in asm.
Full detail: SPIKE-NOTES.md Phase 46.

**Total: 99 functions, 19,188 bytes.**

## Phase 47 — seg #29 COMPLETE (2026-11-29)

`s29_f27ff` (24 bytes, file 0x1328f), `s29_f2817` (143 bytes, file
0x132a7), `s29_f28a6` (24 bytes, file 0x13336) — all ✅ attempt 1
(options in the winning sources / SPIKE-NOTES). The 0x0–0x9 head
fragment is s28_f4f1's tail showing through a 10-byte segment
overlap (seg #29 minoff = 0xa) — full analysis in
`seg29_head_fragment.md`. **Seg #29's live range is fully accounted
for** (only f1957 remains, parked at matched-modulo-TLINK).

**Total: 102 functions, 19,379 bytes.**

## Phase 48 — seg #30 COMPLETE (2026-11-29)

`s30_f16` (565 bytes, file 0x13356) and `s30_f24b` (746 bytes, file
0x1358b) — both ✅ probe-matches, attempt 1, pure-asm transcriptions
(verifiers `probe_s30_f16.py` / `probe_s30_f24b.py`). VGA planar
compressed-sprite blitters; params live in CS statics in the minoff
gap. Boundary lesson: linear sweeps hide out-of-line tail blocks —
jump-target analysis decides boundaries. Map:
`seg30_structure.md`. Seg #30 has no other surface.

**Total: 104 functions, 20,690 bytes.**

## Phase 49 — seg #31 COMPLETE (2026-11-29)

`s31_f14` (801 bytes, file 0x13884) and `s31_f335` (753 bytes, file
0x13ba5) — both ✅ probe-matches, attempt 1, pure-asm transcriptions
(verifiers `probe_s31_f14.py` / `probe_s31_f335.py`). EMS-aware
blitter siblings of seg #30's pair. Lesson: a same-segment function
with no far caller anywhere is probably TLINK-called by a sibling —
scan for `0e e8` before theorising overlays. Map:
`seg31_structure.md`. Seg #31 has no other surface.

**Total: 106 functions, 22,244 bytes.**

## Phase 50 — seg #32: f6, f4a, ff4 matched (2026-11-29)

`s32_f6` (66 bytes, file 0x13e96) ✅ plain match.py, no options;
`s32_f4a` (164 bytes, file 0x13eda) ✅ probe-match, no options;
`s32_ff4` (363 bytes, file 0x13f84) ✅ probe-match, DGROUP
229c,229c. All attempt 1, pure-asm transcriptions of the blitter
family. Lessons: inter-function zero gaps are the NEXT function's
CS statics (analyse ownership segment-wide); a function ending in
the full epilogue needs no probe — BCC's appended `5d cb` completes
it. Full detail: SPIKE-NOTES.md Phase 50.

**Total: 109 functions, 22,837 bytes.**

## Phase 51 — seg #32: f265, f3dc, f427 matched (2026-11-29)

`s32_f265` (375 bytes, file 0x140f5) ✅ probe-match, DGROUP 235c;
`s32_f3dc` (75 bytes, file 0x1426c) ✅ plain match.py, no options;
`s32_f427` (66 bytes, file 0x142b7) ✅ plain match.py, no options.
All pure-asm transcriptions. Lessons: naming SI/DI in text asm —
even memory forms — makes BCC emit its own save pair (db-spell
them all); two loop heads can sit 5 bytes apart with different
reload behaviour — read each branch displacement individually.
Full detail: SPIKE-NOTES.md Phase 51.

**Total: 112 functions, 23,353 bytes.**

## Phase 52 — seg #32: f469, f4a0, f516 matched (2026-11-29)

All three ✅ attempt 1, no options. `s32_f469` (55 bytes, file
0x142f9) and `s32_f516` (75 bytes, file 0x143a6) plain match.py;
`s32_f4a0` (118 bytes, file 0x14330) probe-match — the two-epilogue
variant of the frame-patch pattern (spell both epilogues via db,
strip BCC's appended suffix). Full detail: SPIKE-NOTES.md Phase 52.

**Total: 115 functions, 23,601 bytes.**

## Phase 53 — seg #32: f561, f583, f62d matched (2026-11-29)

All three ✅ plain match.py, no options. `s32_f561` (28 bytes,
file 0x143f1) attempt 1; `s32_f583` (170 bytes, file 0x14413) and
`s32_f62d` (200 bytes, file 0x144bd) attempt 2. f62d's span tail
(258 bytes) is a data table, not code. New frame variant: BCC
eliminates asm-only C locals — db-spell `83 ec N` / `8b e5` in the
body and let BCC append `5d cb`. Full detail: SPIKE-NOTES.md
Phase 53.

**Total: 118 functions, 23,999 bytes.**

## Phase 54 — seg #32 COMPLETE; seg #34 opened (2026-11-29)

`s32_f7f7` (112 bytes, file 0x14687) ✅ `--patch 0b9f:00d7,0804:04cd`
— **seg #32 fully accounted** (13/13 functions + statics + table).
Seg #34's head (0x6–0x6d) is a 26-record data table (map:
`seg34_structure.md`). Matched in seg #34: `s34_f6e` (68, file
0x14eee), `s34_fb2` (90, file 0x14f32), and four frameless siblings
from fb2's span via `probe_s34_cluster.py` — f10c (11), f117 (11),
f122 (38), f148 (32). All no-options. Lesson: db-spell `83`-form
ALU-imm8 ops (text asm emits the `81` form). Full detail:
SPIKE-NOTES.md Phase 54.

**Total: 125 functions, 24,361 bytes.**

## Phase 55 — seg #34: 12 functions matched (2026-11-29)

Framed ✅ plain match.py, no options: `s34_f168` (150 bytes, file
0x14fe8), `s34_f672` (43, file 0x154f2), `s34_f69d` (22, file
0x1551d). Frameless siblings ✅ via `probe_s34_span55.py`: f1fe
(14), f20c (72), f254 (53), f289 (53), f6b3 (11), f6be (11), f6c9
(11), f6d4 (17), f6e5 (17). Lessons: a mid-function epilogue's
`5d cb` must be db-spelled (BCC appends nothing there); inline asm
memory pushes need `push word ptr`. Full detail: SPIKE-NOTES.md
Phase 55.

**Total: 137 functions, 24,835 bytes.**

## Phase 56 — seg #34: f2be span complete, 8 functions (2026-11-29)

`s34_f2be` (224 bytes, file 0x1513e) ✅ plain match.py, no options
— a registered mouse callback with no caller in the image. Via
`probe_s34_span56.py`: f39e (24), f3b6 (18), f3c8 (21), f3dd (32),
f3fd (607 — consumes the cs:0x6 head table), f65c (11), f667 (11).
The 948-byte span tiles exactly. Lessons: sibling push order
varies inside a cluster (read each entry raw); db-spelling every
branch displacement verbatim makes huge cmp chains one-attempt
matches. Full detail: SPIKE-NOTES.md Phase 56.

**Total: 145 functions, 25,783 bytes.**

## Phase 57 — seg #34: f6f6, f714, f74e matched (2026-11-29)

All three ✅ attempt 1, plain match.py, no options: `s34_f6f6`
(30 bytes, file 0x15576), `s34_f714` (58, file 0x15594),
`s34_f74e` (211, file 0x155ce). Each span held exactly one
function. Lesson: a ref's world is decided by which DS is live at
that instruction, not the offset's size. Full detail:
SPIKE-NOTES.md Phase 57.

**Total: 148 functions, 26,082 bytes.**

## Phase 58 — seg #34: f821, f8ff, f9b6, f9d1 matched (2026-11-29)

All four ✅ attempt 1, no options: `s34_f821` (222 bytes, file
0x156a1), `s34_f8ff` (183, file 0x1577f), frameless `s34_f9b6`
(27, file 0x15836, via `probe_s34_span58.py`), `s34_f9d1` (144,
file 0x15851). Lesson: sibling variation is arithmetic too
(`1 − x` vs `x`, different buffers) — read each sibling raw.
Full detail: SPIKE-NOTES.md Phase 58.

**Total: 152 functions, 26,658 bytes.**

## Phase 59 — seg #34: fa61, faf5, fb7a matched (2026-11-29)

All three ✅ attempt 1, plain match.py, no options: `s34_fa61`
(148 bytes, file 0x158e1), `s34_faf5` (133, file 0x15975),
`s34_fb7a` (38, file 0x159fa). fa61/faf5 are census-invisible
framed entries (no caller in the load image). Full detail:
SPIKE-NOTES.md Phase 59.

**Total: 155 functions, 26,977 bytes.**

## Phase 60 — seg #34 COMPLETE (2026-11-29)

`s34_fba0` (38 bytes, file 0x15a20), `s34_fbc6` (209, file
0x15a46), `s34_fc97` (213, file 0x15b17) — all ✅ attempt 1, plain
match.py, no options. **Seg #34 fully accounted**: 39 functions /
3,326 code bytes + 104-byte head table + 6-byte overlap = maxoff
0xd6c, all matched (Phases 54–60). Full detail: SPIKE-NOTES.md
Phase 60.

**Total: 158 functions, 27,437 bytes.**

## Phase 61 — seg #36: f4 matched (2026-11-29)

`s36_f4` (926 bytes, file 0x1d814) ✅ attempt 1 — plain C with 13
asm-spelled TLINK calls; 15 `--patch` targets + 37 `--dgroup`
values in the source header. **Correction**: BCC -O0 local
allocation is pure declaration order (probe-settled), superseding
Phase 30's scalars-first note. Segment map: `seg36_structure.md`.
Full detail: SPIKE-NOTES.md Phase 61.

**Total: 159 functions, 28,363 bytes.**

## Phase 62 — seg #36: f3a2 matched (2026-11-29)

`s36_f3a2` (1,040 bytes, file 0x1dbb2) ✅ attempt 2 — plain C, no
asm, 35 `--patch` targets (list in the source header). Lessons:
BCC cross-jumps shared call sites itself (patch list follows
placeholder address order, not written statements); mirrored
blocks aren't textual mirrors — read each call's pushes. Full
detail: SPIKE-NOTES.md Phase 62.

**Total: 160 functions, 29,403 bytes.**

## Phase 63 — seg #36 COMPLETE (2026-11-29)

`s36_f7b2` (184 bytes, file 0x1dfc2) ✅ attempt 2, `--patch
0468:00a7,0000:02c8 ×3 --dgroup 9ae6,9ae6,9ae6`. **Seg #36 fully
accounted**: f4 (926) + f3a2 (1,040) + f7b2 (184) + 4-byte overlap
fragment = maxoff 0x86a. Lesson: declaring both DI contestants
`register` in the desired order fixes a contested allocation.
Full detail: SPIKE-NOTES.md Phase 63.

**Total: 161 functions, 29,587 bytes.**

## Phase 64 — seg #39: fe, f13e matched (2026-11-29)

`s39_fe` (304 bytes, file 0x208be) ✅ attempt 1 — `pascal`
declaration reproduces the `retf 8` ending natively (match the
uppercase PUBDEF name); `s39_f13e` (83, file 0x209ee) ✅ attempt 1.
Both no-options, db-spelled asm. Seg #39 is the VROOM overlay
manager (no far callers; entered via interrupt vector). Map:
`seg39_structure.md`. Full detail: SPIKE-NOTES.md Phase 64.

**Total: 163 functions, 29,974 bytes.**

## Phase 65 — seg #39: f191 span complete, 13 units (2026-11-29)

`s39_f191` (34 bytes, file 0x20a41) ✅ plain match.py; 12 frameless
near helpers ✅ via `probe_s39_f191span.py` (f1b3 12, f1bf 69,
f204 93, f261 40, f289 16, f299 128, f319 192, f3d9 13, f3e6 57,
f41f 69, f464 96, f4c4 46) — all attempt 1, no options. The span
tiles exactly (865 bytes). Lesson: call censuses undercount
entries — tiling + ret-termination proves caller-less units.
Full detail: SPIKE-NOTES.md Phase 65.

**Total: 176 functions, 30,839 bytes.**

## Phase 66 — seg #39: f4f2 span complete, 16 units (2026-11-29)

All ✅ via `probe_s39_f4f2span.py` (f4f2 attempt 2, rest attempt
1, no options): f4f2 (102 bytes, iret ending), f558 (74), f5a2
(123), f61d (24), f635 (59), f670 (63), f691 (30, shared tail),
f6af (51), f6e2 (81), f733 (30), f751 (12), f75d (38), f783 (28),
f79f (12), f7ab (24), f7c3 (54). Span tiles exactly (775 bytes;
f691's overlap counted once). Lessons: frame-patch has per-ending
variants; a unit's end follows branch targets past its first ret.
Full detail: SPIKE-NOTES.md Phase 66.

**Total: 192 functions, 31,614 bytes.**

## Phase 67 — seg #39 COMPLETE (2026-11-29)

`s39_f7f9` (152 bytes, file 0x210a9) and `s39_f891` (88, file
0x21141) ✅ plain match.py; frameless `s39_f8e9` (91) and two
1-byte ret stubs (f944/f945) ✅ via `probe_s39_f891span.py` — all
attempt 1, no options. **Seg #39 fully accounted**: 36 code units
+ head data + overlap = maxoff 0x946, all matched (Phases 64–67).
Full detail: SPIKE-NOTES.md Phase 67.

**Total: 197 functions, 31,947 bytes.**

## Phase 68 — seg #38 opened; SESSION END (2026-11-29)

`s38_fe` (191 bytes, file 0x1f97e) ✅ attempt 3 and `s38_fb1a`
(55, file 0x2048a) ✅ attempt 4 (options in the winning sources /
SPIKE-NOTES). `s38_fad2` (72 bytes) ❌ PARKED after 4 attempts —
a lone-je gate + fall-through body resisted all standard C
shapes; best attempt differs only by a threaded exit jump.
Lessons: unsigned subtraction compiles as `sub ax,const` (signed
as `add ax,-const`); far-pointer args masquerade as two int words.

**Session total (Phases 21–68): 199 functions, 32,193 bytes**
(extended tally incl. modulo-TLINK f1957: 200 / 32,508).
Segments completed this session: #24, #25 framed, #27, #28, #29,
#30, #31, #32, #34, #36, #39. Full detail: SPIKE-NOTES.md.

**Total: 199 functions, 32,193 bytes.**

## Phase 69 — seg #38: fb51, fbb5, fc7b matched (2026-11-29, extra session)

All attempt 1 EXACT (winning sources + options in SPIKE-NOTES
Phase 69). fc7b's current-DS call is one asm block with a db
far-call placeholder (fe99 pattern).

**Total: 202 functions, 32,401 bytes.**

## Phase 70 — seg #38: fbe9, fcb3, fe6c matched (2026-11-29, extra session)

fbe9 (146) and fcb3 (119) attempt 1 EXACT. fcb3's TLINK calls to
fbe9 are db-spelled `0e e8` with NO nop — third nop-placement
variant. fe6c (215 = 181 + 34-byte switch table) attempt 2 under
the extended self-segment standard (`verify_s38_fe6c.py`).
Lesson: BCC does not pool identical string literals — use named
global char arrays so identical case bodies fold.

**Total: 205 functions, 32,881 bytes.**

## Phase 71 — seg #38: fd2a matched (2026-11-29, extra session)

`s38_fd2a` (322, file 0x2069a) ✅ attempt 4 EXACT. Lessons:
shared return blocks masquerade as loop heads (check the target
block before assuming a loop); `goto` emits distance-sized jumps
while loop keywords emit islands/thunks; match branch sense to
the original's je/jne layout.

**Total: 206 functions, 33,203 bytes.**

## Phase 72 — seg #38: f775 matched (2026-11-29, extra session)

`s38_f775` (861, file 0x200e5) ✅ attempt 7 EXACT; 31 far calls +
63 DGROUP values, lists reproducible from `s38_f775_dis.txt`.
Same-seg calls asm-db-spelled with original displacements
(nop-before variant for fe6c/fbe9, none for fe). Lessons:
assignment-in-condition compares AX directly; condition-carrying
while loops rotate; shared cleanup pops need asm spelling + one
explicit pop + nested ifs; single-use results inline; a shared
tail call is written once after the if/else.

**Total: 207 functions, 34,064 bytes.**

## Phase 73 — seg #38: fcd PARKED; segs #37/#35 scoped (2026-11-29, extra session)

`s38_fcd` (1,704) ❌ PARKED after 10 attempts — blockers in
SPIKE-NOTES Phase 73 and appended to `s38_fcd_dis.txt` (DI
allocation for the cd2 result; LXLSH-vs-word-shift reduction;
one unisolated extra DGROUP fixup; head relay islands).
Seg #38 is complete except parked fad2 (72) and fcd (1,704).

Seg #37 (0x1ba7) scoped: hand-written ASM module (event/message
dispatcher + thunk field), NOT BCC C — PARKED as a whole segment
(`seg37_structure.md`). Seg #35 (0x135e) scoped: BCC C, ~31 KB,
67 prologues — the largest remaining C surface
(`seg35_structure.md`, `seg35.bin`, `s35_dis.txt`).

**Total: 207 functions, 34,064 bytes** (extended tally incl.
modulo-TLINK f1957: 208 / 34,379 — f1957 stays extended-only
under the author's strict ruling; headline is the strict number).

## Wednesday session 2026-12-02 (Phases 91–106) — seg #35 COMPLETE

**Scoreboard: 274 functions, 65,848 bytes** (extended tally 275 / 66,163 with s29_f1957 extended-only). SegInfo #35 is now FULLY matched — all 67 prologue spans. This session's 14 matches (all seg #35, each verified by a fresh verifier run by both the worker and the parent): s35_f7918 (475 B, verify_s35_f7918.py), s35_f53d6 (620 B, attempt6, verify_s35_f53d6.py), s35_f2a2f (934 B, verify_s35_f2a2f.py), s35_f232a (759 B, verify_s35_f232a.py), s35_f2621 (1,038 B, verify_s35_f2621.py), s35_fdb2 (1,096 B, verify_s35_fdb2.py), s35_f90c (1,190 B, zero diff bytes, verify_s35_f90c.py), s35_f000c (2,250 B, attempt13, verify_s35_f000c.py), s35_f4932 (2,724 B, attempt8, verify_s35_f4932.py), s35_f11fa (3,500 B, zero diff bytes, verify_s35_f11fa.py), s35_f5c14 (3,531 B, attempt13, verify_s35_f5c14.py), s35_f69df (3,897 B, verify_s35_f69df.py), s35_f2dd5 (707 B, attempt10, verify_s35_f2dd5.py), s35_f564d (1,061 B, attempt10, verify_s35_f564d.py).

New mechanisms banked this session (full detail in SPIKE-NOTES.md Phases 91–106):
- **Switch dispatch materializes a far-field value in AX** — `switch (tbl[i].f)` with `case 0:` reproduces the load + `or ax,ax` zero-test that every if-condition form folds to `cmp word es:[bx+disp],0` (f2dd5).
- **Goto into a do-while** (`goto Linc; do { body; Linc: i++; } while (…)`) reproduces a loop whose entry jump targets the increment instead of the test, at zero size cost (f564d).
- **Negated if with swapped branches**: a one-call then-branch duplicating the else's tail makes BCC jump INTO the tail (shared, unfolded) where the positive form duplicates or folds (f5c14 case 10).
- **Register local outranks register param for SI**: plain param + register locals in declaration order; the first local's init assignment is the original's entry load (f69df).
- **Multi-arg calls evaluate right-to-left** (`C(B(), A(), v)` = push v; call A; push ax; call B; push ax; call C; add sp,6) — not nested calls (f4932).
- **Shared-tail nesting level determines relay targets**: move the tail to the original's level or its dead relay points at the wrong label (f000c).
- Ternary flag assignment materializes through AX (−2 B/site vs direct-store if/else); `flagB = (i < found) ? 0 : 1` is NOT the direct-store form — use the swapped plain if/else (f4932).

## Wednesday session 2026-12-02 (Phases 107–166) — 19 more segments complete, seg #17 opened

**Scoreboard: 434 functions, 89,230 bytes** (extended tally 435 / 89,545 with s29_f1957 extended-only). Session total: +160 functions, +23,382 bytes over Phases 107–166 (the full Wednesday run, Phases 91–166, is +174 / +47,164). Every match below was verified by the worker's fresh run AND independently re-verified by the parent (all EXACT MATCH, exit 0).

Segments completed in this stretch (sources in harness/ as attemptN_sNN_f<off>.c; per-span originals sNN_f<off>_orig.bin; segment extractions segNN.bin + segNN_structure.md):

- **#26** (Phases 107–109, 8 fns, 688 B): f19b, f25b, f28b, f06e, f119, f0c1, f00b, f1d0 — all attempt 1, plain match.py --patch.
- **#21** (110–112, 7 fns, 1,700 B): f371, f608, f34 (verify_s21_f34.py), f2ae, f94, f178, f3f7 — VGA/DAC, --dgroup lists.
- **#2** (113–114, 5 fns, 257 B): f00a, f020, f0fb, f030, f0a4 — verify_s02_*.py frame-patch verifiers.
- **#18** (115–117, 7 fns, 1,102 B): f357, f3ac, f1b6, f70, f22a (attempt 2), h2d9 (attempt 2, verify_s18_h2d9.py), h400 (verify_s18_h400.py).
- **#7** (118–121, 10 fns, 285 B): f0bb, f0a7, f0e6 (attempt 3), f0fb, f0cd (attempt 2), f110, f044, f063, f080, f00c — db-spell every SI/DI instruction.
- **#15** (122, 1 fn, 68 B): f008 (verify_s15_f008.py).
- **#16** (123–126, 9 fns, 2,135 B): f389, f4cd (frame-patch verifiers), f124 (attempt 2), f020, f15e, f267, f3c0, f703, f506 (whole-body transcription via verify_s16_p124.py family).
- **#6** (127–129, 8 spans, 220 B): f000, f07a, f0aa (verify_s06_*.py frame-patch), f05c (frame-patch), f033, f006 (framed asm body), f083, f0b3 (frame-patch; caller-less work bodies matched as spans).
- **#4** (130, 2 fns, 162 B): f088 (verify_s04_f088.py), f008 (attempt 2 — verify_s04_f008.py defaults to attempt1; always pass the winning source).
- **#11** (131–132, 5 fns, 248 B): f0f6, f0e0 (attempt 2) — pseudoregister C, --dgroup 98f0; f082 (attempt 2, verify_s11_f082.py), f0b1 (verify_s11_f0b1.py), f00b (attempt 3, verify_s11_f00b.py — defaults to attempt2; pass attempt3).
- **#9** (133–135A, 7 fns, 276 B): f022, f002, f0b5, f036, f05f, f088, f0dd — one-shot transcription family.
- **#3** (135B–137, 8 spans, 412 B): f069 (attempt 2, verify_s03_f069.py), f078 (attempt 2), f17b, f144, f0f6, f00f, f08e, f00c (verify_s03_f00c.py — frame-patch iret variant).
- **#5** (138–139A, 4 fns, 534 B): f208, f141 (plain C), f16d (attempt 2), f00a (attempt 3 — transcription closes the TLINK tail).
- **#12** (139B–142, 11 fns, 644 B): f244, f05e, f07a, f006 (frame-patch verifiers), f12c, f096, f0f6, f24f, f0ba, f146, f1c5 (transcription).
- **#8** (143–148, 17 fns, 1,433 B): f009, f014, f48a, f438, f20f, f23d, f405 (plain C); f45b (attempt 2), f17b, f1c5 (plain C); f01f (attempt 2), f056, f092 (attempt 2), f0dc, f26b, f334, f4ab (transcription).
- **#14** (149–153, 15 fns, 2,189 B): f21c, f1c5, f60a, f66b, f239 (plain C); f2b5 (attempt 2, plain C); f2f3, f31b, f0a8, f6e3, f00b, f757, f102, f344 (transcription); f812 (attempt 2, transcription — CS-table switch).
- **#1** (154–155, 5 fns, 3,407 B): fd78 (plain C); fc26 (attempt 3), f4e7, f009 (1,133 B), f7a4 (1,154 B) — transcription.
- **#19** (156–160, 13 fns, 3,557 B): fae7, fbd0, fbaa, faf2, fb36 (plain C); fbf1 (attempt 2, plain C — CMP direction flip); f966, f1a2, f9b9, f00e, fc3c, f2a2, f5b5 (transcription).
- **#10** (161–165, 15 fns, 4,020 B): f006, f022, f03f, f05c, f07e, f0a1, f0c4, f0e1, f0ff, ff9e, fe0d, fc3b, f954, f11d, f4ec — all mechanical transcription, attempt 1.
- **#17 opened** (166, 3 of 59 fns, 46 B): f00e8, f1012 (plain C), f0915 (transcription). Inventory in seg17_structure.md; 56 functions remain.

New mechanisms banked this stretch (full detail in SPIKE-NOTES.md Phases 107–166):

- **Mechanical full-body db transcription is the default for plain-C killers** — generate db lines from the orig bin, strip the standard `55 8b ec` / `5d cb` frame, BCC re-supplies both. First-compile at every size to 1,154 B. Killers: TLINK near calls, CS jump-table switches, cross-statement constant folds (−3 B each), anomalous 1-arg helper calls, if/else cleanup dedup (−4 B).
- **BCC deduplicates identical call cleanups across if/else arms** (fc26): alias externs defeat the whole-call merge but not the cleanup dedup.
- **Comparison direction selects the CMP encoding** (fbf1): 39 /r (memory-side first) vs 3b /r — flip the written comparison when a guard is off by that one byte.
- **`return f(args);` as the last statement costs +2 B** (f2b5): statement call + fall off the end; guard `return 0` chains are free (shared fail block, f239).
- **Frame-patch family**: frameless retf (strip prefix, suffix → cb), iret variant (strip both, append nothing), twin-exit frameless (first exit's cb db-spelled mid-body); framed functions can also db-bake DGROUP moffs (no --dgroup list needed).
- **Pseudoregister C** matches tiny DOS helpers (`_AH/_BX` in statement order, `asm int 0x21` for geninterrupt); a repeated DGROUP offset is listed once per reference in --dgroup; a DGROUP fixup-count mismatch is an early code-motion signal.
- **Process rules**: match.py/verifier runs must be serialized (shared work/FUNC.OBJ); verifier scripts take the source as argv[1] and may default to an earlier attempt — always re-run with the winning attempt filename; segment file offsets must be verified two ways (three brief-supplied offsets this session had arithmetic slips).
