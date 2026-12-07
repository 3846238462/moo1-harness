# SegInfo #19 — seg 0x0a2c, ORION.EXE resident CODE

- File offset: **51392 (0xc8c0)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x0a2c = 9728 + 41664 = 51392;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 51392. Agree.
- Size: maxoff 0x0e16 = **3606 bytes** (extracted length = maxoff, the project convention). minoff 0x000e.
- Extracted to `seg19.bin`; disassembly in `seg19_dis.txt` (objdump -m i8086, AT&T syntax).
- Sanity check: a raw far-call census over the load image finds call sites to
  0a2c:000e (×1), 0a2c:0966 (×1), 0a2c:0bd0 (×28) — every target lands exactly
  on a `55 8b ec` prologue in the inventory below. The remaining entries are
  reached via TLINK near calls (f00e/f1a2 → f5b5 and fbaa), the usual pattern.

## Characterization
A game list/record UI module: two sibling dispatchers (f00e with a CS-table
switch, f1a2 with an if-chain) iterate a DGROUP count word [0x9b24] and draw
each record through seg #17 (088b) routines using far pointer tables at DGROUP
0x9b14/0x9b18/0x9b1c/0x9b20, sharing the worker f5b5; a tiny registration
table (counter DGROUP [0x24b0], capacity 4) is reset by fae7 and appended to
by faf2 into DGROUP arrays 0x9b26/0x9b2e/0x9b36/0x9b3e; plus a string
sanitizer (fbaa), seg #7 memory-block wrappers (fbd0/f966), and a second
switch dispatcher (fc3c).

## Span inventory (contiguous: 14 + 395 + 9 + 256 + 779 + 8 + 945 + 83 + 293 + 9 + 11 + 68 + 116 + 38 + 33 + 75 + 465 + 9 = 3606)
- **0x000–0x00d (14 B)** — tail fragment of a predecessor function
  (`mov cx,bx; and al,0x7f; je …; mov cx,ax; xor ch,ch; add di,cx; jmp …`).
  Not a function (minoff = 0x000e).
- **0x00e (395 B) f00e** — framed far, 4 params, SI/DI: record-list draw
  dispatcher — TLINK-calls f5b5 once up front, then loops SI over DGROUP
  [0x9b24] records, switching on param [bp+0xe] (0–3) via the CS jump table
  at 0x19a into four seg #17 (088b:0588/0337/036c/0566) draw calls with
  coordinates summed from the far tables; tail TLINK-calls fbaa(DI) and
  stores 0 to DGROUP [0x24b0]. Not attempted this phase.
