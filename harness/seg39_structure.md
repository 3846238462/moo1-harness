# SegInfo #39 structure (seg 0x1e2b, ORION.EXE)

File base 0x208b0, maxoff 0x946, minoff 0x3. This is the Borland
VROOM overlay-manager segment: it loads overlay (`.OVR`-style FBOV)
files, swaps the overlay interrupt vector, and services overlay
loads for the resident program. All framed functions save the
caller's DS and switch DS to the word stored in the segment's own
head slot `cs:[3]` (= 0x1ec0, the DGROUP segment, SegInfo #40+);
`cs:[5]` holds 0x1f0b (SegInfo #55, the big data segment).

## Head region 0x0–0xd (data, not code)

- 0x0–0x2: **predecessor overlap** — seg #38 (0x1d37, maxoff 0xf43)
  ends at file 0x208b3, three bytes past this segment's file base;
  bytes `0e 0e 0f` are seg #38's last three bytes showing through
  (verified byte-identical). minoff = 3 marks the first live byte.
- 0x3–0x4: word 0x1ec0 — DGROUP segment value, read by every framed
  function as `mov ds, cs:[3]`.
- 0x5–0x6: word 0x1f0b — data-segment value, read as
  `mov es, cs:[5]` (s39_fe at 0xd2).
- 0x7–0xd: the 7-byte string `"PATH=\0\0"` — the environment-variable
  name the overlay-file search helper matches against the DOS
  environment when locating the overlay file along PATH.

## How the segment is entered

- **No direct far CALL (9a) or far JMP (ea) into 0x1e2b exists
  anywhere in ORION.EXE** (full-EXE opcode census). Entry is via:
  - the overlay interrupt: s39_f13e swaps the vector whose number
    is stored at DGROUP [0xa1] (get-vector AH=35h / set-vector
    AH=25h), so overlay calls arrive through that INT;
  - stored far pointers in DGROUP: 0x1e2b:0x000e (→ s39_fe) at
    DGROUP file 0x213f6 and 0x1e2b:0x04f2 (→ s39_f4f2) at file
    0x21202;
  - internal TLINK-converted calls (below).
- A table of segment descriptors in the EXE header area (file
  0x1c82…) lists offsets within 0x1e2b (0x3, 0x5, 0x3c, 0x1ce, …) —
  overlay bookkeeping data, not call sites.

## TLINK sites inside the segment (push cs; call near)

- 0xf0 (in s39_fe) → 0x13e (s39_f13e), nop before (`90 0e e8 4a 00`)
- 0x1a2 (in s39_f191) → 0x13e (s39_f13e), nop before
- 0x933 (in s39_f891 span) → 0xe (s39_fe)

## Span inventory

Framed prologues (`55 8b ec`) exist only at 0xe, 0x13e, 0x191,
0x4f2, 0x7f9, 0x891 (full-segment scan). Near-call targets are the
frameless entry inventory.

| Span | Contents |
|---|---|
| 0x0–0xd | head data block (see above) |
| 0xe–0x13d | **s39_fe** — framed, 304 bytes, ends `retf 8` (pascal-style callee-clean, 4 word params). The overlay loader: defaults segment/size params, probes the overlay file (MZ `5a4d` + `FBOV`/`VO` signature walk), records load info in DGROUP [0xa4..0xb8], TLINK-calls s39_f13e, then calls helpers in the f191 span. **No other entry inside the span.** |
| 0x13e–0x190 | **s39_f13e** — framed, 83 bytes, ends `retf`. Vector swap + overlay-file open/close: swaps the INT vector (number at DGROUP [0xa1]) with the saved pair at DGROUP [0x2]/[0x4]; if handle DGROUP [0xb8] is open it closes it, else opens the file named at DGROUP [0x1c] with mode DGROUP [0x6]. **No calls, no other entry inside the span.** |
| 0x191–0x4f1 | **f191 span — FULLY WORKED (Phase 65).** 13 units tile the span exactly (865 bytes, no gaps, no statics): framed **s39_f191** (0x191–0x1b2, 34 B, `retf`; indirect-calls through DGROUP [0x14] and [0x12], TLINK-calls s39_f13e) + 12 frameless near helpers, each ending in a bare near `ret` and bounded by the next entry: **0x1b3** (12 B, build filename in DGROUP via 0x261), **0x1bf** (69 B, DOS version check + environment scan setup), **0x204** (93 B, PATH= env search; mid-body `ret` at 0x229 is its not-found exit, stc set), **0x261** (40 B, copy name + open file; reads the CALLER's frame via `lds si,[bp+6]`), **0x289** (16 B, file read; `lea dx,[bp-0x14]` also caller-frame), **0x299** (128 B, segment-size helper; calls 0x7ab in the f4f2 span), **0x319** (192 B, overlay load walker; calls 0x3e6/0x41f/0x691 and `lcall *[0x16]`), **0x3d9** (13 B, paragraph converter `(ax,dx) -> ax = (dx:ax)>>4` form; **no call or jump target anywhere in the segment reaches it** — standalone block found by tiling), **0x3e6** (57 B, seek + chunked read), **0x41f** (69 B, relocation applier; calls 0x464), **0x464** (96 B, FBOV signature fixer; two exits — mid-body `ret` at 0x4c1 and final `ret` at 0x4c3), **0x4c4** (46 B, tail loader calling 0x3e6/0x41f; **no callers found** either — reached the same tiling way, ends exactly at span end 0x4f1). s39_fe's helper calls (0x1b3, 0x1bf, 0x204, 0x289, 0x299, 0x319) all land here; f891 also calls 0x299. All 13 units MATCHED in Phase 65 (see Match status). |
| 0x4f2–0x7f8 | **f4f2 span — FULLY WORKED (Phase 66).** 16 units: 15 tile the span exactly (775 bytes, no gaps, no statics) and one (0x691) is a shared tail overlapping 0x670. Framed **s39_f4f2** (0x4f2–0x557, 102 B, ends `iret`; the overlay INT handler — odd-BP test far-jumps to the error exit 0:0x327b, saves all regs, walks the interrupt frame, near-calls 0x5a2 twice, `lcall *[0x16]`; entered via the DGROUP far pointer at file 0x21202) + frameless units, each ending in a bare near `ret` unless noted: **0x558** (74 B, load-service core; called only by 0x5a2; its 0x562 block is an internal loop head, not an entry), **0x5a2** (123 B, load-one-overlay; called by f4f2 ×2 and f891; mid-body `ret` at 0x617, then an out-of-line `ljmp 0:0x327b` block at 0x618–0x61c is its error exit — the unit ends in the ljmp, not a ret), **0x61d** (24 B, release overlay segment), **0x635** (59 B, walk segment chain), **0x670** (63 B, build 0xea far-jump stubs; mid-body `ret` at 0x678), **0x691** (30 B, the stub-writing tail of 0x670 as a standalone entry — near-called by s39_f319 at 0x3b0; overlaps 0x670's bytes 0x691–0x6ae exactly), **0x6af** (51 B, build 0x9a far-call stubs), **0x6e2** (81 B, move overlay block down + fix stub headers), **0x733** (30 B, register overlay in chain head), **0x751** (12 B, swap word in table entry; calls 0x75d), **0x75d** (38 B, binary search of the overlay table; reads the caller's BP frame), **0x783** (28 B, compute free segment), **0x79f** (12 B, segment size in paragraphs), **0x7ab** (24 B, total size in paragraphs; called by 0x558 and s39_fe), **0x7c3** (54 B, frameless FAR validator, ends `retf` at span end 0x7f8; **no call/jump target or far pointer anywhere reaches it** — found by exact tiling after 0x7ab's ret, the Phase 65 pattern; presumably reached via a computed/overlay transfer). All 16 units MATCHED in Phase 66 (see Match status). |
| 0x7f9–0x890 | **s39_f7f9 — WORKED (Phase 67).** Framed, 152 B, ends `retf`; register inputs in CX/SI, one byte local at [bp-2]. Two walks over an SS-relative descriptor table (entry = size word [bx], seg [bx+4], link [bx+2]) matching DGROUP [0xa0] (id) against [0xb4] (limit): pass 1 marks the first free slot whose header id matches, pass 2 splices a matching allocated entry into the free chain via `xchg`. No outgoing calls; all branch targets internal (0x816/0x81a/0x848/0x851/0x855/0x88a). No other entry inside the span. |
| 0x891–0x945 | **f891 span — FULLY WORKED (Phase 67).** 4 units tile the span exactly (181 B, no gaps): framed **s39_f891** (0x891–0x8e8, 88 B, ends `retf`; gate on DGROUP [0xa0] == ES:[0] and ES:[0x10]==0 or ES:[0x20]==0xcd, near-calls 0x5a2, then `lcall *[0x16]` with the ES:[0x1a] bit-8 value in AX) + frameless **0x8e9** (91 B, FAR entry — a far pointer to 0x1e2b:0x8e9 is stored at EXE file 0x24abc; DS = 0x1ec0 by immediate, near-calls 0x299, far-calls 0x0000:0x1565 (link placeholder), TLINK-calls s39_fe at 0x933; success exit is the mid-body `retf` at 0x93e, the unit's bytes end in the out-of-line error block `ljmp 0x0000:0x2ad` at 0x93f–0x943) + **0x944** (1 B, lone near `ret` stub) + **0x945** (1 B, lone far `ret` stub; last byte of the segment). The two 1-byte stubs have no call/jump target or far pointer anywhere — standalone ret-terminated units proven by exact tiling of the segment tail (Phase 65 pattern). (Far-pointer-shaped hits at EXE file 0x1cc2–0x1cd2 to interior offsets 0x8ed/0x8f9/0x8fe/0x91e/0x942 are the header descriptor bookkeeping dismissed in Phase 64 — mid-instruction offsets, not entries.) |

## Match status

- s39_fe — MATCHED (Phase 64, attempt 1, `attempt1_s39_fe.c`,
  no options; file offset 0x208be).
- s39_f13e — MATCHED (Phase 64, attempt 1, `attempt1_s39_f13e.c`,
  no options; file offset 0x209ee).
- f191 span — ALL 13 UNITS MATCHED (Phase 65, all attempt 1):
  s39_f191 via plain match.py (`attempt1_s39_f191.c`, no options;
  file offset 0x20a41); the 12 frameless near helpers via the
  frame-patch probe (`probe_s39_f191span.c` /
  `probe_s39_f191span.py`, probe_s28_h4c2 pattern: drop BCC's
  55 8b ec prefix, suffix 5d cb -> c3; zero DGROUP fixups
  asserted). File offsets: f1b3 0x20a63, f1bf 0x20a6f, f204
  0x20ab4, f261 0x20b11, f289 0x20b39, f299 0x20b49, f319
  0x20bc9, f3d9 0x20c89, f3e6 0x20c96, f41f 0x20ccf, f464
  0x20d14, f4c4 0x20d74.
- f4f2 span — ALL 16 UNITS MATCHED (Phase 66): s39_f4f2 via
  the frame-patch probe variant in `probe_s39_f4f2span.py`
  (source `attempt1_s39_f4f2.c`; BCC's 55 8b ec frame and 5d
  are genuine, only the appended cb is patched to cf for the
  iret ending; attempt 2 — attempt 1 wrongly dropped the
  genuine prefix too); the 15 frameless units via
  `probe_s39_f4f2span.c` / `probe_s39_f4f2span.py` (all
  attempt 1; per-unit suffix patch: c3 for the near helpers,
  cb for f7c3's retf, suffix dropped entirely for f5a2 whose
  bytes end in the ljmp block; zero DGROUP fixups asserted).
  File offsets: f4f2 0x20da2, f558 0x20e08, f5a2 0x20e52,
  f61d 0x20ecd, f635 0x20ee5, f670 0x20f20, f691 0x20f41,
  f6af 0x20f5f, f6e2 0x20f92, f733 0x20fe3, f751 0x21001,
  f75d 0x2100d, f783 0x21033, f79f 0x2104f, f7ab 0x2105b,
  f7c3 0x21073.
- s39_f7f9 — MATCHED (Phase 67, attempt 1, `attempt1_s39_f7f9.c`,
  plain match.py, no options; file offset 0x210a9).
- f891 span — ALL 4 UNITS MATCHED (Phase 67, all attempt 1):
  s39_f891 via plain match.py (`attempt1_s39_f891.c`, no
  options; file offset 0x21141); the 3 frameless units via
  `probe_s39_f891span.c` / `probe_s39_f891span.py` (frame
  patch: drop BCC's 55 8b ec prefix AND 5d cb suffix — the
  f5a2 suffix-dropped variant; zero DGROUP fixups asserted).
  File offsets: f8e9 0x21199, f944 0x211f4, f945 0x211f5.

## Completion accounting — SegInfo #39 is COMPLETE

Every byte of the segment is accounted for; the spans tile
0x0–0x945 (= maxoff 0x946, 2,374 bytes) with no gaps:

| Range | Bytes | Content |
|---|---|---|
| 0x0–0x2 | 3 | predecessor overlap (seg #38 tail, not live surface) |
| 0x3–0xd | 11 | head data (DGROUP seg word, data seg word, "PATH=" string) |
| 0xe–0x13d | 304 | s39_fe (Phase 64) |
| 0x13e–0x190 | 83 | s39_f13e (Phase 64) |
| 0x191–0x4f1 | 865 | f191 span, 13 units (Phase 65) |
| 0x4f2–0x7f8 | 775 | f4f2 span, 15 tiling units (Phase 66; +f691, a 30 B shared-tail duplicate entry overlapping 0x670, counted once here) |
| 0x7f9–0x890 | 152 | s39_f7f9 (Phase 67) |
| 0x891–0x945 | 181 | f891 span, 4 units (Phase 67) |
| **Total** | **2,374 = 0x946** | |

**Verdict: SegInfo #39 is COMPLETE.** All 36 code units in the
segment are byte-exact matched (Phases 64–67); the only non-code
bytes are the 3 predecessor-overlap bytes and the 11 head-data
bytes, both identified above. No unworked surface remains.
