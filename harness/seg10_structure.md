# SegInfo #10 — seg 0x04e5, ORION.EXE resident CODE

- File offset: **29776 (0x7450)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x04e5 = 9728 + 20048 = 29776;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 29776. Agree.
- Size: maxoff 0x0fdb = **4059 bytes** (extracted length = maxoff, the project convention). minoff 0x0006.
- Extracted to `seg10.bin`; disassembly in `seg10_dis.txt` (objdump -m i8086, AT&T syntax).
- Sanity check: a raw far-call census over the load image finds call sites to
  04e5:0006 (×26), 04e5:0022 (×1), 04e5:005c (×1), 04e5:0954 (×1),
  04e5:0c3b (×3), 04e5:0e0d (×20), 04e5:0f9e (×4) — every target lands exactly
  on a `55 8b ec` prologue in the inventory below. The remaining entries are
  reached via TLINK near calls (the head adapters → f11d/f4ec; the big
  workers → fe0d/ff9e), the usual pattern.

## Characterization
A game setup/worker module built around two sibling large routines (f11d,
f4ec) that share a one-time-init idiom (DGROUP flag 0x204e, seg #8 047a:017b
registration, DGROUP state words 0x2050/0x2052/0x98da/0x98dc/0x98de), build
strings with the seg #0 helpers (3009 sprintf, 302b strcmp, 2fa1 strcat) and
seg #9 (04d4) file wrappers, and lean on two intra-segment helpers: fe0d
(×20 far calls plus many TLINK) and ff9e. Nine tiny TLINK arg adapters at
the head forward fixed mode constants (0/1/2) into f11d and f4ec.

## Span inventory (contiguous: 6 + 28 + 29 + 29 + 34 + 35 + 35 + 29 + 30 + 30 + 975 + 1128 + 743 + 466 + 368 + 1 + 32 + 61 = 4059)
- **0x000–0x005 (6 B)** — tail fragment of a predecessor function
  (`pop ds; pop es; pop di; pop si; pop bp; retf`). Not a function (minoff = 0x0006).
- **0x006 (28 B) f006** — framed far TLINK arg adapter → f11d: pushes
  0,0,0,[bp+8],[bp+6], `90 0e e8` call, add sp,0xa. ✅ matched Phase 161.
- **0x022 (29 B) f022** — framed far TLINK arg adapter → f11d: pushes
  0,1,[bp+0xa],[bp+8],[bp+6]. ✅ matched Phase 161.
- **0x03f (29 B) f03f** — framed far TLINK arg adapter → f11d: pushes
  0,2,[bp+0xa],[bp+8],[bp+6]. ✅ matched Phase 161.
- **0x05c (34 B) f05c** — framed far TLINK arg adapter → f4ec: pushes
  [bp+0xe],[bp+0xc],[bp+0xa],0,0,[bp+8],[bp+6], add sp,0xe. Not attempted.
- **0x07e (35 B) f07e** — framed far TLINK arg adapter → f4ec: pushes
  [bp+0x10],[bp+0xe],[bp+0xc],1,[bp+0xa],[bp+8],[bp+6]. Not attempted.
- **0x0a1 (35 B) f0a1** — framed far TLINK arg adapter → f4ec: same shape
  as f07e with constant 2. Not attempted.
- **0x0c4 (29 B) f0c4** — framed far TLINK arg adapter → f11d: pushes
  1,0,0,[bp+8],[bp+6]. Not attempted.
- **0x0e1 (30 B) f0e1** — framed far TLINK arg adapter → f11d: pushes
  1,1,[bp+0xa],[bp+8],[bp+6]. Not attempted.
- **0x0ff (30 B) f0ff** — framed far TLINK arg adapter → f11d: pushes
  1,2,[bp+0xa],[bp+8],[bp+6]. Not attempted.
- **0x11d (975 B) f11d** — framed far, 0x30 B locals, SI/DI: large
  setup/worker — negative-arg guard via fe0d, one-time init on DGROUP
  [0x204e], seg #0 string building, seg #9 (04d4:0022/0036/0088) file
  calls, seg #7 0468:00bb block query (magic 0xfead compare), many TLINK
  calls to fe0d/ff9e. Not attempted.
- **0x4ec (1128 B) f4ec** — framed far, 0x34 B locals, SI/DI: sibling
  worker of f11d (same guard/init idiom, 7 params), TLINK-called by the
  f05c/f07e/f0a1 adapters. Not attempted.
- **0x954 (743 B) f954** — framed far, 0x30 B locals: large worker,
  TLINK-calls fe0d/ff9e. Not attempted.
- **0xc3b (466 B) fc3b** — framed far, 0x20 B locals: worker,
  TLINK-calls fe0d. Not attempted.
- **0xe0d (368 B) fe0d** — framed far, 0x8c B locals: 16-case dispatcher
  via CS jump table (`ff a7 7e 0f`, jmp cs:[bx+0xf7e]); the segment's hot
  helper (×20 far calls + many TLINK). Not attempted.
- **0xf7d (1 B)** — zero pad byte after fe0d's retf. Not code.
- **0xf7e–0xf9d (32 B)** — CS-resident data: fe0d's switch jump table
  (16 words: 0x0e79, 0x0e8b, 0x0e90, 0x0e9f, 0x0ea4, 0x0f6e, 0x0edc,
  0x0ee1, 0x0ee6, 0x0eeb, 0x0ef0, 0x0f11, 0x0f17, 0x0f1d, 0x0f3b,
  0x0f5f — fe0d's case bodies). Not code.
- **0xf9e (61 B) ff9e** — framed far small helper (first param word in
  CX), TLINK-called by f11d/f954 and ×4 far calls. Not attempted.
