# SegInfo #31 (seg 0x1127) — structure map (Phase 49)

Segment: paragraph 0x1127, file base 0x13870 in game/ORION.EXE,
maxoff 0x626, minoff 0x0006. Whole segment saved as `harness/seg31.bin`.
Disassembly: `harness/seg31_dis.txt` (whole segment) plus
`s31_f14_dis.txt` / `s31_f335_dis.txt` (objdump, vma = segment offset).

## Layout

| Range (seg off) | File off | What |
|---|---|---|
| 0x000–0x004 | 0x13870 | Tail fragment of s30_f24b (seg #30): the segments overlap by 5 bytes (seg #30 spans to file 0x13875). Bytes `ee 1f 5e eb 87` = seg30 offsets 0x530–0x534 (out dx,al; pop ds; pop si; jmp back into f24b). NOT this segment's surface (Phase 47 rule). |
| 0x005 | 0x13875 | One zero byte (pre-minoff gap). |
| 0x006–0x013 | 0x13876 | **CS statics** (data, all zero in the file): words at 0x6, 0x8 (never referenced), 0xa, 0xc, 0xe, 0x10, 0x12. Written/read via `cs:` by both functions below. This is the minoff gap — data, not matchable code surface (Phase 48 lesson confirmed again). |
| 0x014–0x334 | 0x13884 | **s31_f14** — framed far function, 801 bytes, INCLUDING its out-of-line near helper at 0x306–0x334. |
| 0x335–0x625 | 0x13ba5 | **s31_f335** — framed far function, 753 bytes. Ends exactly at segment end 0x626. |

There is NO other surface: no padding gaps inside the live range, no
data tables inside the segment, no frameless far functions. Every byte
from 0x14 to 0x626 belongs to one of the two functions — including
f14's near helper block at 0x306 (reached only by the near call at
0x155; it sits after f14's last full epilogue copy at 0x2f3, and the
linear sweep alone does not prove the boundary — the call site does).

## Common shape

