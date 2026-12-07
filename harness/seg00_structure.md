# SegInfo #0 — seg 0x0000, ORION.EXE resident CODE (the BCC runtime segment)

- File offset: **9728 (0x2600)** = MZ header size (cparhdr 608 · 16); seg value 0x0000, so the segment starts the load image. CS:IP = 0000:0000 — the program entry lives here.
- Size: maxoff 0x3299 = **12,953 bytes**, minoff 0x0000.
- Extracted to `seg00.bin`; disassembly in `seg00_dis.txt` (objdump -m i8086; the linear sweep desyncs in places — treat decode with care, raw bytes are ground truth).
- Census: **115 framed prologues** (`55 8b ec`), plus frameless far-call entries at 0x5fe (×44), 0x618 (×55), 0x627 (×10), 0x6c6 (×28), 0x6e7 (×2), 0xf5b (×1) — the classic hot RTL helper entries (long math / string core) that most modules far-call into. Hottest framed entries: 0x3009 (×60), 0x2fa1 (×56), 0x2478 (×28), 0x2673 (×22).

## Regions

- **0x0000–0x02c7 (712 B) — C0M startup block.** Program entry and runtime init; reproduced as startup bytes in the feasibility spike (Phase 10, `-mm` closes the gap) but never counted in the function scoreboard. Not a function span.
- **0x02c8–0x3298 — 115 framed functions + the frameless helper entries.**

## Status (bonus session 2026-12-03, Phases 194–216; completed 2026-12-04, Phases 217–237)

- ✅ **69 framed functions matched** (4,198 B) — every framed span whose objdump sweep shows exactly one `cb` retf at the span end fell to attempt-1 mechanical full-body db transcription, verified EXACT MATCH at its own offset by fresh `match.py` runs: f02c8, f02d6, f04a9, f04c6, f04e1, f0514, f0541, f05c3, f07b0, f07c2, f07d5, f07e7, f07f9, f080b, f0824, f0836, f084f, f0861, f0873, f0885, f08d7, f08ff, f0929, f0939, f0949, f09f4, f0ad7, f0d76, f0e81, f0ead, f0ec3, f0f3f, f16c2, f187c, f1d47, f1db7, f1dc4, f1ddf, f1e07, f1e25, f1e77, f1eee, f1f6f, f1ff0, f21ab, f22a1, f2349, f23b1, f2614, f2673, f269b, f26b5, f26da, f2724, f287c, f28c9, f28e2, f2a18, f2bd2, f2ca0, f2f86, f2fa1, f2fda, f3009, f302b, f306b, f3085, f30b1, f30d1. (Includes the dense uniform 18–25 B helper family at 0x7b0–0x949.)
- ✅ **The other 46 framed spans + all frameless entries matched** (2026-12-04, Phases 217–237; 97 spans, 7,696 B). The boundary key: those spans are near-cdecl (`5d c3`), near-pascal (`5d c2 N 00`), or far-pascal (`5d ca N 00`) functions — BCC reproduces each from the declaration (`void near`, `void near pascal`, `void pascal`; pascal verified via `verify_s00_pascal.py`) — and most prologue spans are multi-entry, partitioned into framed propers + frameless entries/tail blocks verified via `verify_s00_framepatch.py` (strip `55 8b ec`, replace `5d cb` with the original return bytes, or none for no-ret spans). All six census frameless entries (0x5fe, 0x618, 0x627, 0x6c6, 0x6e7, 0xf5b) sit inside matched spans in the f05d2/f0f4b regions. Per-span partitions and sizes are in SPIKE-NOTES Phases 217–237.
- Data, not code (347 B, identified, not counted): CS statics at 0x131b (12 B), tables at 0x2dfe (16 B), 0x2f6a (28 B), 0x10cb (7 B), the 255 B zero gap at 0xf6b–0x1069, the message string at 0x3264 (26 B), the far-entry thunk at 0x2558 (3 B, falls into f255b).

**Segment #0 COMPLETE: 69 + 97 = 166 matched spans (11,894 B) + 347 B data + the 712 B startup block = 12,953 B, the whole segment, no gaps or overlaps.**
