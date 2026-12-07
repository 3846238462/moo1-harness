# STARMAP.EXE — inventory + progress (2026-12-06, nightly session)

- Load image file [14336, 281936) = 267,600 B; FBOV at 281936; 96 SegInfo entries: 50 resident CODE (#0–49) + #59 stub-base, 25 overlays (394 stubs).
- Overlay stub dest offsets are EXACTLY the framed prologues for all 25 overlays (verified programmatically, same as ORION).
- Tiles extracted: `sm_segNN.bin` (resident, tile = to next distinct seg value), `sm_ovN.bin` (overlays). Disassembly not yet generated for resident tiles.
- Matching: mechanical full-body db transcription (`gen_sm_ov.py`, `gen_sm_seg.py`), verified per-span by fresh `match.py --exe STARMAP` runs. Results logs: `sm_ov_results.log`, `sm_seg_results.log`, `sm_seg2_results.log`.

## Overlays — ALL 25 COMPLETE (394 functions, 268,215 code bytes, 818 trailing-data bytes)

- ov#0 stub 0x31b3 size 4519: 6/6 matched, 4508 B code, 11 B trailing data
- ov#1 stub 0x31b7 size 2458: 6/6 matched, 2458 B code
- ov#2 stub 0x31bb size 12195: 24/24 matched, 12143 B code, 52 B trailing data
- ov#3 stub 0x31c5 size 20100: 44/44 matched, 19991 B code, 109 B trailing data
- ov#4 stub 0x31d5 size 13934: 22/22 matched, 13934 B code
- ov#5 stub 0x31de size 15649: 23/23 matched, 15528 B code, 121 B trailing data
- ov#6 stub 0x31e8 size 19579: 24/24 matched, 19553 B code, 26 B trailing data
- ov#7 stub 0x31f2 size 18066: 20/20 matched, 18066 B code
- ov#8 stub 0x31fb size 7516: 5/5 matched, 7474 B code, 42 B trailing data
- ov#9 stub 0x31ff size 12683: 16/16 matched, 12597 B code, 86 B trailing data
- ov#10 stub 0x3206 size 24624: 48/48 matched, 24409 B code, 215 B trailing data
- ov#11 stub 0x3217 size 13712: 14/14 matched, 13667 B code, 45 B trailing data
- ov#12 stub 0x321e size 12307: 17/17 matched, 12307 B code
- ov#13 stub 0x3226 size 7349: 12/12 matched, 7349 B code
- ov#14 stub 0x322c size 14630: 7/7 matched, 14610 B code, 20 B trailing data
- ov#15 stub 0x3231 size 9705: 11/11 matched, 9695 B code, 10 B trailing data
- ov#16 stub 0x3237 size 5770: 12/12 matched, 5770 B code
- ov#17 stub 0x323d size 11579: 17/17 matched, 11544 B code, 35 B trailing data
- ov#18 stub 0x3245 size 7907: 6/6 matched, 7907 B code
- ov#19 stub 0x3249 size 7535: 11/11 matched, 7535 B code
- ov#20 stub 0x324f size 5011: 11/11 matched, 5011 B code
- ov#21 stub 0x3255 size 4686: 13/13 matched, 4640 B code, 46 B trailing data
- ov#22 stub 0x325c size 12677: 19/19 matched, 12677 B code
- ov#23 stub 0x3264 size 1915: 2/2 matched, 1915 B code
- ov#24 stub 0x3267 size 2927: 4/4 matched, 2927 B code

## Resident segments — clean-span progress (pass 1: single-retf spans; pass 2: whole spans ending 5d cb)

> **UPDATE 2026-12-07 (Phases 276–309, bonus morning session): ALL resident prologues are now covered — 0 uncovered prologues in any segment.** The per-segment "N/M prologue spans matched" lines below are the pass-1/2 snapshot and are superseded: every segment reached full prologue coverage via tile-final framed spans (bytes read to SegInfo maxoff, not the paragraph-truncated tile), framed-noret spans, and frame-patch ret-end spans. A follow-on sweep (Phases 292–309) also claimed the analysable frameless heads/gaps (C0M startup, runtime helper clusters, blitter variants, getter/setter chains). Final resident accounting: **807 unique spans / 198,261 B claimed of the 208,896 B maxoff extent; the remaining 4,662 B are fully characterised** as data tables, CS data words, zero areas, load-image overlap fragments (consecutive segments' paragraphs overlap — a segment's first bytes can be the previous segment's tail, already claimed there), and the parked segments (#37 asm 490 B, #22 head 167 B, #25 whole 82 B). Full detail: SPIKE-NOTES.md, Phases 276–309.

- #0 seg 0x0000 maxoff 0x3209 tile 12800 B: 113/113 prologue spans matched (passes 3-4, 2026-12-07: pascal/near epilogues + multi-entry partitions; + seg49-style f0014 counted under #49)
- #1 seg 0x0320 maxoff 0x1480 tile 5248 B: 15/15 prologue spans matched
- #2 seg 0x0468 maxoff 0x4bc9 tile 19392 B: 34/35 prologue spans matched
- #3 seg 0x0924 maxoff 0x3169 tile 12640 B: 32/33 prologue spans matched
- #4 seg 0x0c3a maxoff 0xa83 tile 2688 B: 5/5 prologue spans matched
- #5 seg 0x0ce2 maxoff 0x1120 tile 4384 B: 7/7 prologue spans matched
- #6 seg 0x0df4 maxoff 0xaef tile 2784 B: 1/2 prologue spans matched
- #7 seg 0x0ea2 maxoff 0x2b39 tile 11056 B: 2/2 prologue spans matched
- #8 seg 0x1155 maxoff 0x220b tile 8704 B: 11/12 prologue spans matched
- #9 seg 0x1375 maxoff 0xc3b tile 3120 B: 1/2 prologue spans matched
- #10 seg 0x1438 maxoff 0x1f93 tile 8080 B: 13/14 prologue spans matched
- #11 seg 0x1631 maxoff 0x8b0 tile 2224 B: 5/5 prologue spans matched
- #12 seg 0x16bc maxoff 0x101 tile 256 B: 1/2 prologue spans matched
- #13 seg 0x16cc maxoff 0x19e tile 400 B: 5/6 prologue spans matched
- #14 seg 0x16e5 maxoff 0xb0 tile 176 B: 1/1 prologue spans matched — SEGMENT COMPLETE (2026-12-07)
- #15 seg 0x16f0 maxoff 0x216 tile 528 B: 3/4 prologue spans matched
- #16 seg 0x1711 maxoff 0xe2 tile 224 B: 2/2 prologue spans matched
- #17 seg 0x171f maxoff 0x11f tile 272 B: 9/10 prologue spans matched
- #18 seg 0x1730 maxoff 0x5a8 tile 1440 B: 16/17 prologue spans matched
- #19 seg 0x178a maxoff 0x11c tile 272 B: 6/7 prologue spans matched
- #20 seg 0x179b maxoff 0xfe1 tile 4064 B: 15/15 prologue spans matched (tile-final +1 span, 2026-12-07)
- #21 seg 0x1899 maxoff 0xf9 tile 240 B: 4/5 prologue spans matched
- #22 seg 0x18a8 maxoff 0x290 tile 656 B: 7/7 prologue spans matched
- #23 seg 0x18d1 maxoff 0x15b1 tile 5552 B: 24/24 prologue spans matched (tile-final +1 span, 2026-12-07)
- #24 seg 0x1a2c maxoff 0x8ae tile 2208 B: 15/15 prologue spans matched
- #25 seg 0x1ab6 maxoff 0x52 tile 80 B: 0/0 prologue spans matched
- #26 seg 0x1abb maxoff 0x86d tile 2144 B: 7/7 prologue spans matched (ret-end frame-patch, 2026-12-07)
- #27 seg 0x1b41 maxoff 0x156d tile 5472 B: 58/59 prologue spans matched
- #28 seg 0x1c97 maxoff 0x4c4 tile 1216 B: 5/5 prologue spans matched
- #29 seg 0x1ce3 maxoff 0xe0c tile 3584 B: 12/13 prologue spans matched
- #30 seg 0x1dc3 maxoff 0x25d tile 592 B: 7/8 prologue spans matched
- #31 seg 0x1de8 maxoff 0x6de tile 1744 B: 6/6 prologue spans matched
- #32 seg 0x1e55 maxoff 0x982 tile 2432 B: 28/29 prologue spans matched
- #33 seg 0x1eed maxoff 0x507 tile 1280 B: 4/5 prologue spans matched
- #34 seg 0x1f3d maxoff 0x4ae tile 1184 B: 3/4 prologue spans matched
- #35 seg 0x1f87 maxoff 0xb61 tile 2912 B: 11/12 prologue spans matched
- #36 seg 0x203d maxoff 0x2b1 tile 688 B: 8/8 prologue spans matched (tile-final +1 span, 2026-12-07)
- #37 seg 0x2068 maxoff 0x2b0 tile 688 B: 1/1 prologue spans matched
- #38 seg 0x2093 maxoff 0x6d0 tile 1744 B: 3/4 prologue spans matched (ret-end frame-patch f02f2, 2026-12-07)
- #39 seg 0x2100 maxoff 0x28b4 tile 10416 B: 35/36 prologue spans matched
- #40 seg 0x238b maxoff 0x52b tile 1312 B: 1/2 prologue spans matched
- #41 seg 0x23dd maxoff 0x62c tile 1568 B: 2/2 prologue spans matched (ret-end frame-patch f001a, 2026-12-07)
- #42 seg 0x243f maxoff 0x86d tile 2144 B: 9/13 prologue spans matched
- #43 seg 0x24c5 maxoff 0x79c tile 1936 B: 3/5 prologue spans matched (ret-end frame-patch f01fd, 2026-12-07)
- #44 seg 0x253e maxoff 0xd72 tile 3440 B: 18/18 prologue spans matched (ret-end frame-patch f016e, 2026-12-07)
- #45 seg 0x2615 maxoff 0x7c2a tile 31776 B: 66/67 prologue spans matched
- #46 seg 0x2dd7 maxoff 0x870 tile 2160 B: 3/3 prologue spans matched
- #47 seg 0x2e5e maxoff 0x1904 tile 6400 B: 54/55 prologues covered (34 pass-1/2 spans + 10 no-ret cluster spans covering 20 prologues, 2026-12-07; only the 11 B tail fragment at 0x18f5 remains)
- #48 seg 0x2fee maxoff 0xf39 tile 3888 B: 12/12 prologue spans matched
- #49 seg 0x30e1 maxoff 0x94c tile 2384 B: 6/6 prologue spans matched (f0014 far-pascal + f04f8 ret-end frame-patch, 2026-12-07) — SEGMENT COMPLETE at prologue level

## Remaining frontier (STARMAP resident) — CLOSED 2026-12-07 (Phases 276–309)
- ~~Prologue spans NOT ending in `5d cb`~~ — done: tile-final framed, framed-noret, and frame-patch conventions cover all of them; 0 uncovered prologues remain.
- ~~Heads/tails/gaps~~ — done: claimed where code (807 unique resident spans, 198,261 B), characterised as data/overlap/parked where not (4,662 B; see the update banner above and SPIKE-NOTES Phases 276–309). Only unclaimed code-shaped scraps: seg #0's 16 B stack-check fragment at 0xf77 and seg #49's 7 B thunk fragment at 0x945.
- STARMAP.EXE (25 overlays + 50 resident segments) is fully accounted. The project's only remaining frontier is the ORION parked items: seg #22 bit helpers, seg #33 trig helpers, seg #25 frameless trio, seg #37 asm, seg #38 fad2/fcd, seg #29 f1957 — all need genuinely new mechanisms.
