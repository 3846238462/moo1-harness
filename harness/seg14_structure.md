# SegInfo #14 — seg 0x0775, ORION.EXE resident CODE

- File offset: **40272 (0x9d50)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x0775 = 9728 + 30544 = 40272;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 40272. Agree.
- Size: maxoff 0x08b8 = **2232 bytes** (extracted length = maxoff, the project convention). minoff 0x000b.
- Extracted to `seg14.bin`; disassembly in `seg14_dis.txt` (objdump -m i8086, Intel syntax).
- Sanity check: raw far-call census over the load image finds call sites to
  0775:000b (×1), 0775:01c5 (×2), 0775:0239 (×2), 0775:0757 (×6),
  0775:0812 (×3) — every target lands exactly on a `55 8b ec` prologue below.
  (The remaining entries are reached via TLINK near calls within the segment,
  the usual pattern for these modules.)

## Characterization
The game's graphics front-end module: clip-rectangle state in DGROUP
0x234a/0x234c/0x234e/0x2350 (xmin/ymin/xmax/ymax), a large clipped drawing
core (f344), arg-adapter wrappers feeding it (f2f3, f31b), clipped line/shape
helpers and polygon routines built on seg #16's (0x0804) mode-13h raster core,
a 16-case draw dispatcher (f812, CS jump table at 0x898), and screen-init
routines (f00b/f0a8) that call seg #15's VGA setup (0800:0008).

## Span inventory (contiguous: 11 + 157 + 90 + 195 + 87 + 29 + 124 + 62 + 40 + 41 + 710 + 97 + 120 + 116 + 187 + 133 + 1 + 32 = 2232)
- **0x000–0x00a (11 B)** — tail fragment of a seg #13 function
  (`inc si; add dx,si; …; mov sp,bp; pop bp; retf`). Not a function (minoff = 0x000b).
- **0x00b (157 B) f00b** — framed far, param in SI: screen-init path — calls
  045b:007a (seg #6 stub), 061a:000a (seg #13), 0800:0008 (seg #15 VGA mode
  setup), TLINK-calls f102 twice interleaved with 1d37:00cd, then 135e:5a8e
  (seg #35), 0b9f:00ac (seg #22), 0db1:001e (seg #27); DGROUP [0x2352] used.
- **0x0a8 (90 B) f0a8** — framed far: sibling of f00b's init path (same call
  pattern minus the last two calls).
- **0x102 (195 B) f102** — framed far: diagnostic/error reporter — sprintf
  (0000:3009), 04e5:0006 ×2 (seg #10), seg #8 accounting helper 047a:00dc ×6,
  seg #7 accessor 0468:00e6 ×2.
- **0x1c5 (87 B) f1c5** — framed far, no calls: clip-rectangle manipulation
  against DGROUP 0x234a/0x234c/0x234e/0x2350.
- **0x21c (29 B) f21c** — framed far, no params: reset clip rectangle to the
  full 320×200 screen — DGROUP [0x234a]=0, [0x234e]=0x13f (319),
  [0x234c]=0, [0x2350]=0xc7 (199). **(Phase 149 target)**
- **0x239 (124 B) f239** — framed far, 4 params (2 in SI/DI): rectangle
  clip test/clamp against the clip globals; on pass calls 0804:0020
  (seg #16 f020).
- **0x2b5 (62 B) f2b5** — framed far: clipped-line helper; clip checks
  against the globals, then calls 0804:0124 (seg #16 f124).
- **0x2f3 (40 B) f2f3** — framed far, 5 params: arg adapter — pushes
  0,0,0,p4,0,p3,p2,p1,p0 and TLINK-calls f344 (9 args), `add sp,0x12`.
  **(Phase 149 target)**
- **0x31b (41 B) f31b** — framed far, 7 params: arg adapter — pushes
  p6,p5,p4,0,1,p3,p2,p1,p0 and TLINK-calls f344 (9 args), `add sp,0x12`.
  **(Phase 149 target)**
- **0x344 (710 B) f344** — framed far, 9 params, 0x10 B locals: the clipped
  drawing core — per-edge clip arithmetic against the globals (seg #0 helpers
  0000:05fe/0000:0618), then seg #16 raster calls 0804:015e / 0804:0267.
- **0x60a (97 B) f60a** — framed far: multi-point helper, calls 0804:015e ×4.
- **0x66b (120 B) f66b** — framed far: sibling of f60a, calls 0804:015e ×4.
- **0x6e3 (116 B) f6e3** — framed far: rectangle outline helper, TLINK-calls
  f2f3 ×4.
- **0x757 (187 B) f757** — framed far: larger multi-point/polygon helper,
  calls 0804:015e ×8.
- **0x812 (133 B) f812** — framed far, 7 params (2 in SI/DI): 16-case switch
  dispatcher — `cmp bx,0xf; ja exit; shl bx,1; jmp cs:[bx+0x898]` — cases
  forward to seg #16 primitives 0804:0020 / 0804:0506 / 0804:03c0 / 0804:0703
  with per-case arg shapes; default cases fall to the shared epilogue.
- **0x897 (1 B)** — zero pad byte before the jump table.
- **0x898–0x8b7 (32 B)** — f812's CS jump table (16 words:
  082c 082e 0893 0843 0893 0893 0893 085a 0893 0893 0893 0893 0893 0875 0893 0848).
  Data, not a function.
