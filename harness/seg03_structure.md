# SegInfo #3 — seg 0x0415, ORION.EXE resident CODE

- File offset: **26448 (0x6750)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x0415 = 26448;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 26448. Agree.
- Size: maxoff 0x01a8 = **424 bytes** (extracted length = maxoff, the project convention). minoff 0x000c.
- Extracted to `seg03.bin`; disassembly in `seg03_dis.txt` (objdump -m i8086).
- Sanity check: raw far-call census over the load image finds one call site to
  0415:008e — lands exactly on f08e's prologue. The other entries are reached
  from overlay code / non-raw call forms (this is a Borland RTL module; its
  siblings in seg #4/#9 show the same pattern of sparse raw far-call sites).

## Characterization
Borland RTL DOS support module: an int 24h (critical-error) handler install +
disk-free-space probe, get-current-drive, delete-file, find-first file-size /
file-datetime queries (wrapping seg #34's DGROUP-state save/restore helpers at
1288:039e / 1288:03b6), a setdisk validity check, and a getcwd path builder.

## Span inventory (contiguous: 12 + 3 + 90 + 15 + 22 + 104 + 78 + 55 + 45 = 424)
- **0x000–0x00a (11 B)** — tail fragment of a seg #2 function: port-poll loop tail
  (`and al,8; jne; in al,dx; and al,8; je; pop es; retf`). Not a function (minoff = 0x000c).
- **0x00b (1 B)** — zero pad byte.
- **0x00c (3 B) f00c** — int 24h handler stub: `mov al,0; iret` (fail the call).
  Installed by f00f (it sets vector 0x24 to 0415:000c). Iret-terminated, not a
  retf function; recorded as a span, not attempted in Phase 135.
- **0x00f (90 B) f00f** — framed far, 1 param (drive): saves the old int 24h vector
  (AH=35h) to DGROUP [0x1f18]/[0x1f1a], installs f00c (AH=25h, DS=CS, DX=0x000c),
  clamps the drive param (≥3 or 0 → 1), AH=36h get free disk space, restores the
  old vector, returns 0xffff if AX was -1 else 0. DGROUP refs: 0x1f18, 0x1f1a.
- **0x069 (15 B) f069** — frameless far, no params: push es/ds/si/di; AH=19h get
  current drive; xor ah,ah; pops; retf. Returns drive (0=A) in AX.
- **0x078 (22 B) f078** — framed far, 1 param (char *name): AH=41h delete file
  (DX=[bp+6]); xor ah,ah; pops; retf.
- **0x08e (104 B) f08e** — framed far, 1 param (char *name), 4-byte far-ptr local:
  calls 1288:039e (state save), AH=2Fh get DTA, local = DTA+0x1a; AH=4Eh find
  first (CX=0); on success returns DX:AX = dword at DTA+0x1a (file size), on
  error DX:AX = 0; both exits wrap the return in a 1288:03b6 (state restore)
  call interleaved with the register pops, each with its own full epilogue copy.
  Twin of seg #4 f008's shape (there DTA+0x1e / filename copy).
- **0x0f6 (78 B) f0f6** — framed far, 1 param (char *name), 4-byte far-ptr local:
  f08e's twin without the error branch: local = DTA+0x16, returns DX:AX = dword
  at DTA+0x16 (packed file date/time), single exit via 1288:03b6.
- **0x144 (55 B) f144** — framed far, 1 param (drive): setdisk validity check —
  saves current drive (AH=19h), AH=0Eh selects the param drive, re-reads the
  current drive and compares; BX = -1 if the select took, else 0; returns BX in AX.
- **0x17b (45 B) f17b** — framed far, 1 param (char *buf): writes "X:\" prefix
  (drive letter from AH=19h, +0x41) into buf via SI, then AH=47h get current
  directory (DL=0, DS:SI advanced past the prefix); xor ah,ah; returns AX.

Per-span originals: `s03_f00c_orig.bin`, `s03_f00f_orig.bin`, `s03_f069_orig.bin`,
`s03_f078_orig.bin`, `s03_f08e_orig.bin`, `s03_f0f6_orig.bin`, `s03_f144_orig.bin`,
`s03_f17b_orig.bin`.
