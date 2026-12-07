# SegInfo #13 — seg 0x061a, ORION.EXE resident CODE

- File offset: **34720 (0x87a0)**, verified two ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x061a = 9728 + 24992 = 34720;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 34720. Agree.
- Size: maxoff 0x15bb = **5563 bytes** (extracted length = maxoff, the project convention). minoff 0x000a.
- Extracted to `seg13.bin`; disassembly in `seg13_dis.txt` (objdump -m i8086).
- Integrity: 10 B head tail-fragment + 24 function spans = 5563 = maxoff exactly. **No CS data blocks** — the cleanest segment inventoried so far: every span is one framed far function ending in a single `5d cb` at the span's last two bytes.
- Far-call census over the load image: inbound far calls land on 000a (×2), 0190, 083f, 0cd5, 0f97, 1195, 11ba, 1565, 1590 (×1 each) — every target is a span head below. The other 14 functions are reached via near calls within the segment (or far calls from overlays/STARMAP, not covered by the resident-image census).

## Characterization

Matched mechanically before any semantic study. f000a's body shows repeated far calls into seg #12 (05f2:0006, 05f2:005e) and DGROUP word state at 0x98f8 / 0x22aa / 0x22ac — a game/UI module working over shared state, layered on seg #12 helpers. Semantics not yet studied; the byte match does not depend on them.

## Span inventory (contiguous; sizes in bytes, total 5563)

- **0x000–0x009 (10 B)** — tail fragment of a predecessor function (`… cd 67 1f 07 5d cb`). Not a function (minoff = 0x000a).
- **0x00a (372) f000a** — ✅ MATCHED bonus session Phase 186 attempt 1, transcription.
- **0x17e (18) f017e** — ✅ MATCHED Phase 186 attempt 1, transcription.
- **0x190 (19) f0190** — ✅ MATCHED Phase 186 attempt 1, transcription (1 inbound far-call site).
- **0x1a3 (532) f01a3** — ✅ MATCHED Phase 187 attempt 1, transcription.
- **0x3b7 (25) f03b7** — ✅ MATCHED Phase 187 attempt 1, transcription.
- **0x3d0 (26) f03d0** — ✅ MATCHED Phase 187 attempt 1, transcription.
- **0x3ea (483) f03ea** — ✅ MATCHED Phase 188 attempt 1, transcription.
- **0x5cd (37) f05cd** — ✅ MATCHED Phase 188 attempt 1, transcription.
- **0x5f2 (38) f05f2** — ✅ MATCHED Phase 188 attempt 1, transcription.
- **0x618 (551) f0618** — ✅ MATCHED Phase 189 attempt 1, transcription.
- **0x83f (661) f083f** — ✅ MATCHED Phase 189 attempt 1, transcription (1 inbound far-call site).
- **0xad4 (513) f0ad4** — ✅ MATCHED Phase 189 attempt 1, transcription.
- **0xcd5 (706) f0cd5** — ✅ MATCHED Phase 190 attempt 1, transcription — the segment's largest function (1 inbound far-call site).
- **0xf97 (425) f0f97** — ✅ MATCHED Phase 190 attempt 1, transcription (1 inbound far-call site).
- **0x1140 (85) f1140** — ✅ MATCHED Phase 190 attempt 1, transcription.
- **0x1195 (37) f1195** — ✅ MATCHED Phase 191 attempt 1, transcription (1 inbound far-call site).
- **0x11ba (53) f11ba** — ✅ MATCHED Phase 191 attempt 1, transcription (1 inbound far-call site).
- **0x11ef (235) f11ef** — ✅ MATCHED Phase 191 attempt 1, transcription.
- **0x12da (10) f12da** — ✅ MATCHED Phase 192 attempt 1, transcription — the segment's smallest function.
- **0x12e4 (573) f12e4** — ✅ MATCHED Phase 192 attempt 1, transcription.
- **0x1521 (34) f1521** — ✅ MATCHED Phase 193 attempt 1, transcription.
- **0x1543 (34) f1543** — ✅ MATCHED Phase 193 attempt 1, transcription.
- **0x1565 (43) f1565** — ✅ MATCHED Phase 193 attempt 1, transcription (1 inbound far-call site).
- **0x1590 (43) f1590** — ✅ MATCHED Phase 193 attempt 1, transcription (1 inbound far-call site).

**Segment #13 COMPLETE (24/24)** — bonus session 2026-12-03, Phases 186–193, every function attempt-1 mechanical full-body db transcription, every match verified by a fresh `match.py` run, EXACT MATCH at the span's own offset.
