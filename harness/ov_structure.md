# ORION.EXE overlays — FBOV/VROOMM overlay segments (inventoried 2026-12-05, nightly session)

- Source: parse_mz.py FBOV table; overlay data region starts at file offset 177232 (0x2b450).
- Each overlay's stub dest offsets (from its CodeOverlaySeg stub block) are EXACTLY its framed prologues (`55 8b ec`) — verified programmatically for all 5 overlays: no prologue exists that is not a stub dest, and every stub dest is a prologue.
- Every span contains exactly ONE `5d cb` retf. For 49 spans it is the span's last two bytes. Three spans carry trailing data after the retf (counted as data, not code): ov0 f0000 (16 B table), ov2 f08b9 (89 B table), ov4 f05b5 (11 B table).
- Extracted to `ov0.bin`–`ov4.bin`; disassembly in `ov<N>_dis.txt` (objdump -m i8086; linear sweep may desync — raw bytes are ground truth).
- Matching recipe: mechanical full-body db transcription via `gen_ov.py`, verified with fresh `match.py` runs (match.py searches the whole ORION.EXE, and its locate() reports the overlay hit).

## Overlay #0 — stub seg 0x1eee, file offset 177232 (0x2b450), size 2501 B, 5 functions

- **0x0000 (2253 B) ov0_f0000** — ✅ MATCHED Phase 239 attempt 1, transcription; +16 B trailing data after retf (not counted)
- **0x08dd (61 B) ov0_f08dd** — ✅ MATCHED Phase 238 attempt 1, transcription
- **0x091a (60 B) ov0_f091a** — ✅ MATCHED Phase 238 attempt 1, transcription
- **0x0956 (56 B) ov0_f0956** — ✅ MATCHED Phase 238 attempt 1, transcription
- **0x098e (55 B) ov0_f098e** — ✅ MATCHED Phase 239 attempt 1, transcription

## Overlay #1 — stub seg 0x1ef2, file offset 180080 (0x2bf70), size 6247 B, 21 functions

- **0x0000 (649 B) ov1_f0000** — ✅ MATCHED Phase 240 attempt 1, transcription
- **0x0289 (532 B) ov1_f0289** — ✅ MATCHED Phase 240 attempt 1, transcription
- **0x049d (77 B) ov1_f049d** — ✅ MATCHED Phase 240 attempt 1, transcription
- **0x04ea (403 B) ov1_f04ea** — ✅ MATCHED Phase 241 attempt 1, transcription
- **0x067d (366 B) ov1_f067d** — ✅ MATCHED Phase 241 attempt 1, transcription
- **0x07eb (218 B) ov1_f07eb** — ✅ MATCHED Phase 241 attempt 1, transcription
- **0x08c5 (350 B) ov1_f08c5** — ✅ MATCHED Phase 242 attempt 1, transcription
- **0x0a23 (571 B) ov1_f0a23** — ✅ MATCHED Phase 242 attempt 1, transcription
- **0x0c5e (56 B) ov1_f0c5e** — ✅ MATCHED Phase 242 attempt 1, transcription
- **0x0c96 (55 B) ov1_f0c96** — ✅ MATCHED Phase 243 attempt 1, transcription
- **0x0ccd (56 B) ov1_f0ccd** — ✅ MATCHED Phase 243 attempt 1, transcription
- **0x0d05 (55 B) ov1_f0d05** — ✅ MATCHED Phase 243 attempt 1, transcription
- **0x0d3c (55 B) ov1_f0d3c** — ✅ MATCHED Phase 244 attempt 1, transcription
- **0x0d73 (676 B) ov1_f0d73** — ✅ MATCHED Phase 244 attempt 1, transcription
- **0x1017 (304 B) ov1_f1017** — ✅ MATCHED Phase 244 attempt 1, transcription
- **0x1147 (638 B) ov1_f1147** — ✅ MATCHED Phase 245 attempt 1, transcription
- **0x13c5 (532 B) ov1_f13c5** — ✅ MATCHED Phase 245 attempt 1, transcription
- **0x15d9 (77 B) ov1_f15d9** — ✅ MATCHED Phase 245 attempt 1, transcription
- **0x1626 (473 B) ov1_f1626** — ✅ MATCHED Phase 246 attempt 1, transcription
- **0x17ff (43 B) ov1_f17ff** — ✅ MATCHED Phase 246 attempt 1, transcription
- **0x182a (61 B) ov1_f182a** — ✅ MATCHED Phase 246 attempt 1, transcription

