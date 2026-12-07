# SegInfo #4 (seg 0x042f, ORION.EXE resident CODE) — structure map (Phase 130)

Segment: 170 bytes (0xaa), load offset 0x42f0, file offset 0x68f0
(= 9728-byte MZ header + 0x42f0; parse_mz.py formula exe_start + 16*seg
gives the same 26864). Extracted as `seg04.bin`. parse_mz SegInfo #4:
seg 0x042f, maxoff 0x00aa, minoff 0x0008 — the first 8 bytes are seg #3's
tail fragment. Sanity check: far-call census over the load image finds
11 raw far-call sites to 042f:0008, all plausible call sites in game
code — the offset is right.

## Characterization

DOS file/disk helper pair: a find-first/find-next filename lookup that
returns results through the seg #34 (0x1288) DGROUP-state save/restore
helpers (f39e saves [0x2512]→[0x2532] and zeroes it; f3b6 restores),
plus a frameless free-disk-space query (int 21h AH=36h).

## Inventory (spans are perfectly contiguous; 8 + 128 + 34 = 170)

| span | size | status / notes |
|---|---|---|
| 0x000–0x007 | 8 | tail fragment of a seg #3 function (`xor ah,ah`; pop ds/es/di/si/bp; retf at 0x7). Not a function. |
| 0x008 | 128 | framed far, 2 near-ptr params ([bp+6]=name, [bp+8]=out), one far-ptr local at [bp-4]. Register saves push es/di/ds/si in body. Calls 1288:039e (after a `push ds` arg), gets DTA via int 21h AH=2Fh, name ptr = DTA+0x1e; if *name != 0 → find-first (AH=4Eh, CX=0) else find-next (AH=4Fh); on success copies the DTA filename far→near with a lodsb/stosb loop; both exits wrap the return value (0xffff ok / 0 fail) in a call to 1288:03b6 (push ax; call; pop ax) after `pop ds`, then pop si/ds/di/es and the standard `mov sp,bp; pop bp; retf` epilogue — two full epilogue copies, one per return path. Far-call census: 11 sites in the load image. |
| 0x088 | 34 | frameless far, no params, no bp refs. push es/di/ds/si; int 21h AH=36h with DL=0 (current drive); if AX==0xffff return DX:AX = 0xffffffff, else DX:AX = AX*CX*BX (bytes/sector × sectors/cluster × free clusters = free bytes, two `mul`s with a `nop` before the error arm); pop si/ds/di/es; retf. No raw far-call sites in the load image (callers may be overlay code or TLINK-form). |

No DGROUP references in either function (all memory operands are
[bp±x], [si], or registers). No CS statics, no jump tables.

Originals: `s04_f008_orig.bin` (128 B), `s04_f088_orig.bin` (34 B).

## Phase 130 matches (segment now fully covered: 2/2 functions)

- `s04_f088` (0x88, 34 B) — ✅ MATCHED attempt 1, frame-patch verifier
  `verify_s04_f088.py`, source `attempt1_s04_f088.c`. Frameless asm
  transcription; si/di pushes/pops db-spelled; the error arm's
  preceding nop db-spelled in place.
- `s04_f008` (0x08, 128 B) — ✅ MATCHED attempt 2, direct-compare
  verifier `verify_s04_f008.py`, source `attempt2_s04_f008.c`.
  Framed full-body asm transcription. Attempt 1 lessons: (a) BCC
  drops C locals that no C statement references — the original's
  `sub sp,4` must be db-spelled, not declared; (b) TASM text
  `mov sp,bp` encodes 89 ec but the original has 8b e5 — db-spell
  it in both epilogues; (c) with no locals BCC's appended epilogue
  is just `5d cb`, so the final `mov sp,bp` is db-spelled at the
  end of the body.
