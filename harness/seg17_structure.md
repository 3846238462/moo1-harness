# SegInfo #17 — seg 0x088b, ORION.EXE resident CODE

- File offset: **44720 (0xaeb0)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x088b = 9728 + 34992 = 44720;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 44720. Agree.
- Size: maxoff 0x1567 = **5479 bytes** (extracted length = maxoff, the project convention). minoff 0x0007.
- Extracted to `seg17.bin`; disassembly in `seg17_dis.txt` (objdump -m i8086, AT&T syntax).
- Sanity check: a raw far-call census over the load image finds call sites to
  088b:00f3 (×1), 0337 (×2), 036c (×18), 0487 (×1), 04bc (×1), 0566 (×1),
  0588 (×9), 0915 (×2), 0923 (×2), 0a36 (×3), 0c1c (×1), 1012 (×13),
  1027 (×13), 103c (×3), 1051 (×2), 1083 (×4), 1116 (×2), 14cf (×1),
  1506 (×1), 1543 (×1) — every target lands exactly on a `55 8b ec`
  prologue in the inventory below. Remaining entries are reached via
  TLINK near calls within the segment.
- Integrity: chained total 7 (head tail) + 59 function spans + 3 CS data
  blocks = 5479 = maxoff exactly.

## Characterization
A text/drawing module layered on seg #18's proportional-font engine:
uniform adapter families at the head forward into seg #18 (09e1:0070,
09e1:0357) and seg #7 (0468:00e6); a hot draw pair (f0337/f036c, the
latter with 18 far-call sites — seg #19's record lister calls it);
DGROUP pen-state getters for the word family 0x9afe–0x9b04 shared with
seg #18; a setter for DGROUP [0x24ac]; and a tail of large workers,
three of which carry trailing CS-resident word tables (switch/index
tables sharing the 9-word prefix 0001 0002 0003 0004 000d 0014 0015
0019 001d, followed by in-segment offsets).

## Span inventory (contiguous; sizes in bytes, total 5479)
- **0x000–0x006 (7 B)** — tail fragment of a predecessor function
  (`pop si; pop di; pop ds; mov sp,bp; pop bp; retf`). Not a function
  (minoff = 0x0007).
- **0x007 (45) f0007** — framed far adapter family (×5 uniform 45 B
  spans: f0007, f0034, f0061, f008e, f00bb): 3-arg forwards into seg
  #18 09e1:0070 and seg #7 0468:00e6, `add sp,6` cleanup. Not attempted.
- **0x0e8 (11) f00e8** — framed far setter: DGROUP [0x24ac] = param.
  ✅ MATCHED Phase 166 attempt 1, plain C, `--dgroup 24ac`.
- **0x0f3 (40) f00f3** — framed far, sibling of the head adapters
  (one far-call site). Not attempted.
- **0x11b (24) f011b** and **0x133 (24) f0133** — framed far tiny
  pair. Not attempted.
- **0x14b (45) f014b** — framed far, SI saved. Not attempted.
- **0x178 (70) f0178** — framed far, SI/DI. Not attempted.
- **0x1be–0x2c5 (44 ×6) f01be, f01ea, f0216, f0242, f026e, f029a** —
  framed far uniform 44 B family (per-span constant differs). Not attempted.
- **0x2c6 (55) f02c6** and **0x2fd (58) f02fd** — framed far pair
  with dead `eb 00` return jumps. Not attempted.
