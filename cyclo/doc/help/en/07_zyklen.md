# Cycles

All cycles that LCNC-Cyclo translates into LinuxCNC G-code. The descriptions and pictures are our own texts and drawings; parameter names, prompts and input ranges are our own wording as well. In the form (Programming) every field shows the same picture with the dimension being edited highlighted in orange.

Implementation: **G-code subroutine** = LinuxCNC calculates at run time; **calculated** = the path is generated during translation and embedded relative to the call position; **takes effect immediately** = coordinate transformation or data for later cycles (DEF-active).

## Overview

- **Drilling:** [200 BOHREN](#zyklus-200), [201 REIBEN](#zyklus-201), [202 AUSDREHEN](#zyklus-202), [203 BOHREN MIT ABNAHME](#zyklus-203), [204 SENKEN VON UNTEN](#zyklus-204), [205 TIEFBOHREN](#zyklus-205), [208 BOHRUNG FRAESEN](#zyklus-208), [240 ZENTRIEREN](#zyklus-240), [241 TIEFBOHREN EINSCHNEIDIG](#zyklus-241)
- **Threads:** [206 GEWINDEBOHREN](#zyklus-206), [207 GEWINDEBOHREN STARR](#zyklus-207), [209 GEWINDEBOHREN SPANBRUCH](#zyklus-209), [262 GEWINDEFRAESEN](#zyklus-262), [263 GEWINDE MIT SENKUNG](#zyklus-263), [264 GEWINDE MIT BOHREN](#zyklus-264), [265 GEWINDE HELIX](#zyklus-265), [267 AUSSENGEWINDE](#zyklus-267)
- **Pockets, studs, slots:** [251 RECHTECKTASCHE](#zyklus-251), [252 KREISTASCHE](#zyklus-252), [253 NUT](#zyklus-253), [254 BOGENNUT](#zyklus-254), [256 RECHTECKZAPFEN](#zyklus-256), [257 KREISZAPFEN](#zyklus-257), [258 VIELECKZAPFEN](#zyklus-258)
- **Face milling:** [232 PLANEN](#zyklus-232), [233 PLANEN MIT WAENDEN](#zyklus-233)
- **Patterns:** [220 PUNKTE AUF KREIS](#zyklus-220), [221 PUNKTE AUF RASTER](#zyklus-221)
- **SL contours:** [14 KONTUR](#zyklus-14), [20 KONTURDATEN](#zyklus-20), [21 VORBOHREN](#zyklus-21), [22 RAEUMEN](#zyklus-22), [23 BODEN SCHLICHTEN](#zyklus-23), [24 SEITE SCHLICHTEN](#zyklus-24), [25 KONTURZUG](#zyklus-25), [270 KONTURZUG AN/AB](#zyklus-270), [275 KONTURNUT TROCHOIDAL](#zyklus-275)
- **Contour pockets:** [271 KT DATEN](#zyklus-271), [272 KT RAEUMEN](#zyklus-272), [273 KT BODEN SCHLICHTEN](#zyklus-273), [274 KT SEITE SCHLICHTEN](#zyklus-274), [277 KT FASE](#zyklus-277), [1271 KT RECHTECK](#zyklus-1271), [1272 KT KREIS](#zyklus-1272), [1273 KT NUT/STEG](#zyklus-1273), [1278 KT VIELECK](#zyklus-1278), [1281 KT BEGRENZUNG RECHTECK](#zyklus-1281), [1282 KT BEGRENZUNG KREIS](#zyklus-1282)
- **Coordinate transformation:** [8 SPIEGELN](#zyklus-8), [10 DREHUNG](#zyklus-10), [11 MASSFAKTOR](#zyklus-11), [26 MASSFAKTOR ACHSWEISE](#zyklus-26), [247 BEZUGSPUNKT](#zyklus-247)
- **Special cycles:** [9 VERWEILZEIT](#zyklus-9), [12 PGM CALL](#zyklus-12), [13 ORIENTIERUNG](#zyklus-13), [32 TOLERANZ](#zyklus-32), [225 GRAVIEREN](#zyklus-225), [2028 GRUNDSTELLUNG](#zyklus-2028), [2225 BESCHRIFTEN](#zyklus-2225)

## Drilling

<a id="zyklus-200"></a>

### 200 BOHREN

Simple drilling with chip breaking by infeed: the tool moves at rapid traverse to the set-up
clearance Q200 above the surface Q203, drills deeper by Q202 at a time with Q206, retracts to the
set-up clearance in between to clear chips and finishes at the depth Q201. With Q395 = 1 the depth
refers to the full tool diameter (the drill point is taken into account from T-ANGLE). At the end
the tool retracts to the 2nd set-up clearance Q204.

![Cycle 200](bilder/zyklen/200.svg)

*Implementation:* G-code subroutine – as LinuxCNC subroutine `cyclo_cycl200.ngc`, Q parameters at run time

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q202 | Infeed | 0...100000 |
| Q210 | Dwell at top | 0...3600 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q395 | Depth reference | 0...1 – 0: Tool tip, 1: Start of full diameter |

Example:

```
CYCL DEF 200 BOHREN ~
  Q200=+2 ;Set-up clearance ~
  Q201=-15 ;Depth ~
  Q206=+150 ;Plunging feed ~
  Q202=+5 ;Infeed ~
  Q210=+0 ;Dwell at top ~
  Q203=+0 ;Surface ~
  Q204=+50 ;2nd set-up clearance ~
  Q211=+0 ;Dwell at bottom ~
  Q395=+0 ;Depth reference
L X+30 Y+20 R0 FMAX M99
```

<a id="zyklus-201"></a>

### 201 REIBEN

Reaming: in one pass with Q206 to the depth Q201, dwell Q211 at the bottom, retract with the feed
rate Q208 (0 = with Q206).

![Cycle 201](bilder/zyklen/201.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |

<a id="zyklus-202"></a>

### 202 AUSDREHEN

Boring: drill to depth, dwell, stop the spindle oriented (M19, angle Q336), move the cutting edge
away from the wall by Q214 and only then pull out – no retraction mark.

![Cycle 202](bilder/zyklen/202.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q214 | Disengage | 0...4 – 0: Do not disengage, 1: Minus 1st axis, 2: Minus 2nd axis, 3: Plus 1st axis, 4: Plus 2nd axis |
| Q336 | Spindle angle | 0...360 |

<a id="zyklus-203"></a>

### 203 BOHREN MIT ABNAHME

Universal drilling: infeed Q202 that becomes smaller by Q212 after every step (not below Q205).
Q213 sets how often the tool retracts only briefly for chip breaking (Q256) instead of fully.
Dwell times at top and bottom, retraction feed Q208.

![Cycle 203](bilder/zyklen/203.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q202 | Infeed | 0...100000 |
| Q210 | Dwell at top | 0...3600 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q212 | Decrement | 0...100000 |
| Q213 | Chip breaks | 0...99999 |
| Q205 | Minimum infeed | 0...100000 |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q256 | Chip break retraction | 0...100000 alternatively PREDEF |
| Q395 | Depth reference | 0...1 – 0: Tool tip, 1: Start of full diameter |

<a id="zyklus-204"></a>

### 204 SENKEN VON UNTEN

Back counterboring with a counterbore tool that fits through the hole: orient the spindle (Q336),
offset the tool by the clearance Q251 in direction Q214, move down through the hole, back to the
centre, counterbore from below with M3 to the depth Q249, dwell Q255, then leave again oriented
and offset. Q250 material thickness, Q252 cutting edge height.

![Cycle 204](bilder/zyklen/204.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q249 | Counterbore depth | -100000...100000 |
| Q250 | Material thickness | 0.0001...100000 |
| Q251 | Off-center distance | 0.0001...100000 |
| Q252 | Tool edge height | -100000...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q254 | Counterbore feed | 0...100000 alternatively FAUTO, FU |
| Q255 | Dwell | 0...99999 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q214 | Disengage | 0...4 – 0: Do not disengage, 1: Minus 1st axis, 2: Minus 2nd axis, 3: Plus 1st axis, 4: Plus 2nd axis |
| Q336 | Spindle angle | 0...360 |

<a id="zyklus-205"></a>

### 205 TIEFBOHREN

Universal pecking: like 203 with an advanced stop distance Q258/Q259 (after chip clearing, rapid
traverse to just above the last hole bottom), chip breaking every Q257 and a deeper starting point
Q379 for pre-drilled holes.

![Cycle 205](bilder/zyklen/205.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q202 | Infeed | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q212 | Decrement | 0...100000 |
| Q205 | Minimum infeed | 0...100000 |
| Q258 | Upper advanced stop distance | 0...100000 |
| Q259 | Lower advanced stop distance | 0...100000 |
| Q257 | Chip break depth | 0...100000 |
| Q256 | Chip break retraction | 0...100000 alternatively PREDEF |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q379 | Deepened start | 0...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q395 | Depth reference | 0...1 – 0: Tool tip, 1: Start of full diameter |
| Q373 | Re-approach feed | 0...100000 alternatively FAUTO, FMAX, FU, FZ |

<a id="zyklus-208"></a>

### 208 BOHRUNG FRAESEN

Bore milling: a hole with the diameter Q335 is milled along a helix, pitch per revolution Q334.
With a pre-drilled diameter Q342 the path starts larger. Q351 selects climb or up-cut milling.

![Cycle 208](bilder/zyklen/208.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q334 | Infeed per revolution | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q335 | Target Ø | 0...100000 |
| Q342 | Pre-drilled Ø | 0...100000 |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q370 | Overlap | 0...1.999 |

<a id="zyklus-240"></a>

### 240 ZENTRIEREN

Centring: either to the diameter Q344 (Q343 = 1, depth from the point angle T-ANGLE of the tool)
or to the depth Q201 (Q343 = 0). Dwell Q211.

![Cycle 240](bilder/zyklen/240.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q343 | Diameter/depth | 0...1 – 0: To depth, 1: To diameter |
| Q201 | Depth | -100000...100000 |
| Q344 | Countersink Ø | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q342 | Pre-drilled Ø | 0...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |

<a id="zyklus-241"></a>

### 241 TIEFBOHREN EINSCHNEIDIG

Single-lip deep-hole drilling: with Q253 to the deepened starting point Q379 (pilot hole), switch
on the spindle there in direction Q426 at the speed Q428 (moving in and out with Q427), coolant via
the M functions Q429/Q430, drill with Q206, at the end dwell and retract with Q208. Optional infeed
Q202 with decrement Q212 down to Q205.

![Cycle 241](bilder/zyklen/241.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q379 | Deepened start | 0...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q426 | Direction in/out | 3...5 – 3: Clockwise (M3), 4: Counterclockwise (M4), 5: Spindle stopped |
| Q427 | Speed in/out | 1...99999 |
| Q428 | Drilling speed | 0...99999 |
| Q429 | Coolant on | 0...999 |
| Q430 | Coolant off | 0...999 |
| Q435 | Dwell depth | 0...100000 |
| Q401 | Feed factor % | 0.0001...100 |
| Q202 | Infeed | 0...100000 |
| Q212 | Decrement | 0...100000 |
| Q205 | Minimum infeed | 0...100000 |

## Threads

<a id="zyklus-206"></a>

### 206 GEWINDEBOHREN

Tapping with a floating tap holder: feed rate = speed × pitch (Q206), dwell Q211 at the bottom, the
direction of rotation is reversed for retracting.

![Cycle 206](bilder/zyklen/206.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Thread depth | -100000...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q211 | Dwell at bottom | 0...3600 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |

<a id="zyklus-207"></a>

### 207 GEWINDEBOHREN STARR

Rigid tapping (spindle synchronised): LinuxCNC `G33.1` with the pitch Q239 (sign = right-hand /
left-hand thread). Needs a spindle encoder on the real machine.

![Cycle 207](bilder/zyklen/207.svg)

*Implementation:* calculated – G33.1

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Thread depth | -100000...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |

<a id="zyklus-209"></a>

### 209 GEWINDEBOHREN SPANBRUCH

Like 207 with chip breaking: thread in steps of Q257, after every step retract by Q256 or reverse
the spindle. As `G33.1` always returns to its starting point, every step starts at the set-up
clearance.

![Cycle 209](bilder/zyklen/209.svg)

*Implementation:* calculated – G33.1, steps from the set-up clearance

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Thread depth | -100000...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q257 | Chip break depth | 0...100000 |
| Q256 | Chip break retraction | 0...100000 alternatively PREDEF |
| Q336 | Spindle angle | 0...360 |
| Q403 | Speed factor | 0.0001...10 |

<a id="zyklus-262"></a>

### 262 GEWINDEFRAESEN

Thread milling in a pre-drilled hole (nominal diameter Q335, pitch Q239): approach tangentially,
helix(es) over the thread depth Q201, Q355 threads per revolution offset. Q351 climb / up-cut
milling.

![Cycle 262](bilder/zyklen/262.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q335 | Target Ø | 0...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q201 | Thread depth | -100000...100000 |
| Q355 | Threads per step | 0...99999 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q512 | Approach feed | 0...100000 alternatively FAUTO |

<a id="zyklus-263"></a>

### 263 GEWINDE MIT SENKUNG

Thread milling with countersinking: first the countersink on the face (Q358/Q359), then the thread
like 262. The thread mill countersinks with its face.

![Cycle 263](bilder/zyklen/263.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q335 | Target Ø | 0...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q201 | Thread depth | -100000...100000 |
| Q356 | Counterbore depth | -100000...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q357 | Side clearance | 0...100000 |
| Q358 | Front countersink depth | -100000...100000 |
| Q359 | Front offset | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q254 | Counterbore feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q512 | Approach feed | 0...100000 alternatively FAUTO |

<a id="zyklus-264"></a>

### 264 GEWINDE MIT BOHREN

Thread drilling/milling: drill (infeed Q202, chip breaking Q257/Q256), countersink on the face,
then mill the thread – all with one tool.

![Cycle 264](bilder/zyklen/264.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q335 | Target Ø | 0...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q201 | Thread depth | -100000...100000 |
| Q356 | Drilling depth | -100000...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q202 | Infeed | 0...100000 |
| Q258 | Upper advanced stop distance | 0...100000 |
| Q257 | Chip break depth | 0...100000 |
| Q256 | Chip break retraction | 0...100000 alternatively PREDEF |
| Q358 | Front countersink depth | -100000...100000 |
| Q359 | Front offset | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q512 | Approach feed | 0...100000 alternatively FAUTO |

<a id="zyklus-265"></a>

### 265 GEWINDE HELIX

Helical thread drilling/milling: into solid material along a helix with the thread pitch, face
countersinking before or after the thread (Q360).

![Cycle 265](bilder/zyklen/265.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q335 | Target Ø | 0...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q201 | Thread depth | -100000...100000 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q358 | Front countersink depth | -100000...100000 |
| Q359 | Front offset | 0...100000 |
| Q360 | Countersink when | 0...1 – 0: Before, 1: After |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q254 | Counterbore feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |

<a id="zyklus-267"></a>

### 267 AUSSENGEWINDE

Outside thread milling on a stud: face countersinking (optional), then the thread from outside
around the nominal diameter Q335.

![Cycle 267](bilder/zyklen/267.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q335 | Target Ø | 0...100000 |
| Q239 | Pitch | -99.9999...99.9999 |
| Q201 | Thread depth | -100000...100000 |
| Q355 | Threads per step | 0...99999 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q358 | Front countersink depth | -100000...100000 |
| Q359 | Front offset | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q254 | Counterbore feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q512 | Approach feed | 0...100000 alternatively FAUTO |

## Pockets, studs, slots

<a id="zyklus-251"></a>

### 251 RECHTECKTASCHE

Rectangular pocket Q218 × Q219 with corner radius Q220 and angle of rotation Q224. Roughing in a
spiral from the inside out with path overlap Q370, plunging according to Q366 (vertical, helical or
reciprocating with the plunge angle of the tool), finishing of side (Q368) and floor (Q369) with
Q385. Q215 selects roughing / finishing / both. Position relative to Q367.

Roughing path: the helix (diameter just below the tool diameter, pitch = plunge angle of the tool)
starts 1 mm above the surface or above the previous level. The rings are joined by tangential
S-arcs; the starting point of each ring moves on in the direction of travel so that no mark is left
in one place. Inner rings have a small minimum corner radius (6.4 % of the tool radius), further out
the corner radius Q220 minus the distance to the wall. After every level the tool leaves inwards
on a tangential arc and lifts off at the same time. The wall is finished with tangential approach
and departure arcs. 253 uses the same path (helix at the slot end), 252 its own (see there).

![Cycle 251](bilder/zyklen/251.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q218 | Length | -100000...100000 |
| Q219 | Width | -100000...100000 |
| Q220 | Corner radius | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q224 | Rotation | -360...360 |
| Q367 | Position | 0...4 – 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q338 | Finishing infeed | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q370 | Overlap | 0.0001...1.999 |
| Q366 | Plunging | 0...2 alternatively PREDEF – 0: Vertically, 1: On a helix, 2: Reciprocating |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q439 | Feed reference | 0...3 – 0: Tool center, 1: Cutting edge only when finishing, 2: Cutting edge when finishing and plunging, 3: Always cutting edge |

<a id="zyklus-252"></a>

### 252 KREISTASCHE

Circular pocket with diameter Q223, otherwise like 251.

Roughing path: the helix lies next to the centre and ends tangentially in the pocket centre. From
there a spiral of semicircles runs outwards whose centres lie alternately in the pocket centre and
offset by half the stepover. So there are no transitions between the paths. On the outside a full
circle on the wall path completes the pocket, then the tool leaves inwards on an arc and lifts
off at the same time.

![Cycle 252](bilder/zyklen/252.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q223 | Diameter | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q338 | Finishing infeed | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q370 | Overlap | 0.0001...1.999 |
| Q366 | Plunging | 0...1 alternatively PREDEF – 0: Vertically, 1: On a helix |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q439 | Feed reference | 0...3 – 0: Tool center, 1: Cutting edge only when finishing, 2: Cutting edge when finishing and plunging, 3: Always cutting edge |

<a id="zyklus-253"></a>

### 253 NUT

Straight slot with length Q218 and width Q219, rotated by Q374. Reciprocating or helical plunging
inside the slot, finishing of the walls.

Roughing path: the helix sits at the end of the slot centre line and ends tangentially in a thin
loop around the centre line. From there an S-arc leads onto the wall path; afterwards the tool
leaves inwards on an arc and lifts off at the same time.

![Cycle 253](bilder/zyklen/253.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q218 | Slot length | 0...100000 |
| Q219 | Slot width | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q374 | Rotation | -360...360 |
| Q367 | Slot position | 0...4 – 0: Slot centre, 1: Left end, 2: Centre of left arc, 3: Centre of right arc, 4: Right end |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q338 | Finishing infeed | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q366 | Plunging | 0...2 alternatively PREDEF – 0: Vertically, 1: On a helix, 2: Reciprocating |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q439 | Feed reference | 0...3 – 0: Tool center, 1: Cutting edge only when finishing, 2: Cutting edge when finishing and plunging, 3: Always cutting edge |

<a id="zyklus-254"></a>

### 254 BOGENNUT

Circular slot on a pitch circle (centre Q216/Q217, pitch circle diameter Q375, starting angle Q376,
angular length Q248), width Q219. Several slots with angle step Q378 and number Q377.

![Cycle 254](bilder/zyklen/254.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q219 | Slot width | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q375 | Circle Ø | 0...100000 |
| Q367 | Slot position | 0...3 – 0: Current position not relevant, 1: Centre of left arc, 2: Slot centre, 3: Centre of right arc |
| Q216 | Center X | -100000...100000 |
| Q217 | Center Y | -100000...100000 |
| Q376 | Starting angle | -360...360 |
| Q248 | Angular length | 0...360 |
| Q378 | Angle increment | -360...360 |
| Q377 | Number | 1...99999 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q338 | Finishing infeed | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q366 | Plunging | 0...2 alternatively PREDEF – 0: Vertically, 1: On a helix, 2: Reciprocating |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q439 | Feed reference | 0...3 – 0: Tool center, 1: Cutting edge only when finishing, 2: Cutting edge when finishing and plunging, 3: Always cutting edge |

<a id="zyklus-256"></a>

### 256 RECHTECKZAPFEN

Rectangular stud Q218 × Q219 from a blank size Q424 × Q425: the tool approaches from outside
(approach position Q437) and works inwards in laps.

![Cycle 256](bilder/zyklen/256.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q218 | Length | -100000...100000 |
| Q424 | Blank length | 0...100000 |
| Q219 | Width | -100000...100000 |
| Q425 | Blank width | 0...100000 |
| Q220 | Radius/chamfer | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q224 | Rotation | -360...360 |
| Q367 | Position | 0...4 – 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q370 | Overlap | 0.0001...1.999 |
| Q437 | Approach point | 0...4 – 0: Right of the figure, 1: Lower left corner, 2: Lower right corner, 3: Upper right corner, 4: Upper left corner |
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q369 | Floor allowance | 0...100000 |
| Q338 | Finishing infeed | 0...100000 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |

<a id="zyklus-257"></a>

### 257 KREISZAPFEN

Circular stud with diameter Q223 from the blank diameter Q222.

![Cycle 257](bilder/zyklen/257.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q223 | Finished Ø | 0...100000 |
| Q222 | Blank Ø | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q370 | Overlap | 0.0001...1.999 |
| Q376 | Starting angle | -360...360 |
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q369 | Floor allowance | 0...100000 |
| Q338 | Finishing infeed | 0...100000 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |

<a id="zyklus-258"></a>

### 258 VIELECKZAPFEN

Polygon stud: regular polygon with Q572 corners, related to the inscribed / circumscribed circle
(Q573/Q571), corner radius or chamfer Q220.

![Cycle 258](bilder/zyklen/258.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q573 | Circle reference | 0...1 – 0: Inscribed circle, 1: Circumscribed circle |
| Q571 | Reference Ø | 0...100000 |
| Q222 | Blank Ø | 0...100000 |
| Q572 | Corners | 3...30 |
| Q224 | Rotation | -360...360 |
| Q220 | Radius/chamfer | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q370 | Overlap | 0.0001...1.999 |
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q369 | Floor allowance | 0...100000 |
| Q338 | Finishing infeed | 0...100000 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |

## Face milling

<a id="zyklus-232"></a>

### 232 PLANEN

Face milling of a surface (starting point Q225/Q226, size Q218 × Q219) from Q227 to Q386 in infeeds
Q202, line by line according to strategy Q389. Path overlap Q370, finishing allowance Q369.

![Cycle 232](bilder/zyklen/232.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q389 | Strategy | 0...2 – 0: Back and forth, stepover outside, 1: Back and forth, stepover on the surface, 2: One direction, return at rapid |
| Q225 | Start X | -100000...100000 |
| Q226 | Start Y | -100000...100000 |
| Q227 | Start Z | -100000...100000 |
| Q386 | End Z | -100000...100000 |
| Q218 | Length | -100000...100000 |
| Q219 | Width | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q370 | Max. overlap | 0.0001...1.999 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q357 | Side clearance | 0...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |

<a id="zyklus-233"></a>

### 233 PLANEN MIT WAENDEN

Face milling with milling direction Q350 and limits Q347–Q349: on a limited side the tool does not
move beyond the edge (e.g. at a wall), otherwise it moves past it by the lateral set-up clearance
Q357.

![Cycle 233](bilder/zyklen/233.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q389 | Strategy | 0...4 – 0: Back and forth, stepover outside, 1: Back and forth, stepover on the surface, 2: One direction, return at rapid, 3: One direction, return above the surface, 4: From outside to inside (spiral) |
| Q350 | Milling direction | 1...2 – 1: 1st axis, 2: 2nd axis |
| Q218 | Length | -100000...100000 |
| Q219 | Width | -100000...100000 |
| Q227 | Start Z | -100000...100000 |
| Q386 | End Z | -100000...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q202 | Infeed | 0...100000 |
| Q370 | Max. overlap | 0.0001...1.999 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q357 | Side clearance | 0...100000 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q347 | Limit 1 | -2...2 – 0: No wall, -1: Wall at 1st axis minus, +1: Wall at 1st axis plus, -2: Wall at 2nd axis minus, +2: Wall at 2nd axis plus |
| Q348 | Limit 2 | -2...2 – 0: No wall, -1: 1st axis minus, +1: 1st axis plus, -2: 2nd axis minus, +2: 2nd axis plus |
| Q349 | Limit 3 | -2...2 – 0: No wall, -1: 1st axis minus, +1: 1st axis plus, -2: 2nd axis minus, +2: 2nd axis plus |
| Q220 | Corner radius | 0...100000 |
| Q368 | Side allowance | 0...100000 |
| Q338 | Finishing infeed | 0...100000 |
| Q367 | Surface position | -1...4 – -1: Current position is the centre, 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |

## Patterns

<a id="zyklus-220"></a>

### 220 PUNKTE AUF KREIS

Point pattern on a circle / pitch circle (centre Q216/Q217, diameter Q244, starting / end angle
Q245/Q246, step Q247, number Q241). The last defined machining cycle is called at every point.
Q301 = 1: move to the 2nd set-up clearance between the points.

![Cycle 220](bilder/zyklen/220.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q216 | Center X | -100000...100000 |
| Q217 | Center Y | -100000...100000 |
| Q244 | Circle Ø | 0...100000 |
| Q245 | Starting angle | -360...360 |
| Q246 | End angle | -360...360 |
| Q247 | Angle increment | -360...360 |
| Q241 | Number | 1...99999 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q301 | Intermediate height | 0...1 – 0: Set-up clearance, 1: 2nd set-up clearance |
| Q365 | Intermediate path | 0...1 – 0: On a straight line, 1: On the pitch circle |

<a id="zyklus-221"></a>

### 221 PUNKTE AUF RASTER

Point pattern in lines: starting point Q225/Q226, spacings Q237/Q238, number of columns Q242 and
rows Q243, angle of rotation Q224.

![Cycle 221](bilder/zyklen/221.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q225 | Start X | -100000...100000 |
| Q226 | Start Y | -100000...100000 |
| Q237 | Spacing X | -100000...100000 |
| Q238 | Spacing Y | -100000...100000 |
| Q242 | Columns | 0...99999 |
| Q243 | Rows | 0...99999 |
| Q224 | Rotation | -360...360 |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q301 | Intermediate height | 0...1 – 0: Set-up clearance, 1: 2nd set-up clearance |

## SL contours

<a id="zyklus-14"></a>

### 14 KONTUR

Define contours: list of the subprograms (LBL) that together make up a contour. In SL cycles the
first contour decides whether it is a pocket (direction with RL/RR) or an island; further contours
are added or subtracted depending on their direction.

![Cycle 14](bilder/zyklen/14.svg)

*Implementation:* takes effect immediately

Example:

```
CYCL DEF 14.0 KONTUR
CYCL DEF 14.1 KONTURLABEL 1/2/3
```

<a id="zyklus-20"></a>

### 20 KONTURDATEN

Contour data for the SL cycles 21–24: milling depth Q1, path overlap Q2, allowance for side Q3 and
floor Q4, surface Q5, set-up clearances Q6/Q7, inside radius Q8, direction of rotation Q9.

![Cycle 20](bilder/zyklen/20.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q1 | Milling depth | -100000...100000 |
| Q2 | Overlap | 0.0001...1.9999 |
| Q3 | Side allowance | -100000...100000 |
| Q4 | Floor allowance | -100000...100000 |
| Q5 | Surface | -100000...100000 |
| Q6 | Set-up clearance | -100000...100000 |
| Q7 | Clearance height | -100000...100000 |
| Q8 | Inside radius | 0...100000 |
| Q9 | Direction of rotation | -1...1 – +1: Counterclockwise, -1: Clockwise |

<a id="zyklus-21"></a>

### 21 VORBOHREN

Pilot drilling at the plunging points that 22 uses later.

![Cycle 21](bilder/zyklen/21.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q10 | Infeed | -100000...100000 |
| Q11 | Plunging feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q13 | Clearing tool | 0...1e+06 |

<a id="zyklus-22"></a>

### 22 RAEUMEN

Clearing out the SL contour (pockets minus islands) in offset paths; fine roughing with a smaller
tool via Q18 (coarse roughing tool).

![Cycle 22](bilder/zyklen/22.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q10 | Infeed | -100000...100000 |
| Q11 | Plunging feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q12 | Clearing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q18 | Rough-out tool | 0...99999.9 |
| Q19 | Reciprocating feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q401 | Feed factor % | 0.0001...100 |
| Q404 | Clearing remainder | 0...1 – 0: Lift to set-up clearance, 1: Stay at depth |

<a id="zyklus-23"></a>

### 23 BODEN SCHLICHTEN

Floor finishing: the floor is milled to the final dimension (allowance Q4 removed).

![Cycle 23](bilder/zyklen/23.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q11 | Plunging feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q12 | Clearing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q208 | Retraction feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |

<a id="zyklus-24"></a>

### 24 SEITE SCHLICHTEN

Side finishing: the walls are finished to the final dimension with tool radius compensation.

![Cycle 24](bilder/zyklen/24.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q9 | Direction of rotation | -1...1 – +1: Counterclockwise, -1: Clockwise |
| Q10 | Infeed | -100000...100000 |
| Q11 | Plunging feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q12 | Clearing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q14 | Side allowance | -100000...100000 |
| Q438 | Clearing tool | -1...32767.9 |

<a id="zyklus-25"></a>

### 25 KONTURZUG

Contour train: follow an open or closed contour (depth Q1, infeed Q10). The side comes from the
contour (RL/RR) or from 270; Q15 +1 = climb milling (with RR the contour is run backwards),
−1 = up-cut milling. With 270, approach and departure on an arc, a straight line or
perpendicular.

![Cycle 25](bilder/zyklen/25.svg)

*Implementation:* calculated – radius compensation via LinuxCNC G41.1/G42.1

| Parameter | Meaning | Input |
|---|---|---|
| Q1 | Milling depth | -100000...100000 |
| Q3 | Side allowance | -100000...100000 |
| Q5 | Surface | -100000...100000 |
| Q7 | Clearance height | -100000...100000 |
| Q10 | Infeed | -100000...100000 |
| Q11 | Plunging feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q12 | Clearing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q15 | Milling direction | -1...1 – +1: Climb milling, -1: Conventional milling |
| Q18 | Rough-out tool | 0...99999.9 |
| Q446 | Residual material | 0.001...9.999 |
| Q447 | Connection distance | 0...999.999 |
| Q448 | Path extension | 0...99.999 |

<a id="zyklus-270"></a>

### 270 KONTURZUG AN/AB

Contour train data for 25 and 275: type of approach Q390 (1 arc, 2 tangential straight line,
3 perpendicular), radius compensation Q391 (0 none, 1 RL, 2 RR), radius Q392, angle Q393 and
distance Q394.

![Cycle 270](bilder/zyklen/270.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q390 | Approach/departure | 1...3 – 1: Tangentially on an arc, 2: Tangentially on a straight line, 3: Perpendicular to the contour |
| Q391 | Radius compensation | 0...2 – 0: On the contour (R0), 1: Left (RL), 2: Right (RR) |
| Q392 | Approach radius | 0...100000 |
| Q393 | Arc angle | 0...100000 |
| Q394 | Auxiliary point distance | 0...100000 |

<a id="zyklus-275"></a>

### 275 KONTURNUT TROCHOIDAL

Trochoidal contour slot: a slot of width Q219 along a contour. Without compensation the contour is
the slot centre, with RL/RR one slot wall. Roughing uses advancing full circles (feed per circle
Q436) – small wrap angle, smooth cut; afterwards the walls are finished with Q385 (round slot
ends).

![Cycle 275](bilder/zyklen/275.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q202 | Infeed | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q215 | Scope | 0...2 – 0: Roughing and finishing, 1: Roughing only, 2: Finishing only |
| Q219 | Slot width | 0...100000 |
| Q338 | Finishing infeed | 0...100000 |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q366 | Plunging | 0...2 alternatively PREDEF – 0: Vertically, 1: On a helix, 2: Reciprocating |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q436 | Infeed per revolution | 0...100000 |
| Q439 | Feed reference | 0...3 – 0: Tool center, 1: Cutting edge only when finishing, 2: Cutting edge when finishing and plunging, 3: Always cutting edge |

## Contour pockets

<a id="zyklus-271"></a>

### 271 KT DATEN

Contour pocket data for free contours from cycle 14: surface Q203, depth Q201, allowances Q368/
Q369, clearance height Q260. Q569 = 1: the first contour is the boundary (open pocket).

![Cycle 271](bilder/zyklen/271.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q203 | Surface | -100000...100000 |
| Q201 | Depth | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q260 | Clearance height | -100000...100000 alternatively PREDEF |
| Q578 | Inside corner factor | 0.05...0.99 |
| Q569 | First figure | 0...2 – 0: Pocket, 1: Boundary, 2: Boundary with open side |

<a id="zyklus-272"></a>

### 272 KT RAEUMEN

Contour pocket roughing: the material in the area (figure or contour) is cleared adaptively with a
constant cutting width (at most Q370 × tool radius).

- Closed pocket: helix in the centre of the largest free circle (diameter just below the tool
  diameter, pitch = plunge angle of the tool), then a spiral outwards until it touches the wall.
- Open boundary: plunging next to the blank, no plunging into the material.
- Remaining material (corners, narrow places, around islands): milling paths as growing fronts.
  Every new front lies at most Q370 × R ahead of the area already cleared, so the engagement stays
  limited even in corners and narrow areas – no full-width slot cut.
- Leaving and re-entering tangentially on arcs (radius 0.2 × R, at least 0.5 mm): lift by 0.2 mm
  when leaving, link through cleared area with arc–line–arc, lower back to depth when re-entering.
  Only if no path leads through cleared area, over the set-up clearance – then down to depth on a
  ramp or arc instead of vertically.

![Cycle 272](bilder/zyklen/272.svg)

*Implementation:* calculated – approximation: offset paths instead of a true trochoidal path

| Parameter | Meaning | Input |
|---|---|---|
| Q202 | Infeed | 0...100000 |
| Q370 | Overlap | 0.0001...1.999 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q568 | Plunge factor | 0.1...1 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q438 | Clearing tool | -1...32767.9 |
| Q577 | Approach radius factor | 0.15...0.99 |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q576 | Spindle speed | 0...99999 |
| Q579 | Plunge speed factor | 0.2...1.5 |
| Q575 | Infeed sequence | 0...2 – 0: Top to bottom, 1: Bottom to top, 2: Alternating |

<a id="zyklus-273"></a>

### 273 KT BODEN SCHLICHTEN

Floor finishing: floor to final dimension, the side allowance remains.

![Cycle 273](bilder/zyklen/273.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q370 | Overlap | 0.0001...1.999 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q568 | Plunge factor | 0.1...1 |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q438 | Clearing tool | -1...32767.9 |
| Q595 | Finishing type | 0...1 – 0: Equal path spacing, 1: Constant engagement |
| Q577 | Approach radius factor | 0.15...0.99 |

<a id="zyklus-274"></a>

### 274 KT SEITE SCHLICHTEN

Side finishing: walls to final dimension in infeeds Q338.

![Cycle 274](bilder/zyklen/274.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q338 | Finishing infeed | 0...100000 |
| Q385 | Finishing feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q14 | Side allowance | -100000...100000 |
| Q438 | Clearing tool | -1...32767.9 |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |

<a id="zyklus-277"></a>

### 277 KT FASE

Chamfer: break the edges of the area with a chamfer or centring tool (T-ANGLE); Q353 depth of the
tool tip, Q359 chamfer width.

![Cycle 277](bilder/zyklen/277.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| Q353 | Tip depth | -1000...-0.0001 |
| Q359 | Chamfer width | -1000...1000 |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q253 | Positioning feed | 0...100000 alternatively FMAX, FAUTO, PREDEF |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q438 | Clearing tool | -1...32767.9 |
| Q351 | Milling direction | -1...1 alternatively PREDEF – +1: Climb milling, -1: Conventional milling |
| Q354 | Chamfer angle | 0...89 |

<a id="zyklus-1271"></a>

### 1271 KT RECHTECK

Contour pocket figure rectangle Q218 × Q219, corners Q660/Q220, angle of rotation Q224. Q650:
pocket, island or face. Data for 272–277.

![Cycle 1271](bilder/zyklen/1271.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q650 | Figure type | 0...2 – 0: Pocket, 1: Island, 2: Boundary for face milling |
| Q218 | Length | -100000...100000 |
| Q219 | Width | -100000...100000 |
| Q660 | Corner type | 0...4 – 0: Radius, 1: Chamfer, 2: Undercut in both axes, 3: Undercut in the 1st axis, 4: Undercut in the 2nd axis |
| Q220 | Radius/chamfer | 0...100000 |
| Q367 | Position | 0...4 – 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |
| Q224 | Rotation | -360...360 |
| Q203 | Surface | -100000...100000 |
| Q201 | Depth | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q260 | Clearance height | -100000...100000 alternatively PREDEF |
| Q578 | Inside corner factor | 0.05...0.99 |

<a id="zyklus-1272"></a>

### 1272 KT KREIS

Contour pocket figure circle, diameter Q223.

![Cycle 1272](bilder/zyklen/1272.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q650 | Figure type | 0...2 – 0: Pocket, 1: Island, 2: Boundary for face milling |
| Q223 | Diameter | 0...100000 |
| Q367 | Position | 0...4 – 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |
| Q203 | Surface | -100000...100000 |
| Q201 | Depth | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q260 | Clearance height | -100000...100000 alternatively PREDEF |
| Q578 | Inside corner factor | 0.05...0.99 |

<a id="zyklus-1273"></a>

### 1273 KT NUT/STEG

Contour pocket figure slot or ridge (width Q219, length Q218).

![Cycle 1273](bilder/zyklen/1273.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q650 | Figure type | 0...2 – 0: Pocket, 1: Island, 2: Boundary for face milling |
| Q219 | Width | -100000...100000 |
| Q218 | Length | -100000...100000 |
| Q367 | Position | 0...4 – 0: Tool is at the center of the figure, 1: Tool is at the lower left corner, 2: Tool is at the lower right corner, 3: Tool is at the upper right corner, 4: Tool is at the upper left corner |
| Q224 | Rotation | -360...360 |
| Q203 | Surface | -100000...100000 |
| Q201 | Depth | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q260 | Clearance height | -100000...100000 alternatively PREDEF |
| Q578 | Inside corner factor | 0.05...0.99 |

<a id="zyklus-1278"></a>

### 1278 KT VIELECK

Contour pocket figure polygon with Q572 corners.

![Cycle 1278](bilder/zyklen/1278.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q650 | Figure type | 0...2 – 0: Pocket, 1: Island, 2: Boundary for face milling |
| Q573 | Circle reference | 0...1 – 0: Inscribed circle, 1: Circumscribed circle |
| Q571 | Reference Ø | 0...100000 |
| Q572 | Corners | 3...30 |
| Q660 | Corner type | 0...4 – 0: Radius, 1: Chamfer, 2: Undercut in both axes, 3: Undercut in the 1st axis, 4: Undercut in the 2nd axis |
| Q220 | Radius/chamfer | 0...100000 |
| Q224 | Rotation | -360...360 |
| Q203 | Surface | -100000...100000 |
| Q201 | Depth | -100000...100000 |
| Q368 | Side allowance | 0...100000 |
| Q369 | Floor allowance | 0...100000 |
| Q260 | Clearance height | -100000...100000 alternatively PREDEF |
| Q578 | Inside corner factor | 0.05...0.99 |

<a id="zyklus-1281"></a>

### 1281 KT BEGRENZUNG RECHTECK

Rectangular boundary Q651 × Q652 around a figure, e.g. for islands or faces. The boundary acts as
the edge of the machining area; position via Q654–Q656. Where the blank (`BLK FORM`) extends beyond
the boundary, it is a wall and the tool stays inside. Only where the boundary lies on or outside the
blank edge does the tool run past it for face milling.

![Cycle 1281](bilder/zyklen/1281.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q651 | Length | 0.001...10000 |
| Q652 | Width | 0.001...10000 |
| Q654 | Center reference | 0...1 – 0: To the position at call, 1: To the center of the figure |
| Q655 | Offset X | -999.999...999.999 |
| Q656 | Offset Y | -999.999...999.999 |

<a id="zyklus-1282"></a>

### 1282 KT BEGRENZUNG KREIS

Circular boundary Q653. Wall and overrun as for 1281.

![Cycle 1282](bilder/zyklen/1282.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q653 | Diameter | 0.001...10000 |
| Q654 | Center reference | 0...1 – 0: To the position at call, 1: To the center of the figure |
| Q655 | Offset X | -999.999...999.999 |
| Q656 | Offset Y | -999.999...999.999 |

## Coordinate transformation

<a id="zyklus-8"></a>

### 8 SPIEGELN

Mirroring about the given axes (reference: active datum). Arcs, radius compensation and cycle
paths are converted as well.

![Cycle 8](bilder/zyklen/8.svg)

*Implementation:* takes effect immediately – calculated in the translator, LinuxCNC cannot mirror

Example:

```
CYCL DEF 8.0 SPIEGELUNG
CYCL DEF 8.1 X Y
```

<a id="zyklus-10"></a>

### 10 DREHUNG

Rotation of the working plane about Z.

![Cycle 10](bilder/zyklen/10.svg)

*Implementation:* takes effect immediately – LinuxCNC `G10 L2 P0 R`

<a id="zyklus-11"></a>

### 11 MASSFAKTOR

Scaling factor for all axes (about the centre CC).

![Cycle 11](bilder/zyklen/11.svg)

*Implementation:* takes effect immediately – calculated in the translator

<a id="zyklus-26"></a>

### 26 MASSFAKTOR ACHSWEISE

Axis-specific scaling factor with its own centre.

![Cycle 26](bilder/zyklen/26.svg)

*Implementation:* takes effect immediately – calculated in the translator

<a id="zyklus-247"></a>

### 247 BEZUGSPUNKT

Activate a datum from the datum table: Q339 = row number 0…8 (G54…G59.3).

![Cycle 247](bilder/zyklen/247.svg)

*Implementation:* takes effect immediately

| Parameter | Meaning | Input |
|---|---|---|
| Q339 | Datum | 0...8 |

## Special cycles

<a id="zyklus-9"></a>

### 9 VERWEILZEIT

Dwell time in seconds.

![Cycle 9](bilder/zyklen/9.svg)

*Implementation:* takes effect immediately – G4

<a id="zyklus-12"></a>

### 12 PGM CALL

Define a program as a cycle that is called with CYCL CALL / M99.

*Implementation:* takes effect immediately – o<name> call

<a id="zyklus-13"></a>

### 13 ORIENTIERUNG

Orient the spindle to an angle.

![Cycle 13](bilder/zyklen/13.svg)

*Implementation:* takes effect immediately – M19 R

<a id="zyklus-32"></a>

### 32 TOLERANZ

Path tolerance for fast contour machining.

![Cycle 32](bilder/zyklen/32.svg)

*Implementation:* takes effect immediately – G64 P

<a id="zyklus-225"></a>

### 225 GRAVIEREN

Engraving: text from `QS500="…"` in our own single-stroke font (A–Z, 0–9, ÄÖÜß, Ø, °, % and
punctuation; lower-case letters are engraved in upper case). Straight (reference point Q367, angle
of rotation Q374) or on / inside an arc (Q516, radius Q517). Q513 character height, Q514 character
spacing, Q574 maximum text length (the font is scaled down), depth Q201 in infeeds Q202.

![Cycle 225](bilder/zyklen/225.svg)

*Implementation:* calculated

| Parameter | Meaning | Input |
|---|---|---|
| QS500 | Text | up to 255 characters |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q202 | Max. infeed | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q367 | Text position | 0...9 – 0: Bottom left (same as 1), 1: Bottom left, 2: Bottom centre, 3: Bottom right, 4: Top right, 5: Top centre, 6: Top left, 7: Centre left, 8: Text centre, 9: Centre right |
| Q374 | Rotation | -360...360 |
| Q513 | Character height | 0...100000 |
| Q514 | Character spacing | 0...10 |
| Q515 | Font | 0...0 |
| Q516 | Text layout | 0...2 – 0: On a straight line, 1: On an arc (outside), 2: On an arc (inside) |
| Q517 | Text radius | 0...100000 |
| Q574 | Max. text length | 0...100000 |

Example:

```
CYCL DEF 225 GRAVIEREN ~
  QS500="PART 4711" ;Text ~
  Q513=+8 ;Character height ~
  Q516=+0 ;Text layout ~
  Q201=-0.3 ;Depth ~
  ...
L X+50 Y+20 R0 FMAX M99
```

<a id="zyklus-2028"></a>

### 2028 GRUNDSTELLUNG

LCNC-Cyclo's own cycle (not a Heidenhain number): like LinuxCNC `G28`/`G30` it moves to the stored
position in machine coordinates – **always Z first**, then, depending on Q597, X/Y and the rotary
axes, without an intermediate point. Q596: 0 = home position (`G28`, position #5161…), 1 = 2nd position
(`G30`, #5181…, e.g. change or park position). The positions are set in LinuxCNC with `G28.1`/`G30.1`
or in the parameter file; without an entry it is the machine zero (reference). Typically at the start
and end of the program – the simulation then starts at the right place instead of at the workpiece
datum.

![Cycle 2028](bilder/zyklen/2028.svg)

*Implementation:* takes effect immediately – `G91 G28 Z0`, `G28 X0 Y0`, `G90`

| Parameter | Meaning | Input |
|---|---|---|
| Q596 | Position | 0...1 – 0: Home position (G28, reference point), 1: 2nd position (G30, e.g. change position) |
| Q597 | Axes | 0...2 – 0: Z only (tool axis), 1: First Z, then X and Y, 2: First Z, then X, Y and rotary axes |

Example:

```
CYCL DEF 2028 GRUNDSTELLUNG ~
  Q596=+0 ;Position ~
  Q597=+1 ;Achsen
```

<a id="zyklus-2225"></a>

### 2225 BESCHRIFTEN

LCNC-Cyclo's own cycle (not a Heidenhain number, based on 225): engraves like 225 and helps with
labelling parts. Placeholders in the text: `{N}` or `{N:4}` (four digits with leading zeros) is a
counter for serial numbers, `{JJJJ}` `{JJ}` `{MM}` `{TT}` `{KW}` `{hh}` `{mm}` date, calendar week and
time, also combined like `{JJMMTT}` or `{TT.MM.JJ}` (English spellings `YYYY`, `YY`, `DD`, `WW` work
too). If the week is in the same field as the year (`{JJJJ-KW}`, `{JJKW}`), the year is the ISO 8601
week year (1 Jan 2027 = `2026-53`). With a fixed width (`{N:4}`) the cycle stops with an error when the
number gets one digit longer (10000). The counter starts at Q600 and advances by Q601 **only after the label has completely run on
the machine** – not on abort, program test or simulation. The value is kept per program and survives
a restart; it is saved right after every completed label. A new start value in Q600 restarts the
counter. If the counter file comes from another computer (copied along), the cycle is blocked until Q600
is set again – a gap is better than a duplicate number. Counting only happens when the program runs from
the LCNC-Cyclo GUI. If the cycle is called several times
(several parts), each label gets the next number. If the text does not fit into Q574, the cycle
stops with an error (Q602 = 0) or scales the font down with a warning (Q602 = 1). Q603 = 1 engraves
the test text "8888" once to check height, spacing and legibility. The form shows the finished text
with width and height before the cycle runs.

![Cycle 2225](bilder/zyklen/2225.svg)

*Implementation:* calculated – counter via `(MSG,CYCLO-ZAEHLER …)` after the call

| Parameter | Meaning | Input |
|---|---|---|
| QS500 | Text | up to 255 characters |
| Q200 | Set-up clearance | 0...100000 alternatively PREDEF |
| Q201 | Depth | -100000...100000 |
| Q202 | Max. infeed | 0...100000 |
| Q203 | Surface | -100000...100000 |
| Q204 | 2nd set-up clearance | 0...100000 alternatively PREDEF |
| Q206 | Plunging feed | 0...100000 alternatively FAUTO, FU |
| Q207 | Milling feed | 0...100000 alternatively FAUTO, FU, FZ |
| Q367 | Text position | 0...9 – 0: Bottom left (same as 1), 1: Bottom left, 2: Bottom centre, 3: Bottom right, 4: Top right, 5: Top centre, 6: Top left, 7: Centre left, 8: Text centre, 9: Centre right |
| Q374 | Rotation | -360...360 |
| Q513 | Character height | 0...100000 |
| Q514 | Character spacing | 0...10 |
| Q515 | Font | 0...0 |
| Q516 | Text layout | 0...2 – 0: On a straight line, 1: On an arc (outside), 2: On an arc (inside) |
| Q517 | Text radius | 0...100000 |
| Q574 | Max. text length | 0...100000 |
| Q602 | Text too long | 0...1 – 0: Error, do not engrave, 1: Shrink text, warning |
| Q600 | Counter start value | 0...999999 |
| Q601 | Counter step | 1...9999 |
| Q603 | Test text | 0...1 – 0: No, engrave text, 1: Yes, test text 8888 |

Example:

```
CYCL DEF 2225 BESCHRIFTEN ~
  QS500="SN {N:4} {YYMMDD}" ;Text ~
  Q513=+5 ;Character height ~
  Q574=+60 ;Max. text length ~
  Q602=+0 ;Text too long ~
  Q600=+1 ;Counter start value ~
  Q601=+1 ;Counter step ~
  Q603=+0 ;Test text ~
  ...
L X+50 Y+20 R0 FMAX M99
```
