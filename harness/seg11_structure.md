# SegInfo #11 (seg 0x05e2, ORION.EXE resident CODE) — structure map (Phase 131)

Segment: 259 bytes (maxoff 0x0103), load offset 0x5e20, file offset 0x8420
(= 9728-byte MZ header + 0x5e20; parse_mz.py formula exe_start + 16*seg
= 608*16 + 16*0x05e2 gives the same 33824). Extracted as `seg11.bin`.
parse_mz SegInfo #11: seg 0x05e2, maxoff 0x0103, minoff 0x000b — the
first 11 bytes are seg #10's tail fragment. Sanity check: raw far-call
census over the file finds call sites to 05e2:0082 (x3), 05e2:00e0 (x2),
05e2:000b (x1), 05e2:00f6 (x1) — all land exactly on the prologues below;
no calls to 05e2:0000.

## Characterization

Borland RTL-style low-level file module built on ONE global handle:
an fopen-mode-string open dispatcher plus far-memory read/write/
lseek/close helpers, all operating on the handle at DGROUP 0x98f0
(and a computed byte count at DGROUP 0x98ee).

## Inventory (spans perfectly contiguous; 11 + 119 + 47 + 47 + 22 + 13 = 259)

| span | size | status / notes |
|---|---|---|
| 0x000–0x00a | 11 | tail fragment of a seg #10 function (`mov bx,cx; add bx,dx; cmp byte [bx],0; jne` back into seg #10; `pop bp; retf`). Not a function (minoff = 0x000b). |
| 0x00b | 119 | framed far, 2 params ([bp+6]=filename, [bp+8]=mode string, kept in SI). Open dispatcher: strcmp (far call to seg #0 offset 0x302b, x4) of mode against DGROUP literals "r" (0x2292), "rb" (0x2294), "w" (0x2297), "wb" (0x2299) — if r/rb: DOS open AH=3Dh AL=00; if w/wb: create AH=3Ch CX=0; else open AH=3Dh AL=02. Handle stored to DGROUP [0x98f0] on every path and returned in AX. si instructions: push si / mov si,[bp+8] / push si x4 / pop si. |
| 0x082 | 47 | framed far, 4 params ([bp+6]=buf off, [bp+8]=buf seg (0 => DS), [bp+0xa]=count, [bp+0xc]=multiplier). Far READ helper: [0x98ee] = count*mult (imul); push ds; bx=[0x98f0], cx=[0x98ee], ds=seg, dx=buf; AH=3Fh int 21h; pop ds; retf. No si/di instructions. Census: 3 raw far-call sites. |
| 0x0b1 | 47 | byte-twin of 0x082 except AH=40h (far WRITE helper). No raw far-call sites (callers may be overlay/TLINK-form). |
| 0x0e0 | 22 | framed far, 4 params ([bp+6] unused, [bp+8]=offset low, [bp+0xa]=offset high, [bp+0xc]=whence). LSEEK helper: ax=[bp+0xc]; AH=42h; bx=[0x98f0]; dx=[bp+8]; cx=[bp+0xa]; int 21h; retf. Census: 2 raw far-call sites. |
| 0x0f6 | 13 | framed far, no params. CLOSE helper: AH=3Eh; bx=[0x98f0]; int 21h; retf. Census: 1 raw far-call site. |

DGROUP references: moffs store/load of the handle global 0x98f0
(a3/a1/8b 1e forms) and the byte-count global 0x98ee (a3/8b 0e forms).
No CS statics, no jump tables. All functions framed (55 8b ec ... 5d cb).

Originals: `s11_f00b_orig.bin` (119 B), `s11_f082_orig.bin` (47 B),
`s11_f0b1_orig.bin` (47 B), `s11_f0e0_orig.bin` (22 B),
`s11_f0f6_orig.bin` (13 B).

## Phase 131 matches (3 attempted, 3 matched; f00b and f0b1 remain)

- `s11_f0f6` (0xf6, 13 B) — ✅ MATCHED attempt 1, plain C via match.py
  `--dgroup 98f0`, source `attempt1_s11_f0f6.c`. Pseudoregister C
  (_AH/_BX + `asm int 0x21`); pseudovars are BCC keywords — no dos.h
  needed (the DOSBox build env has no include path for it, and
  geninterrupt lives in dos.h, hence the asm int).
- `s11_f0e0` (0xe0, 22 B) — ✅ MATCHED attempt 2, plain C via match.py
  `--dgroup 98f0`, source `attempt2_s11_f0e0.c`. Attempt 1 was
  byte-perfect through int 21h but a trailing `return 0;` appended
  33 d2 33 c0 eb 00 (zero DX:AX, jmp) — the original returns int
  21h's DX:AX untouched, so the C body falls off the end.
- `s11_f082` (0x82, 47 B) — ✅ MATCHED attempt 2, direct-compare
  verifier `verify_s11_f082.py`, source `attempt2_s11_f082.c`.
  Attempt 1 plain C diverged structurally: BCC register-allocated
  the `seg` param into SI (push si; mov si,[bp+8]; or si,si;
  mov ds,si — 42 B, wrong shape). Winning recipe: full-body asm
  transcription, moffs db-spelled, seg kept memory-resident.
  Gotcha banked: a C parameter named `seg` breaks BCC inline asm
  (SEG is a TASM operator) — renamed to `bseg`.

Remaining in segment: f00b (119 B, the mode-string open dispatcher —
needs the seg #0 far-call target 0000:302b x4 patched/db-spelled
plus si db-spells) and f0b1 (47 B, byte-twin of f082 with AH=40h —
the f082 transcription recipe should transfer directly).
