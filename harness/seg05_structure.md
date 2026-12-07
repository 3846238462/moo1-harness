# SegInfo #5 — seg 0x0439, ORION.EXE resident CODE

- File offset: **27024 (0x6990)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x0439 = 27024;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 27024. Agree.
- Size: maxoff 0x0220 = **544 bytes** (extracted length = maxoff, the project convention). minoff 0x000a.
- Extracted to `seg05.bin`; disassembly in `seg05_dis.txt` (objdump -m i8086).
- Sanity check: raw far-call census over the load image finds call sites to
  0439:000a (×1), 0439:0141 (×15), 0439:016d (×1), 0439:0208 (×6) — every target
  lands exactly on a prologue below (0x00a is minoff itself). Seg #24's matched
  code also patches a call to 0439:000a, corroborating f00a's entry.

## Characterization
Borland RTL / overlay-support initialization module: a big no-param routine
(f00a) that probes available far memory via seg #6's farcoreleft and builds a
set of DGROUP status strings, an overlay-manager-style setup routine (f141)
that calls into segs #38/#34/#13 and seg #6's error stubs, a game-facing
routine (f16d) with a close-all-files loop, and a tiny free-memory watermark
updater (f208).

## Span inventory (contiguous: 10 + 311 + 44 + 155 + 24 = 544)
- **0x000–0x009 (10 B)** — tail fragment of a seg #4 function:
  `ff ff` (2 pad/garbage bytes); `mov ax,0xffff; pop si; pop ds; pop di; pop es; retf`.
  Not a function (minoff = 0x000a).
- **0x00a (311 B) f00a** — framed far, no params, 0x92 bytes of locals
  (two buffers at [bp-0x92] and [bp-0x7e], three saved words at [bp-2/-4/-6]):
  calls 045b:005c (farcoreleft) → [bp-2]; DGROUP [0x1f1c] → [bp-4];
  seg-0-placeholder calls 0000:0f5b → [bp-6], then repeated
  sprintf/strcat-style calls (0000:3009, 0000:2fa1 ×10, 0000:26b5, 0000:2673 ×3)
  building strings from DGROUP literals 0x1f1e/0x1f23/0x1f2b/0x1f3b/0x1f45/0x1f4f/0x1f57
  and DGROUP word [0x22a8]; ends with `lea ax,[bp-0x7e]; push ax; push cs; call near f141`
  (TLINK form 0e e8 05 00); `mov sp,bp; pop bp; retf`. One raw far-call site.
- **0x141 (44 B) f141** — framed far, 1 param: calls 1d37:0be9, 1288:020c,
  1d37:0c7b, 061a:1195, 045b:00aa (stub), 045b:0000 (video-mode stub),
  then pushes its param and calls 045b:0006 (fatal-error print-and-exit);
  `pop cx; pop bp; retf`. 15 raw far-call sites. Near-called from f00a.
- **0x16d (155 B) f16d** — framed far, 3 params (si = param 1), 0x52-byte
  local buffer: calls 1d37:0be9, 0db1:0034; if AX==0 calls 0db1:0077 and
  135e:7be5; calls 1288:020c, 1d37:0c7b, 0000:1e25; loop closing handles
  5..0x1e (AH=3Eh); calls 061a:11ba; then a 6-arg call 0000:1301
  (0, [bp+0x0c], [bp+0x0a], [bp+0x08], si, si) with add sp,0x0c; then
  string-build calls 0000:3009 / 0000:2fa1 ×2 (DGROUP literals 0x1f57, 0x1f69);
  ends `push si; lea ax,[bp-0x52]; push ax; push cs; call near f141; pop cx;
  pop si; mov sp,bp; pop bp; retf`. One raw far-call site.
- **0x208 (24 B) f208** — framed far, no params: `push si; call 045b:005c`
  (farcoreleft); `mov si,ax; cmp si,[0x1f1c]; jae skip; mov [0x1f1c],si;`
  `pop si; pop bp; retf` — keeps DGROUP 0x1f1c as the low-water mark of
  free far memory. DGROUP ref: 0x1f1c. 6 raw far-call sites.

## Phase 138 results
- **f208 (24 B) ✅ EXACT MATCH, attempt 1** — plain C (`attempt1_s05_f208.c`,
  `--patch 045b:005c --dgroup 1f1c,1f1c`): BCC register-allocated the local
  into SI on its own, exactly as the original. Note the DGROUP offset must be
  listed twice (compare + store are two references, code order).
- **f141 (44 B) ✅ EXACT MATCH, attempt 1** — plain C call sequence
  (`attempt1_s05_f141.c`, `--patch` ×7 in call order); BCC's `pop cx`
  cleanup for the single int arg matched the original byte-for-byte.
- **f16d (155 B) ✅ EXACT MATCH, attempt 2** — full-body db transcription
  (`attempt2_s05_f16d.c`, no --patch/--dgroup: every far call, branch,
  DGROUP literal and the TLINK near call db-spelled). Attempt 1 (plain C,
  151 B) failed on register allocation: BCC put p1 in DI and the loop
  counter in SI, while the original keeps p1 in SI and the counter as a
  memory local at [bp-2].
- **f00a (311 B) not attempted** — left for a future phase.
