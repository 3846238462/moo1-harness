# SegInfo #9 — seg 0x04d4, ORION.EXE resident CODE

- File offset: **29504 (0x7340)**, verified two independent ways:
  (1) MZ header 9728 + 16·seg = 9728 + 16·0x04d4 = 29504;
  (2) parse_mz.py formula: base = exe_start + 16·seg, exe_start = cparhdr·16 = 9728 → 29504. Agree.
- Size: maxoff 0x0116 = **278 bytes** (extracted length = maxoff, the project convention:
  cf. seg04.bin 170 = 0xaa, seg11.bin 259 = 0x103). minoff 0x0002.
- Extracted to `seg09.bin`; disassembly in `seg09_dis.txt` (objdump -m i8086).
- Sanity check: raw far-call census over the load image finds call sites to
  04d4:0002 (×5), 04d4:0022 (×5), 04d4:0036 (×12), 04d4:0088 (×16), 04d4:00b5 (×5),
  04d4:00dd (×9) — every target lands exactly on a span start below.
  (04d4:005f has no raw far-call sites; its prologue follows f036's retf exactly.)

## Characterization
Borland RTL-style DOS file-I/O wrapper family plus a far strcpy: every function
shares the same prologue (push bp; mov bp,sp; push si; push di; push es; push ds)
and twin epilogues (pop ds; pop es; pop di; pop si; pop bp; retf). No DGROUP
references anywhere (all operands bp-relative), no far calls (only int 21h).
Convention: wrappers return the DOS result on success, 0 on error — except the
lseek/read wrappers f036/f088/f0b5, which return -1 on success / 0 on error,
and f05f, which returns the DX:AX file position.

## Span inventory (contiguous: 2 + 32 + 20 + 41 + 41 + 45 + 40 + 57 = 278)
- **0x000–0x001 (2 B)** — tail fragment of a seg #8 function (`pop bp; retf`). Not a function (minoff = 0x0002).
- **0x002 (32 B) f002** — framed far, 1 param (char *name): mov ax,0x3d00 (DOS open, AL=0 read-only); mov dx,[bp+6]; int 21h; jb → ax=0; pops; retf. Returns handle or 0.
- **0x022 (20 B) f022** — framed far, 1 param (int handle): mov ah,0x3e (close); mov bx,[bp+6]; int 21h; pops; retf.
- **0x036 (41 B) f036** — framed far, 3 params (offlo [bp+6], cx [bp+8], handle [bp+0xa]): mov ax,0x4200 (lseek SET); int 21h; success → ax=0xffff, error → ax=0.
- **0x05f (41 B) f05f** — framed far, 1 param (handle): mov ax,0x4202 (lseek END, cx=dx=0); int 21h; returns DX:AX = file size; error → ax=0, dx=0.
- **0x088 (45 B) f088** — framed far, 3 params (bufseg [bp+6], count [bp+8], handle [bp+0xa]): mov ah,0x3f (read); mov ds,[bp+6] (param 1 is a segment); dx=0; int 21h; success → ax=-1, error → ax=0. Far-buffer read.
- **0x0b5 (40 B) f0b5** — framed far, 3 params (buf [bp+6], count [bp+8], handle [bp+0xa]): mov ah,0x3f (read) into DS:DX as-is; success → ax=-1, error → ax=0. Near-buffer read.
- **0x0dd (57 B) f0dd** — framed far, 4 params (dstoff [bp+6], dstseg [bp+8], srcoff [bp+0xa], srcseg [bp+0xc]): zero segment params default to DS; then lodsb/stosb far strcpy until NUL.

Per-span originals: `s09_f002_orig.bin`, `s09_f022_orig.bin`, `s09_f036_orig.bin`,
`s09_f05f_orig.bin`, `s09_f088_orig.bin`, `s09_f0b5_orig.bin`, `s09_f0dd_orig.bin`.
