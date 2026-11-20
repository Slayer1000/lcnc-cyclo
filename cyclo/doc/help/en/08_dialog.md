# Dialog commands and G-code

[← Contents](README.md)

LCNC-Cyclo translates dialog programs (`.h`) into LinuxCNC G-code. What is executed is always real
G-code; LinuxCNC itself remains unchanged. The **G-code** view of the program shows the result.

## Path functions and program structure

| Dialog | LinuxCNC | Note |
|---|---|---|
| `BEGIN PGM … MM` / `END PGM` | header `G17 G21 G40 G49 G80 G90 G94 G64` / `M2` | `INCH` → `G20` |
| `BLK FORM 0.1 Z …` / `0.2 …` | comment | blank for the simulation |
| `BLK FORM CYLINDER Z R40 L20 DIST+0 RI10` | comment | round blank or tube (`D`/`DI` instead of `R`/`RI` possible); axis `Z` upright, `X`/`Y` lying; along the axis from `DIST−L` to `DIST`; the axis passes through the datum, `X`/`Y`/`Z` after it shift it (Cyclo extension) |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y… F200` | incremental values (`IX`) are calculated statically or at run time |
| `FMAX` / `FAUTO` | `G0` / feed rate from `TOOL CALL` | FMAX applies only to the block |
| `CC X Y` + `C X Y DR±` | `G2`/`G3` with I/J | |
| `CR X Y R± DR±` | `G2`/`G3` with R | |
| `CT X Y` | arc tangential to the previous element | |
| `RND R`, `CHF` | transition points are calculated | between straight lines and arcs |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, radius compensation with allowance | tool name instead of number possible |
| `M91` in the block | `G53` (machine coordinates) | e.g. `L Z-10 R0 FMAX M91` |
| `M13` / `M14` | `M3 M8` / `M4 M8` | |
| `M128` / `FUNCTION TCPM` | `M428` (adjustable via `[CYCLO] M128`) | |
| `/ L …` | block skip | |
| `* - Text`, `; Text` | comment | |

## Subprograms and repetitions

| Dialog | Implementation |
|---|---|
| `LBL n … LBL 0` (after `M30`) and `CALL LBL n` | the subprogram is inserted at the call position – with active tool, mirroring and scaling factor |
| `LBL n` … `CALL LBL n REP k` | program section repeat (`repeat`) |
| `CALL PGM file` or cycle 12 `PGM CALL` | `o<file> call` |

## Q parameters

| Dialog | LinuxCNC |
|---|---|
| `Q1 = 5`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` |
| formulas `Q2 = SIN Q1 * 2 + SQ Q3` | evaluated at run time |
| cycle parameters `Q200=…` in the `CYCL DEF` | available as Q parameters |

## Cycles and patterns

* `CYCL DEF …` with `M99` or `CYCL CALL` at the current position,
* `CYCL CALL PAT` with `PATTERN DEF` (POS, ROW, PAT, FRAME, CIRC, PITCHCIRC),
* patterns 220/221, coordinate transformations 8/10/11/26, `TRANS DATUM` (G52),
* all cycles: [Cycles](07_zyklen.md).

`CYCL DEF` may be written on several lines (with `~`) or on one line.

## Tilted working plane (PLANE)

| Dialog | LinuxCNC |
|---|---|
| `PLANE SPATIAL SPA SPB SPC` | `G68.2 P1 Q123` (spatial angles) |
| `PLANE EULER` | `G68.2 P0 Q313` |
| `PLANE VECTOR` / `POINTS` / `PROJECTED` | `G68.2 P3` with base and normal vector |
| `PLANE RELATIV` | `G68.4` |
| `PLANE AXIAL B…` | `G68.2 P1` from the axis angle |
| `… MOVE` / `TURN` / `STAY` | `G53.6` / `G53.1` / `G53.2` (Q120–Q122) |
| `SEQ±`, `TABLE ROT`, `MB MAX` | choice of solution, retraction before tilting |
| `PLANE RESET` | `G69`, TCP off |

Requires the LinuxCNC kinematics with tilted plane support (master branch); on the Mikron VCE 1000
with `xyzbh-kins` and B head. Example `examples/4ACHS_PLANE.h`.

## Not implemented yet

Jumps `FN 9–12 … GOTO`, polar coordinates `LP/CP`, FK programming, `M140`, `M144`, cycle 18,
cylinder surface 27–29/39, probing cycles in the program (`TCH PROBE`).
