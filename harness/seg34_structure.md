# SegInfo #34 (seg 0x1288) — structure map

File base 0x14e80 in game/ORION.EXE, maxoff 0xd6c, minoff 0x6.
Whole segment saved as `seg34.bin`. Started Phase 54 (2026-11-29);
matched through Phase 60: the ENTIRE segment is accounted for
(see the accounting at the bottom) — **seg #34 COMPLETE**.

## Head region

| Range | What |
|---|---|
| 0x000–0x005 | Overlap fragment: the epilogue tail (`5f 5e 1f 07 5d cb`) of seg #33's last function. Seg #33 (0x120f) file base 0x146f0 + maxoff 0x796 ends at file 0x14e86, 6 bytes past this segment's base. NOT seg #34 surface (Phase 47 rule). |
| 0x006–0x06d | **Data table**, 104 bytes: 26 records × 4 bytes `{0x00, value, key_lo, 0x00}` — keys 0xa0–0xb9 ascending, values (in key order) [26 bytes, md5 835ec46b7060d91bdce3765671cf93ba]. An embedded lookup table in the code segment (same pattern as the trig tables in seg 0x120f, Phase 9). |
| 0x06e–… | Code (see below). |

**Head verdict — data table, not a frameless function, not CS
statics.** Evidence (Phase 54 census of the whole EXE):

- No far call (`9a`) or far jmp (`ea`) anywhere in ORION.EXE
  targets 0x1288:0x0006–0x006d; the lowest far target in the
  segment is 0x6e itself.
- No near call (`e8`) inside seg34 targets 0x6–0x6d, and there
  is no TLINK (`0e e8`) site in the head region.
- No far pointer `06 00 88 12` exists in the EXE, and no
  `cs:`-override instruction in seg34 references 0x6–0x6d —
  so it is not CS statics for this segment's code either.
  Its consumer is not among seg #34's head functions (f6e/fb2
  address segment 0x1f0b, never CS). **Resolved in Phase 56:**
  the consumer is s34_f3fd (0x3fd), whose fall-through tail
  scans this table via `cs:[bx]` (BX from 6, limit 0x6e).

## Far-call census into seg 0x1288 (whole EXE, load image + overlays)

Framed entries (prologue `55 8b ec`) in **bold**; frameless far
entries in plain text. Call counts are site counts from the
`9a`/`ea` scan (file offsets in the Phase 54 session log).

- **0x6e** (×4), **0xb2** (×11), 0x10c (×2), 0x117 (×10),
  0x122 (×17), 0x148 (×0 far — TLINK only), **0x168** (×1),
  0x1fe (×2), 0x20c (×2), 0x254 (×3), 0x289 (×14),
  0x39e (×15), 0x3b6 (×17), 0x3dd (×9), 0x3fd (×7),
  0x65c (×27), 0x667 (×27), **0x672** (×13), 0x6b3 (×1),
  0x6be (×1), 0x6c9 (×1), 0x6d4 (×13), 0x6e5 (×9),
  **0x6f6** (×1), **0x74e** (×18), **0x821** (×2),
  **0x8ff** (×1), 0x9b6 (×2), **0x9d1** (×14), **0xb7a** (×12),
  **0xba0** (×2).

Framed prologues (parent scan): 0x6e, 0xb2, 0x168, 0x2be, 0x672,
0x69d, 0x6f6, 0x714, 0x74e, 0x821, 0x8ff, 0x9d1, 0xa61, 0xaf5,
0xb7a, 0xba0, 0xbc6, 0xc97. Note several far-called frameless
entries live INSIDE the framed spans (0x1fe/0x20c/0x254/0x289
inside f168's span, 0x39e…0x3fd inside f2be's span, 0x6b3…0x6e5
inside f69d/f6f6's spans, 0x9b6 inside f8ff's span) — boundaries
for those spans need the jump-target treatment, not the
prologue scan.

TLINK (`0e e8`) sites inside seg34 (byte-pattern census;
targets are same-segment): 0x1cc→0x148, 0x21c→0x148,
0x232→0x65c, 0x23a→0x667, 0x2f4→0x714, 0x343→0xb2, 0x347→0x9d1,
0x34c→0x74e, 0x351→0xb7a, 0x3df→0x39e, 0x3ec→0x3b6, 0x3f6→0x3b6,
0x692→0x69d, 0xb95→0xbc6, 0xbbb→0xc97.

## Matched so far (Phase 54)