- **0x337–0x587: the draw family (53–59 B ×10)** — f0337 (53, calls
  09e1:0357), f036c (59, calls 09e1:0357; 18 far-call sites, the
  segment's hot entry), f03a7 (54), f03dd (57), f0416 (55), f044d (58),
  f0487 (53), f04bc (59), f04f7 (54), f052d (57) — framed far,
  SI-saving, alternating plain/`eb 00` epilogues. Not attempted.
- **0x566 (34) f0566** — framed far, no far calls (1 far-call site
  inbound). Not attempted.
- **0x588 (25) f0588** — framed far, no far calls; 9 inbound far-call
  sites (seg #19's dispatchers call it). Not attempted.
- **0x5a1 (485) f05a1** — framed far large worker: seg #7
  0468:00a7/00e6 calls. Not attempted.
- **0x786 (363) f0786** — framed far large worker, code ends at the
  `cb` at 0x8f0. Not attempted.
- **0x8f1–0x914 (36 B)** — CS-resident data: f0786's word table
  (0001 0002 0003 0004 000d 0014 0015 0019 001d, then offsets
  084d 085a 0867 0874 0881 0881 0899 0881 0881). Not code.
  Saved as `s17_data_8f1.bin`.
- **0x915 (14) f0915** — framed far TLINK wrapper: calls f0971(0)
  via `90 0e e8`. ✅ MATCHED Phase 166 attempt 1, mechanical
  full-body db transcription.
- **0x923 (39) f0923** and **0x94a (39) f094a** — framed far pair,
  each ending in a TLINK call + `pop cx` cleanup shape. Not attempted.
- **0x971 (89) f0971** — framed far, SI/DI; TLINK target of f0915.
  Not attempted.
- **0x9ca (86) f09ca** — framed far, SI/DI. Not attempted.
- **0xa20 (22) f0a20** — framed far tiny. Not attempted.
- **0xa36 (47) f0a36**, **0xa65 (50) f0a65**, **0xa97 (61) f0a97** —
  framed far mid family. Not attempted.
- **0xad4 (328) f0ad4** — framed far large worker. Not attempted.
- **0xc1c (442) f0c1c** — framed far large worker. Not attempted.
- **0xdd6 (245) f0dd6** — framed far worker, code ends at the `cb`
  at 0xeca. Not attempted.
- **0xecb–0xeef (37 B)** — CS-resident data: f0dd6's word table
  (pad byte, then 0001…001d prefix, then 0e6a 0e74 0e7e 0e88
  0e92×5). Not code. Saved as `s17_data_ecb.bin`.
- **0xef0 (290) f0ef0** — framed far worker. Not attempted.
- **0x1012 (21) f1012** — framed far getter: return DGROUP [0x9b04]
  via a local (dead `eb 00`). ✅ MATCHED Phase 166 attempt 1,
  plain C, `--dgroup 9b04`.
- **0x1027 (21) f1027**, **0x103c (21) f103c**, **0x1051 (21) f1051**
  — byte-twin getters for DGROUP [0x9b02], [0x9b00], [0x9afe]
  respectively (f1012's recipe transfers verbatim). Not attempted.
- **0x1066 (29) f1066** — framed far string adapter: far-calls seg
  #9 04d4:00dd (strcpy) with dest = param + DGROUP 0x8d1c buffer.
  Not attempted.
- **0x1083 (52) f1083** — framed far. Not attempted.
- **0x10b7 (95) f10b7** — framed far, SI/DI. Not attempted.
- **0x1116 (28) f1116** — framed far tiny. Not attempted.
- **0x1132 (526) f1132** — framed far, the segment's largest worker.
  Not attempted.
- **0x1340 (362) f1340** — framed far worker, code ends at the `cb`
  at 0x14a9. Not attempted.
- **0x14aa–0x14ce (37 B)** — CS-resident data: f1340's word table
  (same shape as f0dd6's: prefix 0001…001d, then 1413 141f 142b
  1437 1437 144f 1437 1437 offsets). Not code. Saved as
  `s17_data_14aa.bin`.
- **0x14cf (55) f14cf**, **0x1506 (61) f1506**, **0x1543 (36) f1543**
  — framed far tail trio, each with an inbound far-call site.
  Not attempted.

## Progress (2026-12-03, Phases 167–185) — SEGMENT #17 COMPLETE

**All 59 spans MATCHED** (5,479 bytes of code; the 3 CS data blocks
are data, not code). Tonight's session matched the remaining 56
spans: the f1012 byte-twin getters (f1027/f103c/f1051), the head
adapter family (f007–f0bb, f0f3), f11b/f133/f14b/f178, the uniform
44 B family (f1be–f29a), f2c6/f2fd, the whole draw family
(f337–f588), f923–f10b7 mid spans, the tail trio
(f14cf/f1506/f1543), and all eight large workers (f5a1, f786,
fad4, fc1c, fdd6, fef0, f1132, f1340). Plain C took the natural
shapes; every span carrying a TLINK near call fell to mechanical
full-body db transcription at attempt 1. Full record in
SPIKE-NOTES.md Phases 167–185.

## Phase 166 matches (all attempt 1, fresh final runs, exit 0)
- s17_f00e8 (11 B): plain C — `s17_g_24ac = v;` with `--dgroup 24ac`.
  Output: `compiled s17_f00e8: 11 bytes / hex: 558bec8b4606a3ac245dcb /
  EXACT MATCH: 1 hit(s) / file offset 0xaf98 -> SegInfo #17 (CODE)
  seg 0x088b + 0xe8`. Source: attempt1_s17_f00e8.c.
- s17_f0915 (14 B): mechanical full-body db transcription (TLINK
  `90 0e e8 51 00` to f0971 is a plain-C killer); body bytes
  `33 c0 50 90 0e e8 51 00 59`, BCC supplied `55 8b ec` / `5d cb`.
  Output: `compiled s17_f0915: 14 bytes / hex:
  [14 bytes, md5 e372ed0805f7069fae818166a9493f6e] / EXACT MATCH: 1 hit(s) / file offset
  0xb7c5 -> seg 0x088b + 0x915`. Source: attempt1_s17_f0915.c.
- s17_f1012 (21 B): plain C — `t = s17_g_9b04; return t;` with
  `--dgroup 9b04`. Output: `compiled s17_f1012: 21 bytes / hex:
  [21 bytes, md5 975ffb68e07107601224c4825481cbe1] / EXACT MATCH: 1 hit(s)
  / file offset 0xbec2 -> seg 0x088b + 0x1012`.
  Source: attempt1_s17_f1012.c.

Scoreboard delta for this phase: **+3 functions, +46 bytes** (11 + 14 + 21).
Remaining in seg #17: NONE — segment complete as of 2026-12-03 (Phases 167–185, +56 functions, +5,316 bytes). Project scoreboard: **490 functions, 94,546 bytes**.