- **0x19a–0x1a1 (8 B)** — CS-resident data: f00e's switch jump table
  (words 0x003f, 0x0074, 0x00a8, 0x00f3 — f00e's case bodies), preceded by
  one pad byte at 0x199. Not code.
- **0x1a2 (256 B) f1a2** — framed far, 4 params, SI/DI: sibling of f00e —
  same prologue call to f5b5 and record loop, but dispatch on [bp+0xe]
  (0/1/2) is an if/else chain instead of a table switch. Not attempted.
- **0x2a2 (779 B) f2a2** — framed far, 0x4a B locals, SI/DI: far-memory
  setup — seg #8 047a:0438 on DGROUP [0x9b0a], seg #7 0468:00a7 block
  reads (sizes 0x10, 0x48, …), seg #35 135e:5a84 call; switch jump table
  in the data block at 0x5ad. Not attempted.
- **0x5ad–0x5b4 (8 B)** — CS-resident data: f2a2's switch jump table
  (words 0x034e, 0x0361, 0x0373, 0x03a4 — inside f2a2's span). Not code.
- **0x5b5 (945 B) f5b5** — framed far, 4 params: the shared worker called
  (TLINK) by f00e/f1a2 before their record loops. Not attempted.
- **0x966 (83 B) f966** — framed far, param in SI, 2 word locals:
  seg #7 0468:00bb wrapper in fbd0's family (push 0x10, push DGROUP
  [0x9b0a], …). One raw far-call site. Not attempted.
- **0x9b9 (293 B) f9b9** — framed far, 0x0c B locals, SI/DI: switch
  dispatcher whose jump table sits in the data block after its body.
  Not attempted.
- **0xade–0xae6 (9 B)** — CS-resident data: f9b9's switch jump table
  (pad byte 0x00, then words 0x0a10, 0x0a27, 0x0a41, 0x0a84 — inside
  f9b9's span). Not code.
- **0xae7 (11 B) fae7** — framed far, no params: DGROUP word [0x24b0] = 0
  (registration counter reset). **Matched Phase 156 (attempt 1, plain C).**
- **0xaf2 (68 B) faf2** — framed far, 4 params: if DGROUP [0x24b0] < 4,
  store the four params into DGROUP arrays 0x9b3e/0x9b36/0x9b2e/0x9b26 at
  index [0x24b0] and increment the counter. Not attempted.
- **0xb36 (116 B) fb36** — framed far, 2 word locals, SI/DI params.
  Not attempted.
- **0xbaa (38 B) fbaa** — framed far, 1 param (near char*): string filter —
  replace every 0x15 byte with 0x20 (space) up to the NUL terminator; the
  pointer is cached in DX, index in AX. TLINK-called from f00e.
  **Matched Phase 156 (attempt 1, plain C).**
- **0xbd0 (33 B) fbd0** — framed far, no params, 1 word local:
  `t = 0468:00bb(DGROUP [0x9b0a], 0x10); return t;` — 28 raw far-call
  sites, the segment's hot entry point. **Matched Phase 156 (attempt 1, plain C).**
- **0xbf1 (75 B) fbf1** — framed far, 1 word local, SI/DI loop counters.
  Not attempted.
- **0xc3c (465 B) fc3c** — framed far, 4 params, SI/DI: second switch
  dispatcher — same 4-arg head as f00e (TLINK-style push of params), switch
  jump table in the trailing data block. Not attempted.
- **0xe0d–0xe15 (9 B)** — CS-resident data: fc3c's switch jump table
  (pad byte 0x00, then words 0x0ca5, 0x0cdd, 0x0d14, 0x0d62 — inside
  fc3c's span). Not code. (0xe16 = maxoff, end of segment.)

## Phase 156 results (all EXACT MATCH, fresh final runs reproduced twice, exit 0)
- **s19_fae7 (11 B)** — attempt 1, plain C: `attempt1_s19_fae7.c`,
  `match.py attempt1_s19_fae7.c s19_fae7 --dgroup 24b0`.
  One constant store to an extern; BCC emits the original's `c7 06` moffs
  store (the seg #14 f21c shape). First-compile match.
- **s19_fbd0 (33 B)** — attempt 1, plain C: `attempt1_s19_fbd0.c`,
  `match.py attempt1_s19_fbd0.c s19_fbd0 --patch 0468:00bb --dgroup 9b0a`.
  Local-mediated return of a seg #7 wrapper call; BCC reproduced the
  `eb 00` dead return jump and the `8b e5` epilogue unaided. First-compile match.
- **s19_fbaa (38 B)** — attempt 1, plain C: `attempt1_s19_fbaa.c`,
  `match.py attempt1_s19_fbaa.c s19_fbaa` (no --patch/--dgroup).
  Natural `while (s[i]) { if (s[i]==0x15) s[i]=0x20; i++; }` reproduced the
  original's DX-cached pointer + BX=DX+AX indexing byte-for-byte.
  First-compile match.

## New mechanism learned
- **A near-pointer param cached in DX is a plain-C shape, not a
  transcription signal**: for a single-pointer string loop with an int
  index, BCC 3.1 -mm -P- loads the param into DX once (`8b 56 06`) and
  computes each `s[i]` as `mov bx,dx; add bx,ax` — exactly the RTL/game
  idiom — so the loop needs no pseudoregisters or asm. (Contrast with the
  SI/DI register-param shapes, which need `register` declarations; DX
  caching here fell out of completely natural C.)
