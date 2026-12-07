# SegInfo #37 structure (seg 0x1ba7, ORION.EXE) — SCOPED 2026-11-29

File base 0x1e070, length 0x190e (6,414 bytes), tiles exactly to
seg #38's base (0x1f970). Disassembly: `harness/s37_dis.txt`,
binary slice: `harness/seg37.bin`.

## Verdict: hand-written assembly module — PARKED as a whole segment

This is NOT a BCC C segment. Every entry uses the asm prologue
`55 8b ec 1e 56 57` (push bp; mov bp,sp; push ds; push si; push di)
with CS-relative data tables (`2e`-prefixed accesses), DS juggling
(`mov ds, cs`-style), pushf/cli critical sections, and near calls
spelled `0e e8` (push cs; call). BCC 3.1 never emits any of these.
The 55 `55 8b ec` hits are asm frame setups (and some are false
positives inside larger asm routines, e.g. at 0x7f5/0x7ff/0x809,
which are continuation points of the routine at 0x787 that patch
the caller's stack slot at [bp+2]).

Functionally it is a low-level event/message subsystem: a
dispatcher at 0x3fc searches a CS table (entries at cs:0x12e,
4 bytes each, id + handler) for an event id in AX, and a field of
~40 six-byte thunks at 0xc7e–0xef1 (`mov ax, <id>; jmp 0x3fc`,
ids 0x7b–0xb5+) forwards to it. Routines at 0x722 (the most-called
entry from C code, 15 far calls EXE-wide), 0x787, 0x104d, 0x128d,
0x162e, 0x1836, 0x18ff manage the queue tables in CS space.

## Relation to the C segments

C functions in other segments far-call this module's API:
0x6d7 ×1, 0x722 ×15, 0xa2b ×2, 0xb55 ×2, 0xb7b ×4, 0xb81 ×2,
0xc7e ×2, 0xc84 ×2, 0xc90 ×2, 0xc96 ×5, 0xcc0 ×1, 0xcc6 ×1,
0xccc ×1, 0xcd2 ×1, 0xcd8 ×1, 0xcde ×1, 0xce4 ×1, 0xcfc ×1,
0xd02 ×1, 0xd0e ×3, 0xd14 ×1, 0xd20 ×2 (whole-EXE census).
Those call sites are already accounted in the matched C functions
(they appear there as ordinary far-call patch entries). No far
JMP (ea) targets 0x1ba7 anywhere in the EXE.

Head bytes 0x0–0xa are the tail of a predecessor function
(epilogue fragment: mov ax,di; jmp; pop di/si/ds... retf) — the
usual paragraph-overlap phenomenon, not live surface here. The
segment's own tail (last routine at 0x18ff) overruns into seg
#38's head by 0xe bytes (see seg38_structure.md).

## Status

PARKED (2026-11-29, Phase 73 scoping): not matchable with the
BCC C toolchain. Revisit only if the project ever takes on
byte-exact assembly reproduction as a goal in itself.

## Phase 316 CLOSURE (2026-12-07) — segment fully accounted
Boundary analysis (far-call census + retf census + per-region reads) proved a complete tiling; every unit was then matched by db transcription, attempt 1 each. Claimed: 61 units / 5,200 B — tail [0xef2,0x190e) 27 units/2,588 B; thunk field [0xc7e,0xd86) exactly 44×6 B = 264 B (this note's earlier "0xc7e–0xef1" range was approximate); frameless pair [0xe80,0xef2) 114 B; middle [0x3c4,0xc7e) 31 units/2,234 B. Characterised data: [0,0x0a) predecessor tail; [0x0a,0x3c4) 954 B CS data (zero field, handler table at cs:0x12e, "Test" installed-magic at 0x1ba — compared by the int-08h handler at 0x4c9); [0xd86,0xe80) 250 B (13 id/handler pairs, "VOC\0", queue field). Interior `55 8b ec` hits (0x7f5/0x7ff/0x809/0x81a/0x87b/0x9a9/0x9b3/0xbdc) are the module's [bp+2]-patch idiom, not entries. Full record: SPIKE-NOTES.md Phase 316. **SegInfo #37 COMPLETE — the project's parked list is empty.**
