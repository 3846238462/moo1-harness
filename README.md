# moo1-harness

The verification & research harness from a byte-exact matching-decompilation
project: the tools and documentation used to inventory, census, and verify a
pair of 1993 DOS executables against their own structure — **tools and
documentation only**. The project name is initials-based, after the target
executables' initials.

## What this is

- `parse_mz.py` — a parser for the MZ/FBOV overlay format used by the target
  executables.
- `build/` — the census / inventory / verification tools, plus frozen
  inventory snapshots produced by them (see "Verification" below).
- `harness/match.py` — a one-function matching harness: compile a candidate
  C function with the original toolchain and compare its bytes against your
  own copy of an original executable.
- `harness/*_structure.md`, `docs/SPIKE-NOTES.md` — the research journal and
  per-segment structure notes (scrubbed for release; see `SCRUB-LOG.md`).
- `startup/` — DOSBox configuration snippets used by the harness.

## Legal block — read this first

**(a) No game code.** This release contains NO game executable, NO
reconstructed game source, and NO embedded game code or data ranges. It
includes format constants, fingerprints (checksums), and observed layout
metadata — including small project-specific segment mappings retained in
the tools (e.g. `mkinventory`'s `SPECIAL_SEG`), which are observed layout
metadata of the target executables.

**(b) You must own the original game.** The tools read **your** copy of the
original executables at runtime; nothing here works from, or substitutes
for, the original game. Buy it: **Master of Orion 1+2 on GOG** —
https://www.gog.com/en/game/master_of_orion_1_2 (DRM-free).

**(c) No affiliation.** This project is not affiliated with or endorsed by
Wargaming or SimTex.

**(d) Anti-piracy.** Do not use these tools with a copy of the game you do
not own.

**(e) Honest scope.** This is a **verification & research harness**. It does
NOT produce a playable game and ships no build products. The finisher /
link-stage tools are not part of this tranche.

**(f) Toolchain disclaimer.** Some tools (`build/probe16.py`, and
`harness/match.py`'s compile step) require the Borland C++ 3.1 toolchain
and DOSBox, which are NOT provided here and must be obtained separately.

**(g) Deliberately excluded.** Private adapter data (the seg20 table),
toolchain binaries, game assets, reconstructed sources, and byte-dump logs
are not part of this release. The seg20 merge step needs a private adapter
input that is not included: `merge_structure.py` skips that step with a
warning when it is absent.

**(h) License.** The tools and docs in this release are MIT-licensed; see
the `LICENSE` file.

## Supported commands (tranche 1)

Place your own copies of the two original executables in a `game/` folder
next to this README (`game/ORION.EXE`, `game/STARMAP.EXE`) — several tools
look for them there. Other tools take the path explicitly.

| Tool | What it does | What it reads | Prerequisites |
|---|---|---|---|
| `parse_mz.py EXE [EXE ...]` | Parses and reports an MZ/FBOV executable's header, segments, stubs and overlays | A user-supplied EXE path | Python 3 |
| `build/census.py` | Census-verifies segment tiles against the inventory (coverage, boundaries, prologue and far-call censuses) | `game/` EXEs, the snapshots in `build/`, the research journal at the **tree root**, and extracted segment tiles under `build/tiles/`. **In this release layout it does not run standalone**: the journal is shipped under `docs/` rather than at the root, and tiles are not shipped at all (they are byte ranges of the original). It is included as part of the reviewed toolset and as the tool that produced the census snapshot | Python 3 |
| `build/mkinventory.py` | Rebuilds the span inventory from candidate-source headers and journal records; writes `build/manifest_regen.json` by default | Candidate sources and records in the working layout; the staged snapshots are its reference data | Python 3 |
| `build/mkmanifest.py` | Emits `build/manifest.csv` from the inventory + census data | The staged snapshots in `build/` | Python 3 |
| `build/merge_structure.py` | Merges the `harness/*_structure.md` inventories into `build/manifest_raw.json` (rewrites it in place, atomically) | The staged snapshots and structure docs; the seg20 adapter input is optional and absent here — that step is skipped with a warning | Python 3 |
| `build/imagediff.py PRODUCED.EXE ORIGINAL.EXE` | Region-grouped whole-image diff between two executables; exit 0 only on byte-for-byte identity, 1 on a difference, 2 on a usage error | Two user-supplied EXE paths; the staged `build/seginfo.json` snapshot for region diagnostics | Python 3 |
| `build/probe16.py` | Linker probe: does the linker stub a root→overlay fixup from a synthesised module, with/without a module header record? | Synthetic modules it generates itself | Python 3, **Borland C++ 3.1 toolchain + DOSBox (not provided)** |
| `build/omf.py` | OMF (Intel OBJ) parse/write library used by the other tools | Imported as a library; OBJ files supplied by the calling tool | Python 3 |
| `harness/match.py FUNC.C FUNCNAME [--exe ORION\|STARMAP] ...` | Compiles one candidate C function and compares its bytes against the original | Your `game/` EXE and a candidate source **you** supply (no candidate sources are shipped) | Python 3, **Borland C++ 3.1 toolchain + DOSBox (not provided)** for the compile step |

## Smoke test

With your own `game/ORION.EXE` and `game/STARMAP.EXE` in place, from the
top of this tree:

```sh
python3 parse_mz.py game/ORION.EXE
python3 build/imagediff.py game/ORION.EXE game/ORION.EXE      # expect: identical, exit 0
python3 build/imagediff.py game/STARMAP.EXE game/ORION.EXE    # expect: a clean difference report, exit 1
python3 build/merge_structure.py                              # expect: the seg20 step skipped with a warning
python3 harness/match.py                                      # expect: usage text, exit 2 (no toolchain needed for this check)
```

`build/census.py` is not part of the smoke test: as the table above
states, it expects the working layout (journal at the tree root, tiles
under `build/tiles/`) that this release deliberately does not reproduce.

`build/probe16.py` without a Borland toolchain / DOSBox in the expected
layout cannot run its link experiments — it needs those prerequisites in
place first (see (f) above).

## Verification

The inventory snapshots in `build/` (`manifest.csv`, `manifest_raw.json`,
`census.json`, `seginfo.json`, `dgroup-orion.json`, `dgroup-starmap.json`,
`census-report.md`) were produced by these tools from the author's own
copy of the game; they are frozen snapshots as of December 7, 2026. The
checksums of the two original executables let you confirm your copy is
the one the inventory describes:

- First executable (`ORION.EXE`): MD5 `b3d04fca9a7714bd92178b98c0119bc0`
- Second executable (`STARMAP.EXE`): MD5 `fb27ca6143eb9eee185b6a89b24b3b7a`
