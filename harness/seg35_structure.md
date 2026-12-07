# SegInfo #35 structure (seg 0x135e, ORION.EXE) — SCOPED 2026-11-29

File base 0x15be0, tile span 0x7c30 (31,792 bytes) up to seg #36
(0x1b21, file base 0x1d810). Binary slice: `harness/seg35.bin`,
disassembly: `harness/s35_dis.txt`. SegInfo maxoff is ≥ 0x7c34
(resolved 2026-11-30, Phase 76): the final function f7be5 ends in
a plain `cb` retf whose 4 epilogue bytes (`5f 5e 5d cb`) live in
seg #36's tile head — the Phase 61 "predecessor fragment" is
f7be5's tail.

## Verdict: BCC C segment — the largest remaining C surface

Classic BCC 3.1 medium-model codegen throughout: framed far
functions (`55 8b ec`, most with `83 ec` frame or `56 57` register
saves), DGROUP globals, caller-cleanup far calls. The head bytes
0x0–0xb are a predecessor epilogue fragment (overlap), first live
function at 0xc (2,250-byte span, calls seg #34 functions).

## Prologue census (67 `55 8b ec` hits)

0xc, 0x8d6, 0x8e1, 0x8ec, 0x8f7, 0x902, 0x90c, 0xdb2, 0x11fa,
0x1fa6, 0x20be, 0x218e, ... 0x7b44, 0x7b4f, 0x7b5f, 0x7b99,
0x7bd3, 0x7be5 (full list derivable from seg35.bin; note the
0x8d6–0x90c cluster is six entries 11 bytes apart — likely small
getter/setter-style functions or a false-prologue run, to be
resolved when the head region is worked).

Span sizes: 9 spans ≥ 1,000 B (largest: 0x69df 3,897 B; 0x5c14
3,531 B; 0x11fa 3,500 B; 0x4932 2,724 B; 0xc 2,250 B), 18 spans
300–999 B, 40 spans < 300 B.

## Entry census (far CALL 9a into 0x135e, whole EXE)

15 distinct targets: 0x1fa6 ×1, 0x218e ×2, 0x228f ×1, 0x34a4 ×1,
0x3bf6 ×8, 0x3e84 ×4, 0x3f7a ×1, 0x48fe ×4, 0x5a84 ×1, 0x5a8e ×2,
0x5b57 ×2, 0x5ba1 ×1 (+3 more in the full census). Most-called:
0x3bf6 (×8), 0x3e84 (×4), 0x48fe (×4). CORRECTION (2026-11-30,
Phase 74): all three DO sit on `55 8b ec` prologues — they are
ordinary framed entries (spans 251 / 246 / 23 bytes); the scoping
census note was wrong.

## Progress (2026-12-01, Phases 74–90)

**53 of 67 spans MATCHED** (8,002 bytes): 0x8d6, 0x8e1, 0x8ec,
0x8f7, 0x902 (the 0x8d6 cluster = five tiny framed setters/getter,
not false prologues), 0x1fa6, 0x20be, 0x218e, 0x2246, 0x225d,
0x228f, 0x3098, 0x3267, 0x3294, 0x34a4, 0x35f4, 0x373b, 0x390b,
0x391c, 0x3aa6, 0x3ae5, 0x3b39, 0x3b8d, 0x3bf6, 0x3cf1, 0x3e84,
0x3f7a, 0x40b4, 0x4210, 0x4241, 0x441e, 0x469b, 0x47cd, 0x48fe,
0x4915, 0x5642, 0x5a72, 0x5a84, 0x5a8e, 0x5b57, 0x5ba1, 0x5bb6,
0x5be5, 0x7af3, 0x7afe, 0x7b09, 0x7b39, 0x7b44, 0x7b4f, 0x7b5f,
0x7b99, 0x7bd3, 0x7be5.

The segment is built around a 38-byte record table (far-pointer
global at DGROUP 0x9b66, current index at 0x9b60): a record-writer
family (f391c computed, f3aa6/f3ae5/f3b39/f3b8d forwarders with
tags 0–3, f3098 tag 4, f35f4 tag 5, f4241 tag 6, f3bf6 direct
tag 7, f3e84 constant tag 7, f34a4 tag 8, f3f7a tag 9, f3294
tag 10, f40b4 tag 11), a range search (f20be) with caller f218e,
a midpoint publisher (f1fa6), and an interpolation trio
(f441e/f469b/f47cd) that reads/writes through the record's split
far pointer (segment +0x1a, offset +0x22). Field map in
SPIKE-NOTES Phase 82.

Remaining 14 spans: 0xc (2,250), 0x90c (1,190), 0xdb2 (1,096),
0x11fa (3,500), 0x232a (759), 0x2621 (1,038), 0x2a2f (934),
0x2dd5 (707), 0x4932 (2,724), 0x53d6 (620), 0x564d (1,061),
0x5c14 (3,531), 0x69df (3,897), 0x7918 (475).
Parked 2026-12-01 (Phase 90, characterized, not started):
0x232a (switch jump table at 0x25f3), 0x2dd5 (0x5c-byte frame),
0x53d6 (14+ params, loop, near calls), 0x7918 (near calls to
0x69df; s35_dis.txt desyncs before it — slice at 0x7918).

## Suggested approach (for a future session)

Work it like seg #38: resolve span boundaries first (the
0x8d6 cluster and the non-prologue call targets), then take the
small spans (< 300 B) in phases of up to 3, saving the four
2–4 KB monsters for dedicated phases. At ~31 KB this segment is
roughly a third of all remaining C surface in ORION.EXE.
(Update 2026-11-30: boundary resolution and all < 300 B spans are
done except 0x232a+ mid-size work; take the 300–700 B spans next,
monsters last, one per phase.)
(Update 2026-12-01: the 300–700 B band is done except the four
parked spans characterized in SPIKE-NOTES Phase 90; next is
0x2a2f (934 B), then the nine ≥1,000 B monsters one per phase,
0x69df last — four other spans near-call it.)