All in the DS=0x1f0b record/mouse family; every absolute ref is
an offset inside segment 0x1f0b (the far DATA SegInfo #55),
db-spelled raw — no `--dgroup` anywhere in this cluster.

| Function | Seg | Size | File | How |
|---|---|---|---|---|
| s34_f6e | 0x6e–0xb1 | 68 | 0x14eee | framed, record search (zero-field), attempt1_s34_f6e.c, plain match.py |
| s34_fb2 | 0xb2–0x10b | 90 | 0x14f32 | framed, record search (range), attempt1_s34_fb2.c, plain match.py |
| s34_f10c | 0x10c–0x116 | 11 | 0x14f8c | frameless, returns [0x250e]; probe_s34_cluster |
| s34_f117 | 0x117–0x121 | 11 | 0x14f97 | frameless, returns [0x251e]; probe_s34_cluster |
| s34_f122 | 0x122–0x147 | 38 | 0x14fa2 | frameless, mouse int 33h fn 3 gated on [0x2514]; probe_s34_cluster |
| s34_f148 | 0x148–0x167 | 32 | 0x14fc8 | frameless, mouse-button wait loop; TLINK-called by f168; probe_s34_cluster |

fb2's tentative 182-byte span (0xb2–0x167) is exactly this
five-entry cluster (fb2 + the four frameless siblings) — no
statics or padding inside it.

## The f2be span (0x2be–0x671, 948 bytes) — Phase 56 census

Eight entries tiling the span exactly, no gaps, no statics, no
padding (sizes sum to 948). Boundaries from the linear sweep
confirmed by jump-target analysis (every internal branch target
lands inside its own entry) and the caller census below.

| Entry | Seg range | Size | File | Callers |
|---|---|---|---|---|
| **s34_f2be** (framed) | 0x2be–0x39d | 224 | 0x1513e | **None in the EXE image** — no far call/jmp, no far pointer, no near/TLINK call. It is the mouse-driver event handler installed by s34_f168 via int 33h fn 0xc (ES=0x1288, DX=0x2be, mask CX=1); reached only through the mouse driver. cli/pushf head, VGA CRTC/GDC save-restore around TLINK calls to f714/fb2/f9d1/f74e/fb7a, reentrancy flag [0x252a] in segment 0x1f0b. |
| s34_f39e | 0x39e–0x3b5 | 24 | 0x1521e | far ×15; TLINK from f3dd at 0x3df. Saves [0x2512]→[0x2532], zeroes [0x2512]. |
| s34_f3b6 | 0x3b6–0x3c7 | 18 | 0x15236 | far ×17; TLINK from f3dd at 0x3ec/0x3f6. Restores [0x2532]→[0x2512] (f39e's pair). |
| s34_f3c8 | 0x3c8–0x3dc | 21 | 0x15248 | **No caller found** — no far call/jmp, no far pointer, no near/TLINK call, no jump into it anywhere in the EXE image. Getter: returns [0x2516] if [0x2514]≠0, else AX preserved (two retf exits, 0x3d7/0x3dc). Entry by shape (push ds / DS switch / retf pair, bracketed by sibling retfs); presumably reached via a runtime-built pointer or an overlay alias segment. |
| s34_f3dd | 0x3dd–0x3fc | 32 | 0x1525d | far ×9. Keyboard status: TLINK-calls f39e, int 16h fn 0x11, returns 1/0 via f3b6 restore. |
| s34_f3fd | 0x3fd–0x65b | 607 | 0x1527d | far ×7. Keyboard read + translation: int 16h fn 0x10, then a ~60-case cmp chain mapping key codes to values 0x0–0x92, falling through to a scan of the head data table at cs:0x6 (records {0, value, key, 0}, BX from 6, limit 0x6a — **this is the consumer of the 0x6–0x6d table** left open in Phase 54). |
| s34_f65c | 0x65c–0x666 | 11 | 0x154dc | far ×27; TLINK from f20c at 0x232. Returns [0x2518]. |
| s34_f667 | 0x667–0x671 | 11 | 0x154e7 | far ×27; TLINK from f20c at 0x23a. Returns [0x251a]. |

TLINK sites inside the span: 0x2f4→0x714 (nop after),
0x343→0xb2 (NO nop), 0x347→0x9d1 (nop), 0x34c→0x74e (nop),
0x351→0xb7a (nop) — all inside f2be; 0x3df→0x39e (no nop),
0x3ec→0x3b6 (no nop), 0x3f6→0x3b6 (no nop) — inside f3dd.
Near calls inside the span: none besides the TLINK pairs.

## The f6f6 / f714 / f74e spans (0x6f6–0x820) — Phase 57 census

Three framed spans, each containing exactly ONE function — no
frameless siblings, no statics, no padding inside any of them.
Boundaries from the linear sweep confirmed by jump-target
analysis (every branch target lands inside its own entry) and
the caller census (no far/TLINK entry inside any span other
than its head). The extra `cb` bytes inside f714/f74e are
internal early-exit epilogues, not entry points: the code
after each is reached only by internal branches.

| Entry | Seg range | Size | File | Callers |
|---|---|---|---|---|
| **s34_f6f6** (framed) | 0x6f6–0x713 | 30 | 0x15576 | far ×1. Position setter: DS→0x1f0b, [0x2528]=1 (update flag), [0x2522]=p0, [0x2524]=p1. Single retf at 0x713; f714 follows immediately. |
| **s34_f714** (framed) | 0x714–0x74d | 58 | 0x15594 | **No far callers** — TLINK-called only by s34_f2be at 0x2f4 (nop after; args bx, dx, cx>>1). Gated setter: DS pushed TWICE (popped twice in both exits); if (p2&3)==0 return via the mid-function epilogue at 0x729, else [0x2526]=p2&3, [0x2520]=1, [0x2528]=1, [0x2522]=p0, [0x2524]=p1, AX=0. |
| **s34_f74e** (framed) | 0x74e–0x820 | 211 | 0x155ce | far ×18; TLINK from f2be at 0x34c (nop after). Mouse-cursor background save: early return (epilogue at 0x76b) if [0x250e]==0 and [0x252c]≠0; else [0x252c]=1, ES=0x1f0b, DS=0xa000+4·byte[0x235e] (read after the DS switch, so a 0x1f0b offset), clipped rect (p0>>2 + p1·0x50, width vs 0x50-quads edge, height 0x10 vs 0xc8) written as header words to the save buffer at ES:0x2536, then the 4 planes copied in via GDC read-map (0x3ce idx 4) with row stride 0x4e. Ends 0x820; f821 follows immediately. |

All three matched in Phase 57, attempt 1 each, plain match.py,
no options (DS=0x1f0b world, all absolute refs db-spelled raw):
f6f6 via attempt1_s34_f6f6.c (transcription stops at pop ds,
BCC appends 5d cb); f714 via attempt1_s34_f714.c (mid-function
epilogue's 5d cb db-spelled, Phase 55); f74e via
attempt1_s34_f74e.c (Phase 53 frame variant: 83 ec 06 head /
8b e5 tail db-spelled, mid epilogue's 5d cb db-spelled too).

## The f821 / f8ff / f9d1 spans (0x821–0xa60) — Phase 58 census

Three framed spans holding four entries: f8ff's tentative
210-byte span hides the frameless f9b6 immediately after
f8ff's final retf; the other two spans are single functions.
Boundaries from the linear sweep confirmed by jump-target
analysis (every branch target lands inside its own entry)
and the caller census (no far/TLINK entry inside any span
other than the ones listed). All four are the mouse-cursor
save/restore family in the DS=0x1f0b world; every absolute
ref db-spelled raw, no `--dgroup`/`--patch` anywhere.

| Entry | Seg range | Size | File | Callers |
|---|---|---|---|---|
| **s34_f821** (framed) | 0x821–0x8fe | 222 | 0x156a1 | far ×2. Second background save (sibling of f74e): early return via the mid-function epilogue at 0x84b if [0x250e]==0 AND [0x2510]==0 AND [0x252c]≠0; sets [0x252c]=1 when it was 0. Video segment 0xa000 + 4·(1 − byte[0x235e]) — the 1−x form, with `xor al,al` (32 c0) where f74e/f8ff use `sub al,al`. Header + 4 planes written to the save buffer at ES:0x29e6 (f74e/f8ff use 0x2536); GDC read-map index written once before the plane loop. |
| **s34_f8ff** (framed) | 0x8ff–0x9b5 | 183 | 0x1577f | far ×1. The unconditional save: f74e's body minus its head gate (no [0x250e]/[0x252c] check, no flag set), buffer at ES:0x2536, video segment 0xa000 + 4·[0x235e]. Single retf at 0x9b5. |
| s34_f9b6 (frameless) | 0x9b6–0x9d0 | 27 | 0x15836 | far ×2. Buffer copy: DS=ES=0x1f0b, `rep movsw` of 0x258 words from DS:0x29e6 (f821's buffer) to ES:0x2536 (the f74e/f8ff buffer). |
| **s34_f9d1** (framed) | 0x9d1–0xa60 | 144 | 0x15851 | far ×14; TLINK from f2be at 0x347 (nop after). The restore: early return via the mid-function epilogue at 0x9ed if [0x2510]==0; else reads the save-buffer header at DS:0x2536 (dest offset, width byte, height), ES = video segment 0xa000 + 4·[0x235e], and for each plane mask BL = 1, 2, 4, 8 programs the sequencer map-mask (0x3c4 index 2) and `stosw`s the rows back with stride 0x4e. Ends 0xa60; fa61 follows immediately. |

All four matched in Phase 58, attempt 1 each, no options:
f821 via attempt1_s34_f821.c (plain match.py; Phase 53 frame
variant + Phase 55 db-spelled mid epilogue), f8ff via
attempt1_s34_f8ff.c (plain match.py; Phase 53 frame variant,
only epilogue is the tail), f9d1 via attempt1_s34_f9d1.c
(plain match.py; Phase 53 + Phase 55 variants), f9b6 via
probe_s34_span58.py (frame patch, zero DGROUP fixups).

## The fa61 / faf5 / fb7a spans (0xa61–0xb9f) — Phase 59 census

Three framed spans, each containing exactly ONE function — no
frameless siblings, no statics, no padding inside any of them.
Boundaries from the linear sweep confirmed by jump-target
analysis (every branch target lands inside its own entry) and
the caller census (no far/TLINK entry inside any span other
than its head). All three are in the DS=0x1f0b world; every
absolute ref db-spelled raw, no `--dgroup`/`--patch` anywhere.

| Entry | Seg range | Size | File | Callers |
|---|---|---|---|---|
| **s34_fa61** (framed) | 0xa61–0xaf4 | 148 | 0x158e1 | **No far or TLINK caller in the load image** (absent from the Phase 54 census; presumably overlay- or pointer-called). The "other-page" restore (sibling of f9d1): early return via the mid-function epilogue at 0xa7e if [0x2510]==0; else ES = 0xa000 + 4·(1 − byte[0x235e]) — the 1−x form with `xor al,al` (32 c0), as in f821's save — computed BEFORE the header read (f9d1 reads the header first and uses the [0x235e] form with `sub al,al`). Header from DS:0x2536 (dest → [bp-2], width byte → [bp-6], height → [bp-4]), then the 4 planes (BL = 1, 2, 4, 8) written back via the sequencer map-mask (0x3c4 index 2) with row stride 0x4e. |
| **s34_faf5** (framed) | 0xaf5–0xb79 | 133 | 0x15975 | **No far or TLINK caller in the load image** (same status as fa61). The fixed-segment restore: same gate and header read as fa61, but ES = 0xa800 flat — the only sibling with NO [0x235e] page computation at all. Plane loop identical to fa61/f9d1. Mid-function epilogue at 0xb12. |
| **s34_fb7a** (framed) | 0xb7a–0xb9f | 38 | 0x159fa | far ×12; TLINK from f2be at 0x351 (nop after). Gated dispatcher: if [0x250e]≠0, loads BX = p0 ([bp+6]), CX = p1 ([bp+8]) and TLINK-calls s34_fbc6 (site at 0xb95, `0e e8 2d 00`, nop after); if [0x250e]==0 it returns at once. No locals, no `sub sp`, and correspondingly no `8b e5` in its epilogue. fba0's prologue follows at 0xba0. |

All three matched in Phase 59, attempt 1 each, plain match.py,
no options: fa61 via attempt1_s34_fa61.c (Phase 53 frame
variant + Phase 55 db-spelled mid epilogue), faf5 via
attempt1_s34_faf5.c (same variants), fb7a via
attempt1_s34_fb7a.c (f6f6 tail pattern: transcription stops at
pop si, BCC appends 5d cb; the outbound TLINK call db-spelled
raw with its original displacement and trailing nop).

## The fba0 / fbc6 / fc97 spans (0xba0–0xd6b) — Phase 60 census

The final three framed spans, each containing exactly ONE
function — no frameless siblings, no statics, no padding inside
any of them. Boundaries from the linear sweep confirmed by
jump-target analysis (every branch target lands inside its own
entry) and the caller census (no far/TLINK entry inside any span
other than the ones listed). All three are in the DS=0x1f0b
world; every absolute ref db-spelled raw, no `--dgroup`/`--patch`
anywhere.

| Entry | Seg range | Size | File | Callers |
|---|---|---|---|---|
| **s34_fba0** (framed) | 0xba0–0xbc5 | 38 | 0x15a20 | far ×2. Gated dispatcher, the twin of s34_fb7a with the other callee: DS→0x1f0b, and if [0x250e]≠0 it loads BX = p0 ([bp+6]), CX = p1 ([bp+8]) and TLINK-calls s34_fc97 (site at 0xbbb, `0e e8 d8 00`, nop after); if [0x250e]==0 it returns at once. DX (fc97's third register input) is the [0x250e] value itself. No locals, no `sub sp`, no `8b e5` in the epilogue (fb7a/f6f6 tail pattern). |
| **s34_fbc6** (framed) | 0xbc6–0xc96 | 209 | 0x15a46 | **No far callers** — TLINK-called only by s34_fb7a at 0xb95 (nop after). The cursor-glyph draw: register inputs BX = x, CX = y, DX = source offset id. Early return via the mid-function epilogue at 0xbda if DX==0; else [bp-2] = [0x9b0e] + (DX−1)·16 (glyph record base, used as the source segment), ES = 0xa000 + 4·byte[0x235e] + CX·5 (AX = (byte<<8)<<2 via `mov ah,al`/`xor al,al` 32 c0, then `add ax,dx`, then `add ax,0xa000`), height min(0xc8−CX, 0x10) in [bp-4], plane mask AH = 1<<(BX&3), width-in-quads BL = min(0x140−BX, 0x10); per plane it programs the sequencer map-mask (0x3c4 idx 2, data 0x3c5) and walks the glyph rows from DS:0 writing nonzero bytes to ES:DI with row stride 0x50, skipping 0x10−BH source bytes per row; AH doubles per plane, wrapping via `inc dx` (next quad column) past 8. One `90` padding byte inside at 0xc70 (after the `eb 07` jmp over the stosb block). |
| **s34_fc97** (framed) | 0xc97–0xd6b | 213 | 0x15b17 | **No far callers** — TLINK-called only by s34_fba0 at 0xbbb (nop after). The other-page draw: fbc6's body re-read from its own raw bytes, differing ONLY in the video-segment computation — ES = 0xa000 + 4·(1 − byte[0x235e]) + CX·5 (the 1−x form: `mov ax,1` / `sub ax,[0x235e]`, `xor al,al` 32 c0, and `add ax,0xa000` BEFORE `add ax,dx`; fbc6 adds dx first). All relative branch displacements identical to fbc6's. Ends exactly at segment end (maxoff 0xd6c). |

All three matched in Phase 60, attempt 1 each, plain match.py,
no options: fba0 via attempt1_s34_fba0.c (fb7a pattern:
transcription stops at pop si, BCC appends 5d cb; the outbound
TLINK call db-spelled raw with its original displacement and
trailing nop); fbc6 via attempt1_s34_fbc6.c and fc97 via
attempt1_s34_fc97.c (Phase 53 frame variant: `83 ec 04` head /
`8b e5` tail db-spelled; Phase 55 db-spelled mid-function
epilogue; both unconditional jmps db-spelled with their original
displacements, f2be pattern).

## Segment accounting so far

- 0x0–0x5: predecessor overlap fragment (not surface).
- 0x6–0x6d: data table (104 bytes, not matchable surface;
  consumer identified in Phase 56: s34_f3fd's fall-through
  table scan).
- 0x6e–0x167: six functions, all matched (250 bytes).
- 0x168–0x2bd: f168 cluster, all matched (Phase 55).
- 0x2be–0x671: the f2be span — eight functions, ALL MATCHED
  in Phase 56 (948 bytes): f2be framed 224
  (attempt1_s34_f2be.c, plain match.py, no options);
  f39e 24, f3b6 18, f3c8 21, f3dd 32, f3fd 607, f65c 11,
  f667 11 via probe_s34_span56.py (frame patch, zero DGROUP
  fixups; f3dd needed attempt 2 — push ds precedes push es).
- 0x672–0x6f5: f672 + f69d cluster, all matched (Phase 55).
- 0x6f6–0x820: f6f6 (30), f714 (58), f74e (211) — ALL
  MATCHED in Phase 57, attempt 1 each, plain match.py, no
  options (299 bytes; see the Phase 57 census above).
- 0x821–0xa60: f821 (222), f8ff (183), f9b6 (27,
  frameless), f9d1 (144) — ALL MATCHED in Phase 58,
  attempt 1 each, no options (576 bytes; see the
  Phase 58 census above).
- 0xa61–0xb9f: fa61 (148), faf5 (133), fb7a (38) — ALL
  MATCHED in Phase 59, attempt 1 each, plain match.py, no
  options (319 bytes; see the Phase 59 census above).
- 0xba0–0xd6b: fba0 (38), fbc6 (209), fc97 (213) — ALL
  MATCHED in Phase 60, attempt 1 each, plain match.py, no
  options (460 bytes; see the Phase 60 census above).

**Final accounting: 6 (overlap fragment) + 104 (data table) +
3326 (code, 39 functions, all matched) = 3436 = 0xd6c =
maxoff. The segment tiles exactly with nothing unaccounted.
SegInfo #34 is COMPLETE.**