Both are VGA planar compressed-sprite blitters of the seg #30 family
(same stream format: (count,width) header pairs, 0xff plane end,
literal path vs RLE path split on the sign of the first byte, planar
stride DI += 0x4f, mask advance `shl ah,1` with wrap 9→1 + DI++).
Both have prologue `55 8b ec 56 57 06 1e` (push bp; mov bp,sp;
push si; push di; push es; push ds), no locals, and store params into
the CS statics in the head gap. DGROUP words used: [0x235c] = computed
page segment base, [0x229c] = data-segment base, [0x9ae2] = glyph
table base (f335 only). The mask table base is a literal immediate
0x24fe in this segment (seg #30 used 0x24fa).

## s31_f14 (0x14–0x334, 801 bytes, file 0x13884) — MATCHED Phase 49

The EMS-aware sibling. 8 word params: p0=[bp+6] x, p1=[bp+8] page,
p2=[bp+0xa] → cs:0xc (plane counter), p3=[bp+0xc] → cs:0xa (full
width), p4=[bp+0xe] header-skip count, p5=[bp+0x10] → cs:0x6 (skip
width), p6=[bp+0x12] data segment, p7=[bp+0x14] header index.

- Head (0x14–0xba): DS=ES=p6. Reads header word at DS:0x0000 →
  cs:0x12; SI=0xa: two bytes (→DX, →BX) and a word (→SI=DI). EMS:
  `int 67` AH=44h maps logical pages DX then BX+1 (the pair at
  0x3b/0x42 and again at 0xab/0xb2 for the second window). Then
  DS=0x1f0b, SI += p7*4 + 0x12, DS=[0x229c]: two lodsw build a 32-bit
  offset (inc, <<2 via shl/rcl), plus the header dword at ES:0xb/0xc;
  high word → cs:0xe (EMS page for the remap helper), and a header
  byte at ES:[0xa] → cs:0x10. DI ends as the header byte at +0x11.
- Dispatch (0xba–0xde): if DI != 0, push p5..p0 (6 words) and call
  **s31_f335 via a TLINK push-cs call at 0xd1 (`0e e8 60 02`, nop
  AFTER at 0xd5)**, then the full epilogue at 0xd9. If DI == 0, fall
  into the local blitter body at 0xdf.
- Local blitter (0xdf–0x305): the s30_f16 shape (sequencer map mask
  only, 0x3c4 idx 2 at entry, value to 0x3c5 per plane at 0x158;
  ES = [0x235c] + p1*5; literal path 0x170 uses `movsb`, RLE path
  0x212 uses `stosb` with the 0xe0 run threshold). Full epilogue
  copies at 0x1e4 and 0x2f3 (`1f 07 5f 5e 5d cb`).
- Near helper (0x306–0x334): near-called at 0x155 when SI >= 0x7c00.
  EMS-remaps page cs:0xe+1 (int 67 AH=44h, BX=cs:0xe+1, DX=cs:0x10)
  and page cs:0xe+2, then SI -= 0x4000, restores AX/BX, ends `c3`
  (near ret). The function span ends with this `c3`.
- DGROUP refs (code order): 0x229c (`mov ax,[0x229c]` at 0x5b),
  0x235c (`add ax,[0x235c]` at 0xf5), 0x229c (`mov bx,[0x229c]` at
  0x12b). The header read `a1 00 00` (DS:0x0000) and the three
  ES-override absolute adds (0x74/0x7c/0x9f) are literal data-segment
  offsets, not DGROUP.
- Caller: s29_f420 (far call at file 0x1105c — the ONLY far call to
  0x1127:0x0014 in the whole EXE).

## s31_f335 (0x335–0x625, 753 bytes, file 0x13ba5) — MATCHED Phase 49

The extended blitter (sibling of s30_f24b). 6 word params (exactly
the 6 words s31_f14 pushes): p0=[bp+6] x, p1=[bp+8] page,
p2=[bp+0xa] → cs:0xc, p3=[bp+0xc] → cs:0xa, p4=[bp+0xe] header-skip
count, p5=[bp+0x10] → cs:0x6.

- AH starts as mask | ((p0 & 3) << 4) (plane number in the high
  nibble, via BL). Per plane (head at 0x3b6) it programs the graphics
  controller read-plane select (0x3ce idx 4 = AH >> 4) and the
  sequencer map mask (0x3c4 idx 2, value AH & 0xf to 0x3c5). Plane
  advance at 0x477 folds the nibble arithmetic like s30_f24b.
- DS renormalisation is INLINE at 0x3d5 (cmp si,0xfc00; DS value held
  in CX: `mov ds,cx; add cx,0xfc0; mov cx,ds; sub si,0xfc00`) — no
  near helper, unlike f14.
- Literal path (0x40b) copies with `stosb` (not movsb); bytes >= 0xe8
  take the glyph-expand block at 0x4b6 (duplicated at 0x5c8 literal
  sub-path and 0x5f3 run sub-path): DS switched to 0x1f0b, byte
  indexes a 16-byte glyph via DGROUP [0x9ae2], ES:[DI] byte selects
  the glyph byte copied by `movsb`.
- RLE path (0x4e1): run threshold 0xe0 with an inner 0xe8 glyph check
  at 0x583/0x5a0 (the extra check f24b's RLE path does not have).
- One internal epilogue copy at 0x4b0. The function ENDS at segment
  end with an out-of-line block whose last instruction (0x624) is a
  `jmp` back to 0x5ad — BCC's appended `5d cb` is stripped by the
  probe (frame-patch pattern).
- DGROUP refs (code order): 0x235c (`add ax,[0x235c]` at 0x34c),
  0x229c (`mov bx,[0x229c]` at 0x393); the three `add si,[0x9ae2]`
  (raw `03 36 e2 9a` at 0x4cd/0x5df/0x60a) are spelled as raw db in
  the source (si-destination form, s28_f4f1 precedent). 0x24fe and
  0x1f0b are literal immediates.
- **Caller: s31_f14 only** — via the TLINK push-cs call at seg 0xd1.
  A whole-EXE scan (load image + overlays) finds NO far call
  (`9a 35 03 27 11`) to 0x1127:0x0335 anywhere; the parent recon's
  "no load-image far caller" is explained: TLINK converted the call
  because caller and callee are in the same segment. It is NOT
  overlay-called.

## Far-call census

Whole-EXE scan for `9a .. .. 27 11`: exactly one hit — to
0x1127:0x0014 from s29_f420 (file 0x1105c). No far call to 0x0335
exists anywhere in the file; f335 is reached solely by f14's TLINK
call. Nothing calls into the statics gap or the head fragment.
