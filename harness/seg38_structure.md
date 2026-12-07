# SegInfo #38 structure (seg 0x1d37, ORION.EXE)

File base 0x1f970, maxoff 0xf43, minoff 0xe. A compiler-C segment
(medium model BCC codegen: framed far functions, caller-cleanup
far calls, DGROUP globals) with a same-segment helper (fe6c) that
most functions reach by TLINK conversion. Spans tile exactly:
0xe (head) + 191+1704+861+72+55+100+52+146+56+119+322+215 =
0xf43 = maxoff, no gaps.

## Head region 0x0–0xd — predecessor overlap, NOT this segment's surface

The 14 bytes `8b ec 1e 56 57 2e a1 66 0e 5f 5e 1f 5d cb` are
byte-identical to seg #37 (0x1ba7) offsets 0x1900–0x190d (verified):
they are the tail of seg #37's last function, whose `55` push bp
sits at seg #37 offset 0x18ff (its full shape: push bp; mov bp,sp;
push ds; push si; push di; mov ax, cs:[0xe66]; pop di; pop si;
pop ds; pop bp; retf). Seg #37's maxoff (0x190e) overruns the
0x1900-byte paragraph distance to seg #38 by 0xe bytes, so the
tail shows through here — the same overlap phenomenon as seg
#39's head (Phase 64). minoff = 0xe marks seg #38's first live
byte (s38_fe). The head is not a frameless entry of this segment
and is not matchable surface here (it belongs to seg #37's
accounting).

## How the segment is entered

- Far CALL (9a) census, whole EXE: targets are span heads only —
  0xcd ×4 (file 0x9daa, 0x9ddc, 0x9e20, 0x9e3c), 0x775 ×1 (file
  0x5c8a), 0xb51 ×1 (file 0x660f), 0xbe9 ×2 (file 0x6ad4, 0x6b07),
  0xc7b ×2 (file 0x6ade, 0x6b24). No far JMP (ea) into 0x1d37
  anywhere. No far call lands in any span interior.
- TLINK-converted calls (`90 0e e8`, all nop-BEFORE) inside the
  segment: fe6c is the hot target (×20, from fcd/f775/fe6c spans),
  fbe9 ×4 (from fcb3 span + f775 span), f775 ×2, fbb5 ×2 (both
  from f775 span), fd2a ×1, and **s38_fe ×1 (site 0x880, inside
  the f775 span)**.
- s38_fad2 and s38_fb1a have **no caller of any kind** in the
  image (no far call, no TLINK site, no near call, no stored far
  pointer to their heads): census-invisible entries, presumably
  reached from overlay code or via computed pointers (the seg
  #34 fa61/faf5 pattern, Phase 59). Entry rests on prologue
  shape + epilogue closure.
- The one near-call-shaped hit into a span interior (site 0xbd0
  → 0xb01, inside fad2) is a byte coincidence inside the fbb5
  span's code, not a real call: 0xb01 is mid-instruction-stream
  of fad2's call setup and no entry behaviour exists there.

## Span inventory (framed prologues; spans may hide frameless entries — TBD per phase)

| Span | Offsets | Size | Notes |
|---|---|---|---|
| head | 0x000–0x00d | 14 | seg #37 tail overlap (above) |
| s38_fe | 0x00e–0x0cc | 191 | framed, ends `5d cb` at 0xcb; TLINK-called ×1 from f775 span. **Phase 68** |
| s38_fcd | 0x0cd–0x774 | 1704 | framed; far-called ×4 |
| s38_f775 | 0x775–0xad1 | 861 | framed; far ×1, TLINK ×2; TLINK-calls fe/fbb5/fbe9/fe6c |
| s38_fad2 | 0xad2–0xb19 | 72 | framed, ends `5d cb` at 0xb18; no callers. **Phase 68** |
| s38_fb1a | 0xb1a–0xb50 | 55 | framed, ends `5d cb` at 0xb4f; no callers. **Phase 68** |
| s38_fb51 | 0xb51–0xbb4 | 100 | framed; far-called ×1 |
| s38_fbb5 | 0xbb5–0xbe8 | 52 | framed; TLINK ×2 from f775 span |
| s38_fbe9 | 0xbe9–0xc7a | 146 | framed; far ×2, TLINK ×4 |
| s38_fc7b | 0xc7b–0xcb2 | 56 | framed; far-called ×2 |
| s38_fcb3 | 0xcb3–0xd29 | 119 | framed; TLINK-calls fbe9 ×3 |
| s38_fd2a | 0xd2a–0xe6b | 322 | framed; TLINK ×1 |
| s38_fe6c | 0xe6c–0xf42 | 215 | framed; TLINK ×20 (the segment's hot helper); ends at maxoff |

Phase 68 spans (fe, fad2, fb1a) each end exactly at the next
prologue with a single retf — no room for frameless siblings
inside them, and the censuses above show no entry point into
their interiors.
