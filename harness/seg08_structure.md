# SegInfo #8 — seg 0x047a, ORION.EXE resident CODE

- File offset: **28064 (0x6da0)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x047a = 28064;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 28064. Agree.
- Size: maxoff 0x05a2 = **1442 bytes** (extracted length = maxoff, the project convention). minoff 0x0009.
- Extracted to `seg08.bin`; disassembly in `seg08_dis.txt` (objdump -m i8086).
- Sanity check: raw far-call census over the load image finds call sites to
  047a:00dc (×24), 047a:017b (×4), 047a:01c5 (×5), 047a:0405 (×7),
  047a:0438 (×25) — every target lands exactly on a `55 8b ec` prologue below.
  (The remaining entries are reached via TLINK near calls within the segment
  or from overlay code, the usual pattern for these RTL modules.)

## Characterization
Borland RTL far-heap/EMS bookkeeping module paired with seg #7's far-memory
accessors (calls 0468:00bb / 0468:00fb / 0468:0080 with the 0x12fa/0x4ecf
signature words): a DGROUP word-swap pair around globals 0x1f8c/0x8d1a,
block-size accounting helpers maintaining a 32-bit total at DGROUP
0x98d4/0x98d6 via the seg #0 long helpers (0000:06c6 shift, 0000:1565
compare), two small 32-bit helpers (f438, f45b), a registration routine
(f48a), and a large switch-driven message formatter (f4ab) built on the
seg #0 sprintf/strcat placeholders (0000:3009 / 0000:2673 / 0000:2fa1).

## Span inventory (contiguous: 9 + 11 + 11 + 55 + 60 + 74 + 159 + 74 + 74 + 46 + 46 + 201 + 209 + 51 + 35 + 47 + 33 + 247 = 1442)
- **0x000–0x008 (9 B)** — tail fragment of a seg #7 function
  (`stosw; mov ax,[bp+0xc]; stosw; pop di; pop es; pop bp; retf`).
  Not a function (minoff = 0x0009).
- **0x009 (11 B) f009** — framed far, no params: DGROUP [0x8d1a] = [0x1f8c]
  (`a1 8c 1f; a3 1a 8d` moffs copy).
- **0x014 (11 B) f014** — framed far, no params: the inverse swap,
  DGROUP [0x1f8c] = [0x8d1a].
- **0x01f (55 B) f01f** — framed far, 1 word param in SI: if param > 0xab8,
  TLINK-calls f092 with param − 0xbb8 + 0x100; then stores param + 0x100 to
  both DGROUP [0x1f8c] and [0x8d1a].
- **0x056 (60 B) f056** — framed far, 1 param, 1 word local: computes
  0xbb8 − [0x1f8c]; if param exceeds it, TLINK-calls f092; advances
  DGROUP [0x1f8c] by param.
- **0x092 (74 B) f092** — framed far, 1 param: string builder — sprintf
  (0000:3009) into DGROUP 0x8d1c buffer from format at 0x1f8e, appends the
  param string via 0000:2673, strcat (0000:2fa1) with 0x1fac, then calls
  seg #5's 0439:0141.
- **0x0dc (159 B) f0dc** — framed far, 1 param in SI, 1 word local:
  size accounting — (param << 4) + 0x10 via seg #0 long helpers, stored to
  DGROUP 0x98d4/0x98d6; if the total was zero, TLINK-calls f4ab(1, param);
  then registers four blocks with seg #7's 0468:00fb (sizes 4/6/8 and
  (1, 0xa)) under the 0x12fa/0x4ecf signatures and calls seg #5's
  0439:0208 watermark updater; returns ++DGROUP[0x98d6]-derived local.
  24 far-call sites.
- **0x17b (74 B) f17b** — framed far, 1 param, 1 word local: same
  (param << 4) + 0x10 accounting into 0x98d4/0x98d6; returns 0 if the
  total is zero, else the incremented count after calling 0439:0208.
- **0x1c5 (74 B) f1c5** — framed far: byte-twin of f17b (same shape,
  same accounting, same exits).
- **0x20f (46 B) f20f** — framed far, 1 param in SI, 1 word local:
  local = 0468:00bb(0xa, param); then 0468:00fb(local, 0xe, param).
- **0x23d (46 B) f23d** — framed far: twin of f20f with the two size
  constants swapped (0xe first, then 0xa).
- **0x26b (201 B) f26b** — framed far, 2 params, 1 word local, SI/DI:
  range/register routine — derives SI+1/DI+1 bounds, queries 0468:00bb
  and 0468:0080, conditionally TLINK-calls f4ab, then a battery of
  0468:00fb registrations (0x12fa/4, 0x4ecf/6, 8, (1,0xa), (1,0xe));
  returns DI+1.
- **0x334 (209 B) f334** — framed far, 2 params, 1 word local, SI/DI:
  sibling of f26b — queries 0468:0080, conditionally calls f4ab, compares
  against f405(param), more 0468:00bb/00fb traffic; returns local+1.
- **0x405 (51 B) f405** — framed far, 1 param in SI, 1 word local:
  returns 0468:00bb(8, param) − 0468:00bb(0xa, param). 7 far-call sites.
- **0x438 (35 B) f438** — framed far, 1 param, 3 word locals: copies the
  param into two locals, zeroes the third; returns the param in DX:AX
  form (DX = local2, AX = local3). 25 far-call sites.
- **0x45b (47 B) f45b** — framed far, 2 params, 4 word locals: 32-bit
  add — returns (param1 + param2) as a long in DX:AX via adc.
- **0x48a (33 B) f48a** — framed far, 1 param: DGROUP [0x98d6] = param − 1;
  DGROUP [0x98d4] = 4; calls seg #0 helper 0000:145b with
  ([0x98d6], [0x98d4]) pushed in that order.
- **0x4ab (247 B) f4ab** — framed far, 2 params, 0x8c locals, SI = param2:
  switch on param1 (1/2/3/default) building a message in a stack buffer
  from DGROUP format strings (0x1fb3, 0x1fe5, 0x1fea, 0x1ff2, 0x2003,
  0x201a, 0x2026) via sprintf/strcat placeholders, then calls seg #5's
  0439:0141 with the buffer.

## Phase 143 results
- **f009 (11 B) ✅ EXACT MATCH, attempt 1** — plain C
  (`attempt1_s08_f009.c`, `--dgroup 1f8c,8d1a`): `g_8d1a = g_1f8c;`
  compiles to the exact a1/a3 moffs pair.
- **f014 (11 B) ✅ EXACT MATCH, attempt 1** — plain C
  (`attempt1_s08_f014.c`, `--dgroup 8d1a,1f8c`): the inverse assignment.
- **f48a (33 B) ✅ EXACT MATCH, attempt 1** — plain C
  (`attempt1_s08_f48a.c`, `--patch 0000:145b --dgroup 98d6,98d4,98d6,98d4`):
  `cnt = n - 1; sz = 4; helper(sz, cnt);` — BCC pushes both globals
  directly (ff 36) and cleans up with pop cx ×2, exactly as the original.
- Remaining for future phases: f01f (55 B), f056 (60 B), f092 (74 B),
  f0dc (159 B), f17b (74 B), f1c5 (74 B), f20f (46 B), f23d (46 B),
  f26b (201 B), f334 (209 B), f405 (51 B), f438 (35 B), f45b (47 B),
  f4ab (247 B).
