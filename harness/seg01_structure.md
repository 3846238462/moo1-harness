# SegInfo #1 — seg 0x0329, ORION.EXE resident CODE

- File offset: **22672 (0x5890)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x0329 = 9728 + 12944 = 22672;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 22672. Agree.
- Size: maxoff 0x0dc9 = **3529 bytes** (extracted length = maxoff, the project convention). minoff 0x0009.
- Extracted to `seg01.bin`; disassembly in `seg01_dis.txt` (objdump -m i8086, Intel syntax).
  Note: objdump's linear sweep desyncs by one byte across the CS data block at
  0x476–0x4e6, so f4e7's listing in seg01_dis.txt is misaligned; its true
  bytes start at 0x4e7 (`55 8b ec 83 ec 02 56 …`).
- Sanity check: a raw far-call census over the load image finds one call site
  to 0329:0009, landing exactly on f009's `55 8b ec` prologue at minoff. The
  other entries are reached via TLINK near calls / overlay stubs, the usual
  pattern. (One apparent near-call target at 0x14c is a false positive — the
  `e8` byte of `mov WORD PTR [bp-0x18],0xffff` inside f009.)

## Characterization
A mixed game module: a data-file loader with per-type dispatch (f009), a
config/block-registration init routine (f4e7), a big screen-setup routine
(f7a4) and the status-icon redraw (fc26) that cycles the shared DGROUP state
words 0x296 / 0x3460 / 0x3496, plus a small overlay-dispatch helper (fd78).

## Span inventory (contiguous: 9 + 1133 + 113 + 701 + 1154 + 338 + 81 = 3529)
- **0x000–0x008 (9 B)** — tail fragment of a predecessor function
  (`pop ds; mov ds,ax; nop; push cs; call …; retf`). Not a function (minoff = 0x0009).
- **0x009 (1133 B) f009** — framed far, 1 param (in SI), 0x72 B locals:
  data-file loader — seg #4 find-first helper 042f:0008 on a DGROUP name
  (0x29a), seg #5 fatal-error exit 0439:0141 on failure, seg #0 string
  helpers (0000:21ab et al.), and a multi-way switch whose CS jump tables
  live in the data block at 0x476. Not attempted this phase.
- **0x476–0x4e6 (113 B)** — CS-resident data: word tables, including the
  switch jump tables for f009 (entries 0x014f, 0x0156, 0x015d, 0x0164, … —
  f009's case bodies). Not code, not a function span.
- **0x4e7 (701 B) f4e7** — framed far, no params, 1 local word + push si:
  straight-line init — reads config values via seg #10 getter 04e5:005c
  (DGROUP keys 0x387, 0x392, …), then registers ~20 memory blocks via
  seg #8's 047a:00dc / 047a:0438 pair, storing 32-bit results into DGROUP
  long globals (0x34cc…, 0x8926…, 0x3540…). **Matched Phase 154 (attempt 1, transcription).**
- **0x7a4 (1154 B) f7a4** — framed far, 0x44 B locals, SI/DI: screen-setup
  companion to fc26 — zeroes DGROUP 0x296 / 0x3460, calls overlay stub
  1f00:002f, segs #20/#34/#29/#35 helpers. Not attempted this phase.
- **0xc26 (338 B) fc26** — framed far, no params/locals: status-icon redraw —
  seg #16 clear 0804:0020 or seg #27 0db1:0077 depending on DGROUP [0x296],
  two seg #29 draws (0e49:0332), then four frame-select blocks calling
  seg #18's 09e1:0070 with mode 3/2 (or 7) chosen by DGROUP 0x34ca/0x349a
  and 0x3460, each followed by a seg #17 draw (088b:036c); tail advances
  [0x296] = ([0x296]+1) % 0x30. **Matched Phase 154 (attempt 3, transcription).**
- **0xd78 (81 B) fd78** — framed far, register param in SI: overlay-dispatch
  helper — seg #38 1d37:0b51, overlay stubs 1f00:002f / 004d / 0048 (the
  latter two only when param != 6), seg #34 1288:006e, and seg #5's
  game routine 0439:016d with DGROUP string args. **Matched Phase 154 (attempt 1, plain C).**

## Phase 154 results (all EXACT MATCH, fresh final runs, exit 0)
- **s01_fd78 (81 B)** — attempt 1, plain C: `attempt1_s01_fd78.c`,
  `match.py attempt1_s01_fd78.c s01_fd78 --patch 1d37:0b51,1f00:002f,1f00:004d,1f00:0048,1288:006e,0439:016d`.
  Register param, natural if, DGROUP string pointers passed as `(char *)0x…`
  immediates (no --dgroup needed). First-compile match.
- **s01_fc26 (338 B)** — attempt 3, mechanical db transcription:
  `attempt3_s01_fc26.c`, plain `match.py` (no --patch/--dgroup).
  Attempts 1–2 (plain C) failed informatively: attempt 1 = 314 B (BCC
  tail-merged the paired if/else `c_70` calls in blocks 1–2 into
  assign-then-call form, −24 B); attempt 2 (alias extern for the else-arm
  calls) = 334 B, exit 1 — BCC still deduplicated the `pop cx`×2 cleanup,
  the then-arm jumping to the else-arm's pops (−4 B). Transcription of all
  333 body bytes matched first-compile.
- **s01_f4e7 (701 B)** — attempt 1, mechanical db transcription:
  `attempt1_s01_f4e7.c`, plain `match.py`. All 696 body bytes db-spelled
  (the epilogue's `8b e5` mov sp,bp rides as literal body bytes; BCC
  re-supplies only `55 8b ec` / `5d cb`). First-compile match.

## New mechanism learned
- **BCC 3.1 deduplicates identical call cleanups across if/else arms**:
  when both arms end with a call to (aliases of) the same callee with the
  same arg count, the first arm's `pop cx` cleanup is dropped and its
  trailing jump is retargeted onto the second arm's cleanup — a weaker
  sibling of the whole-call tail-merge (Phase 152's switch lesson). An
  alias extern defeats the whole-call merge but NOT the cleanup dedup.
  Paired identical calls in both arms of an if/else are therefore a
  transcription signal even when every other byte of plain C matches.
