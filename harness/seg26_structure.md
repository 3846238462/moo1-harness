# SegInfo #26 (seg 0x0d86, ORION.EXE resident CODE) — structure map (Phase 107)

Segment: 699 bytes (0x2bb), load offset 0xd860, file offset 0xfe60
(= 9728-byte MZ header + 0xd860). Extracted as `seg26.bin`; byte-identical
to the pre-existing `seg26_0d86.bin`. parse_mz SegInfo #26: maxoff 0x02bb,
minoff 0x000b — the first 11 bytes are a predecessor tail fragment.

## Inventory (prologue scan 55 8b ec; every span ends 5d cb)

| span | size | status / notes |
|---|---|---|
| 0x000–0x00b | 11 | tail fragment of a predecessor function (pops di/si/es/ds, `mov sp,bp; pop bp; retf` at 0x7–0xa). Not a function. |
| 0x00b | 99 | 2 params (cached SI/DI); far calls 0cd1:0ac8, 088b:0a36, 0804:0020 ×2. Unmatched. |
| 0x06e | 83 | nested loops calling 0cd1:076c (the f76c line drawer) + 1288 trio tail (0667/065c/074e, no 0db1:0043). Unmatched. |
| 0x0c1 | 88 | 1 local; triple loop; TLINK-converted near call (`90 0e e8 37 00` at 0xdd) to same-seg 0x119; 1288 trio tail. Unmatched. |
| 0x119 | 130 | 3 params, 2 locals; draws a rectangle: 4 far calls to 0cd1:076c. Unmatched. |
| 0x19b | 53 | ✅ s26_f19b MATCHED Phase 107 (attempt 1) |
| 0x1d0 | 139 | 2 locals; loop to 0x8b calling 0cd1:0509 / 0cd1:05bc with `imul 0xa0` args; 0db1:0043 + 1288 trio tail. Unmatched. |
| 0x25b | 48 | ✅ s26_f25b MATCHED Phase 107 (attempt 1) |
| 0x28b | 48 | ✅ s26_f28b MATCHED Phase 107 (attempt 1) |

No DGROUP references in any span (full disassembly read: all memory
operands are [bp±x], registers, or immediates). No CS statics, no data,
no jump tables, no frameless functions. 8 framed far functions total,
all ending in the standard epilogue; spans are perfectly contiguous.

## Phase 107 matches (all plain C, plain match.py, attempt 1, fresh re-run exit 0)

- `s26_f25b` (0x25b, 48 B, file 0x100bb) — `attempt1_s26_f25b.c`,
  `--patch 0cd1:095f,0db1:0043,1288:0667,1288:065c,1288:074e`.
  Twin of seg #25's fdab: `for (i=0;i<0x28;i++) f95f(i); f0043(); f074e(f065c(), f0667());`
- `s26_f28b` (0x28b, 48 B, file 0x100eb) — `attempt1_s26_f28b.c`,
  `--patch 0cd1:0a0f,0db1:0043,1288:0667,1288:065c,1288:074e`. Twin calling fa0f.
- `s26_f19b` (0x19b, 53 B, file 0xfffb) — `attempt1_s26_f19b.c`,
  `--patch 0cd1:03c4,0cd1:0457,0db1:0043,1288:0667,1288:065c,1288:074e`.
  Twin of seg #25's fceb: loop body `f3c4(); f457(i);`.

Originals: `s26_f25b_orig.bin`, `s26_f28b_orig.bin`, `s26_f19b_orig.bin`.

Remaining: 0x00b (99 B), 0x06e (83 B), 0x0c1 (88 B), 0x119 (130 B),
0x1d0 (139 B) — 539 bytes; all look like plain-C candidates (0x0c1 will
need the TLINK db pattern or a same-TU dummy for its call to 0x119).