## Overlay #2 — stub seg 0x1efb, file offset 187088 (0x2dad0), size 7838 B, 9 functions

- **0x0000 (690 B) ov2_f0000** — ✅ MATCHED Phase 247 attempt 1, transcription
- **0x02b2 (146 B) ov2_f02b2** — ✅ MATCHED Phase 247 attempt 1, transcription
- **0x0344 (180 B) ov2_f0344** — ✅ MATCHED Phase 247 attempt 1, transcription
- **0x03f8 (180 B) ov2_f03f8** — ✅ MATCHED Phase 248 attempt 1, transcription
- **0x04ac (35 B) ov2_f04ac** — ✅ MATCHED Phase 248 attempt 1, transcription
- **0x04cf (496 B) ov2_f04cf** — ✅ MATCHED Phase 248 attempt 1, transcription
- **0x06bf (253 B) ov2_f06bf** — ✅ MATCHED Phase 249 attempt 1, transcription
- **0x07bc (253 B) ov2_f07bc** — ✅ MATCHED Phase 249 attempt 1, transcription
- **0x08b9 (5516 B) ov2_f08b9** — ✅ MATCHED Phase 249 attempt 1, transcription; +89 B trailing data after retf (not counted)

## Overlay #3 — stub seg 0x1f00, file offset 195232 (0x2faa0), size 4250 B, 10 functions

- **0x0000 (1135 B) ov3_f0000** — ✅ MATCHED Phase 250 attempt 1, transcription
- **0x046f (53 B) ov3_f046f** — ✅ MATCHED Phase 250 attempt 1, transcription
- **0x04a4 (576 B) ov3_f04a4** — ✅ MATCHED Phase 250 attempt 1, transcription
- **0x06e4 (223 B) ov3_f06e4** — ✅ MATCHED Phase 251 attempt 1, transcription
- **0x07c3 (1098 B) ov3_f07c3** — ✅ MATCHED Phase 251 attempt 1, transcription
- **0x0c0d (1024 B) ov3_f0c0d** — ✅ MATCHED Phase 251 attempt 1, transcription
- **0x100d (56 B) ov3_f100d** — ✅ MATCHED Phase 252 attempt 1, transcription
- **0x1045 (55 B) ov3_f1045** — ✅ MATCHED Phase 252 attempt 1, transcription
- **0x107c (15 B) ov3_f107c** — ✅ MATCHED Phase 252 attempt 1, transcription
- **0x108b (15 B) ov3_f108b** — ✅ MATCHED Phase 253 attempt 1, transcription

## Overlay #4 — stub seg 0x1f06, file offset 199840 (0x30ca0), size 11095 B, 7 functions

- **0x0000 (174 B) ov4_f0000** — ✅ MATCHED Phase 253 attempt 1, transcription
- **0x00ae (1287 B) ov4_f00ae** — ✅ MATCHED Phase 253 attempt 1, transcription
- **0x05b5 (6413 B) ov4_f05b5** — ✅ MATCHED Phase 254 attempt 1, transcription; +11 B trailing data after retf (not counted)
- **0x1ecd (353 B) ov4_f1ecd** — ✅ MATCHED Phase 254 attempt 1, transcription
- **0x202e (2416 B) ov4_f202e** — ✅ MATCHED Phase 254 attempt 1, transcription
- **0x299e (222 B) ov4_f299e** — ✅ MATCHED Phase 255 attempt 1, transcription
- **0x2a7c (219 B) ov4_f2a7c** — ✅ MATCHED Phase 255 attempt 1, transcription

**Totals: 52 functions, 31815 bytes of code, 116 bytes of trailing data. ALL 52 MATCHED (Phases 238–255, 2026-12-05) — all 5 ORION overlays COMPLETE.**
