# SegInfo #30 (seg 0x10d4) — structure map (Phase 48)

Segment: paragraph 0x10d4, file base 0x13340 in game/ORION.EXE,
maxoff 0x535, minoff 0x000e. Whole segment saved as `harness/seg30.bin`.
Disassembly: `harness/seg30_dis.txt` (objdump, vma = segment offset).

## Layout

| Range (seg off) | File off | What |
|---|---|---|
| 0x000–0x00d | 0x13340 | Tail fragment of seg #29's last function (s29_f28a6): the segments overlap by 14 bytes (seg #29 spans to file 0x1334e). NOT this segment's surface (Phase 47 finding). |
| 0x00e–0x015 | 0x1334e | **CS statics** (data, all zero in the file): word at 0x0e, word at 0x10 (never referenced), word at 0x12, word at 0x14. Written/read via `cs:` by both functions below. This is the minoff gap — data, not matchable code surface. |
| 0x016–0x24a | 0x13356 | **s30_f16** — framed far function, 565 bytes. Ends at 0x24a with a `jmp` back into its own body (no trailing epilogue). |
| 0x24b–0x534 | 0x1358b | **s30_f24b** — framed far function, 746 bytes. Ends at segment end 0x535, also with a `jmp` back into its own body. |

There is NO other surface: no padding gaps, no data tables inside the
segment, no frameless helpers, and **no calls at all** (near, far, or
TLINK) inside either function. Every byte from 0x16 to 0x535 belongs
to one of the two functions — including the bytes after each
epilogue copy, which are out-of-line continuation blocks reached by
jumps from inside the same function (the linear-sweep disassembly
initially hid f16's 0x23e–0x24a tail block; its jump targets from
0x1f1 `js 0x241` and 0x212 `js 0x23e` prove it is f16 code).

## Common shape of both functions

Hand-written-style VGA planar compressed-sprite blitters (siblings;
f24b is the extended variant). Both:

- Prologue `55 8b ec 56 57 06 1e` (push bp; mov bp,sp; push si;
  push di; push es; push ds), no locals.
- 8 word params: p0=[bp+6] x, p1=[bp+8] page, p2=[bp+0xa],
  p3=[bp+0xc], p4=[bp+0xe], p5=[bp+0x10], p6=[bp+0x12] data offset,
  p7=[bp+0x14] data segment.
- Store p5→cs:0x0e, p2→cs:0x14, p3→cs:0x12 (self-modifying statics
  in the head gap). cs:0x14 is the per-plane counter (decremented at
  each plane tail, `je` exit at 0); cs:0x12 is the full-width reload
  value for BX; cs:0x0e is the initial/skip width for BX.
- ES = DGROUP word [0x235c] + p1*5 (the `*5` is ax*4+ax).
  DI = p0>>2; AH = mask byte from DGROUP table at 0x24fa + (p0 & 3).
- DS:SI = p7:p6 points at the compressed stream. First CX=p4 header
  words are skipped (lodsw; 0xff low byte = dec si retry; else skip
  (ax & 0x7fff) bytes after xchg al,ah).
- Plane loop head at 0x8a (f16) / 0x2c5 (f24b): push di; if
  SI >= 0xfc00, renormalise DS:SI (DS += 0xfc0 via CX shuffle,
  SI -= 0xfc00). Then a stream of (count, width) header byte pairs
  is decoded: DH sign clear → literal/copy path; DH sign set →
  RLE path (DX &= 0x7fff). 0xff first byte ends the plane: pop di,
  dec cs:0x14, advance AH mask (shl ah,1; wrap 9→1 with DI++), loop.
- Two full epilogue copies inside f16 (0x129 and 0x238, one per
  plane-tail path); one in f24b (0x3bf). All are
  `1f 07 5f 5e 5d cb` (pop ds; pop es; pop di; pop si; pop bp; retf).
- Because both functions END with an out-of-line block whose last
  instruction is a `jmp` back into the body, BCC's appended `5d cb`
  must be stripped by the probe (frame-patch pattern, Phases 29/31).

## s30_f16 (0x16–0x24a, 565 bytes, file 0x13356)

- VGA setup: only the sequencer map-mask port (0x3c4 idx 2 at entry;
  value written to 0x3c5 per plane from AH).
- Literal path (0xb5): row walk over [si+1] run lengths against
  cs:0x0e/cs:0x12 widths; copy loop at 0xe0/0x106 does `movsb` with
  DI += 0x4f (planar stride 80 − 1).
- RLE path (0x157): bytes < 0xe0 are literals (`stosb`, DI += 0x4f);
  bytes >= 0xe0 encode runs (al & 0x1f) + 1.
- DGROUP refs (code order): 0x235c only. The 0x24fa table base is a
  literal immediate (`be fa 24`).
- Caller: s29_f420 (far call at file 0x11023).

## s30_f24b (0x24b–0x534, 746 bytes, file 0x1358b)

- Differences from f16: AH starts as mask | ((p0 & 3) << 4)
  (plane number in the high nibble). Per plane it also programs the
  graphics controller read-plane select (0x3ce idx 4 = AH >> 4) and
  writes map mask = AH & 0xf to 0x3c5. Plane advance at 0x37e folds
  the nibble arithmetic (cl = (ah & 0xf0) + 0x10; ah &= 0xf; <<= 1;
  wrap → cl=0, ah=1, DI++; ah |= cl).
- Literal path (0x31a) handles bytes >= 0xe8 by a glyph-expand
  lookup (block at 0x3c5): DS is switched to segment 0x1f0b, the
  byte indexes a 16-byte glyph via DGROUP word [0x9ae2]
  (`add si, [0x9ae2]`, raw `03 36 e2 9a`), and the current ES:[DI]
  byte selects the glyph byte copied by `movsb`.
- RLE path (0x3f0) mirrors f16's, with the glyph-expand block
  duplicated at 0x4d7 (literal sub-path) and 0x502 (run sub-path).
- DGROUP refs (code order): 0x235c (add ax,[0x235c] at 0x25d);
  0x9ae2 ×3 spelled as raw db (si-destination form). 0x24fa and
  0x1f0b are literal immediates.
- Caller: s29_f420 (far call at file 0x1103e).

## Far-call census

Load-image scan for `9a .. .. d4 10`: exactly two hits, both from
s29_f420 — to 0x10d4:0x0016 (file 0x11023) and 0x10d4:0x024b
(file 0x1103e). No other callers; nothing calls into the statics gap
or the head fragment.
