# Dialog-Befehle und G-Code

[← Inhalt](README.md)

LCNC-Cyclo übersetzt Dialog (`.h`) in LinuxCNC-G-Code. Ausgeführt wird immer echter G-Code;
LinuxCNC selbst bleibt unverändert. Die Ansicht **G-Code** im Programm zeigt das Ergebnis.

## Bahnfunktionen und Programmaufbau

| Dialog | LinuxCNC | Hinweis |
|---|---|---|
| `BEGIN PGM … MM` / `END PGM` | Kopf `G17 G21 G40 G49 G80 G90 G94 G64` / `M2` | `INCH` → `G20` |
| `BLK FORM 0.1 Z …` / `0.2 …` | Kommentar | Rohteil für die Simulation |
| `BLK FORM CYLINDER Z R40 L20 DIST+0 RI10` | Kommentar | rundes Rohteil bzw. Rohr (`D`/`DI` statt `R`/`RI` möglich); Achse `Z` stehend, `X`/`Y` liegend; entlang der Achse von `DIST−L` bis `DIST`; die Achse geht durch den Nullpunkt, `X`/`Y`/`Z` danach verschieben sie (Cyclo-Erweiterung) |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y… F200` | inkremental (`IX`) wird statisch oder zur Laufzeit gerechnet |
| `FMAX` / `FAUTO` | `G0` / Vorschub aus `TOOL CALL` | FMAX gilt nur im Satz |
| `CC X Y` + `C X Y DR±` | `G2`/`G3` mit I/J | |
| `CR X Y R± DR±` | `G2`/`G3` mit R | |
| `CT X Y` | Bogen tangential zum vorigen Element | |
| `RND R`, `CHF` | Übergangspunkte werden berechnet | zwischen Geraden und Bögen |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, Radiuskorrektur mit Aufmaß | Werkzeugname statt Nummer möglich |
| `M91` im Satz | `G53` (Maschinenkoordinaten) | z. B. `L Z-10 R0 FMAX M91` |
| `M13` / `M14` | `M3 M8` / `M4 M8` | |
| `M128` / `FUNCTION TCPM` | `M428` (einstellbar `[CYCLO] M128`) | |
| `/ L …` | Ausblendsatz | |
| `* - Text`, `; Text` | Kommentar | |

## Unterprogramme und Wiederholungen

| Dialog | Umsetzung |
|---|---|
| `LBL n … LBL 0` (nach `M30`) und `CALL LBL n` | das Unterprogramm wird an der Aufrufstelle eingesetzt – mit aktivem Werkzeug, Spiegeln und Maßfaktor |
| `LBL n` … `CALL LBL n REP k` | Programmteil-Wiederholung (`repeat`) |
| `CALL PGM datei` bzw. Zyklus 12 `PGM CALL` | `o<datei> call` |

## Q-Parameter

| Dialog | LinuxCNC |
|---|---|
| `Q1 = 5`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` |
| Formeln `Q2 = SIN Q1 * 2 + SQ Q3` | zur Laufzeit ausgewertet |
| Zyklusparameter `Q200=…` im `CYCL DEF` | als Q-Parameter verfügbar |

## Zyklen und Muster

* `CYCL DEF …` mit `M99` bzw. `CYCL CALL` an der aktuellen Position,
* `CYCL CALL PAT` mit `PATTERN DEF` (POS, ROW, PAT, FRAME, CIRC, PITCHCIRC),
* Muster 220/221, Koordinatenumrechnung 8/10/11/26, `TRANS DATUM` (G52),
* alle Zyklen: [Zyklen](07_zyklen.md).

`CYCL DEF` darf mehrzeilig (mit `~`) oder einzeilig geschrieben sein.

## Geschwenkte Bearbeitungsebene (PLANE)

| Dialog | LinuxCNC |
|---|---|
| `PLANE SPATIAL SPA SPB SPC` | `G68.2 P1 Q123` (Raumwinkel) |
| `PLANE EULER` | `G68.2 P0 Q313` |
| `PLANE VECTOR` / `POINTS` / `PROJECTED` | `G68.2 P3` mit Basis- und Normalenvektor |
| `PLANE RELATIV` | `G68.4` |
| `PLANE AXIAL B…` | `G68.2 P1` aus dem Achswinkel |
| `… MOVE` / `TURN` / `STAY` | `G53.6` / `G53.1` / `G53.2` (Q120–Q122) |
| `SEQ±`, `TABLE ROT`, `MB MAX` | Lösungsauswahl, Rückzug vor dem Schwenken |
| `PLANE RESET` | `G69`, TCP aus |

Braucht die LinuxCNC-Kinematik mit geschwenkter Ebene (Master-Stand); bei der Mikron VCE 1000 mit
`xyzbh-kins` und B-Kopf. Beispiel `examples/4ACHS_PLANE.h`.

## Noch nicht umgesetzt

Sprünge `FN 9–12 … GOTO`, Polarkoordinaten `LP/CP`, FK-Programmierung, `M140`, `M144`, Zyklus 18,
Zylindermantel 27–29/39, Antastzyklen im Programm (`TCH PROBE`).
