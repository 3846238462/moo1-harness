# SegInfo #12 — seg 0x05f2, ORION.EXE resident CODE

- File offset: **34080 (0x8520)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x05f2 = 34080;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 34080. Agree.
- Size: maxoff 0x028a = **650 bytes** (extracted length = maxoff, the project convention). minoff 0x0004.
- Extracted to `seg12.bin`; disassembly in `seg12_dis.txt` (objdump -m i8086).
- Sanity check: raw far-call census over the load image finds call sites to
  05f2:0006 (×1), 05f2:005e (×1), 05f2:007a (×2), 05f2:0096 (×2), 05f2:00ba (×1),
  05f2:00f6 (×2), 05f2:012c (×3), 05f2:0146 (×30), 05f2:01c5 (×6), 05f2:0244 (×4),
  05f2:024f (×8) — every target lands exactly on a prologue below.

## Characterization
Borland RTL **EMS (LIM expanded memory, int 67h) interface module**: an
EMS-detect/open routine that probes a file named at DGROUP 0x229e and stores
the EMS handle at DGROUP 0x229c, tiny int 67h query wrappers (page counts,
handle ops), page-map helpers (AH=44h), two 127-byte EMS↔conventional block
copy routines that map four pages and `rep movsb`, and a getter for the
stored handle. All framed entries share the RTL prologue push es/ds/si/di.

## Span inventory (contiguous: 6 + 88 + 28 + 28 + 36 + 60 + 54 + 26 + 127 + 127 + 11 + 59 = 650)
- **0x000–0x005 (6 B)** — tail fragment of a seg #11 function (`... 21 5d cb`
  = `pop bp; retf`) plus zero padding. Not a function (first entry at 0x006,
  corroborated by the far-call census; minoff = 0x0004).
- **0x006 (88 B) f006** — frameless far, no params: push si/di/es/ds; open
  file at DGROUP 0x229e (AX=3D00h), ioctl 4400h/4407h checks, close (3Eh),
  int 67h AH=40h/41h; on success store frame segment BX → DGROUP [0x229c],
  return −1; any failure → 0. DGROUP refs: 0x229e, 0x229c.
- **0x05e (28 B) f05e** — frameless far: int 67h AH=4Bh → return BX, error → 0.
- **0x07a (28 B) f07a** — frameless far: int 67h AH=42h → return BX, error → 0.
- **0x096 (36 B) f096** — framed far, 1 param: AH=4Ch, DX=[bp+6], int 67h →
  return BX, error → 0.
- **0x0ba (60 B) f0ba** — framed far, 2 params, 1 word local: AH=43h
  allocate BX=[bp+6] pages, save handle DX at [bp-2], AX=5301h with
  SI=[bp+8] int 67h; return saved handle, error → 0.
- **0x0f6 (54 B) f0f6** — framed far, 2 params: AX=5300h, DX=[bp+8],
  DI=[bp+6], ES=DS, int 67h; success → zero byte at ES:[DI+8], return −1;
  error → 0.
- **0x12c (26 B) f12c** — framed far, 1 param: if [bp+6] != 0: AH=45h,
  DX=[bp+6], int 67h. No return value.
- **0x146 (127 B) f146** — framed far, 6 word params, 1 word local:
  conventional→EMS copy — derive page/offset from the 32-bit source offset,
  map pages via AH=4400h–4403h (handle word at [bp+0x10], segment saved to
  CS:[0x0004] scratch), `rep movsb` DS:SI → ES:DI with DS = DGROUP [0x229c]
  segment. 30 far-call sites.
- **0x1c5 (127 B) f1c5** — framed far: byte-twin of f146 with directions
  swapped (EMS→conventional copy; DI/SI roles exchanged).
- **0x244 (11 B) f244** — frameless far: push ds; DS = 0x1f0b; AX = DGROUP
  word [0x229c]; pop ds; retf — returns the stored EMS handle.
- **0x24f (59 B) f24f** — framed far, 2 params: map four pages
  (AH=4400h–4403h, BX = [bp+8] + 0/1/2/3, DX = [bp+6]) via int 67h;
  no error checks, no return value.

## Phase 139 results
- **f244 (11 B) ✅ EXACT MATCH, attempt 1** — frameless full-body db
  transcription (`attempt1_s12_f244.c`) under the frame-patch verifier
  (`verify_s12_f244.py`): strip BCC's 55 8b ec prefix, suffix 5d cb → cb.
  The DGROUP moffs `a1 9c 22` is db-baked, so zero DGROUP fixups.
- **f12c (26 B) ✅ EXACT MATCH, attempt 1** — framed full-body db
  transcription (`attempt1_s12_f12c.c`, plain match.py, no --patch/--dgroup):
  all pushes/pops (incl. si/di 56 57 / 5f 5e) and the je displacement
  db-spelled; BCC supplies frame + final 5d cb.
- Remaining for future phases: f006 (88 B), f05e (28 B), f07a (28 B),
  f096 (36 B), f0ba (60 B), f0f6 (54 B), f146 (127 B), f1c5 (127 B),
  f24f (59 B).
