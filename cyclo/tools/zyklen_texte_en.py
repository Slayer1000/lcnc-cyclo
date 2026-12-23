"""English short descriptions of the implemented cycles for the help (doc/help/en/07_zyklen.md).

Counterpart of ``zyklen_texte.py``; chapters and their order are taken from there, so both
languages stay in step. Our own wording – no text from manufacturer manuals.
"""

from zyklen_texte import CHAPTER_ORDER, TEXTS as _DE

CHAPTER_NAMES = {
    "Bohren": "Drilling", "Gewinde": "Threads", "Taschen, Zapfen, Nuten": "Pockets, studs, slots",
    "Planfräsen": "Face milling", "Muster": "Patterns", "SL-Konturen": "SL contours",
    "Konturtaschen": "Contour pockets", "Koordinatenumrechnung": "Coordinate transformation",
    "Sonderzyklen": "Special cycles",
}

HEAD = ["# Cycles", "",
        "All cycles that LCNC-Cyclo translates into LinuxCNC G-code. The descriptions and pictures are "
        "our own texts and drawings; parameter names, prompts and input ranges are our own wording as well. "
        "In the form (Programming) every field shows the same picture with the dimension being edited "
        "highlighted in orange.", "",
        "Implementation: **G-code subroutine** = LinuxCNC calculates at run time; **calculated** = the path is "
        "generated during translation and embedded relative to the call position; **takes effect immediately** = "
        "coordinate transformation or data for later cycles (DEF-active).", ""]

KINDS = {"ngc": "G-code subroutine", "python": "calculated", "def": "takes effect immediately"}

_EN = {
    # ---------------------------------------------------------------- Drilling
    200: dict(text="""
Simple drilling with chip breaking by infeed: the tool moves at rapid traverse to the set-up
clearance Q200 above the surface Q203, drills deeper by Q202 at a time with Q206, retracts to the
set-up clearance in between to clear chips and finishes at the depth Q201. With Q395 = 1 the depth
refers to the full tool diameter (the drill point is taken into account from T-ANGLE). At the end
the tool retracts to the 2nd set-up clearance Q204.""",
              hinweis="as LinuxCNC subroutine `cyclo_cycl200.ngc`, Q parameters at run time",
              beispiel="""CYCL DEF 200 BOHREN ~
  Q200=+2 ;Set-up clearance ~
  Q201=-15 ;Depth ~
  Q206=+150 ;Plunging feed ~
  Q202=+5 ;Infeed ~
  Q210=+0 ;Dwell at top ~
  Q203=+0 ;Surface ~
  Q204=+50 ;2nd set-up clearance ~
  Q211=+0 ;Dwell at bottom ~
  Q395=+0 ;Depth reference
L X+30 Y+20 R0 FMAX M99"""),
    201: dict(text="""
Reaming: in one pass with Q206 to the depth Q201, dwell Q211 at the bottom, retract with the feed
rate Q208 (0 = with Q206)."""),
    202: dict(text="""
Boring: drill to depth, dwell, stop the spindle oriented (M19, angle Q336), move the cutting edge
away from the wall by Q214 and only then pull out – no retraction mark."""),
    203: dict(text="""
Universal drilling: infeed Q202 that becomes smaller by Q212 after every step (not below Q205).
Q213 sets how often the tool retracts only briefly for chip breaking (Q256) instead of fully.
Dwell times at top and bottom, retraction feed Q208."""),
    204: dict(text="""
Back counterboring with a counterbore tool that fits through the hole: orient the spindle (Q336),
offset the tool by the clearance Q251 in direction Q214, move down through the hole, back to the
centre, counterbore from below with M3 to the depth Q249, dwell Q255, then leave again oriented
and offset. Q250 material thickness, Q252 cutting edge height."""),
    205: dict(text="""
Universal pecking: like 203 with an advanced stop distance Q258/Q259 (after chip clearing, rapid
traverse to just above the last hole bottom), chip breaking every Q257 and a deeper starting point
Q379 for pre-drilled holes."""),
    208: dict(text="""
Bore milling: a hole with the diameter Q335 is milled along a helix, pitch per revolution Q334.
With a pre-drilled diameter Q342 the path starts larger. Q351 selects climb or up-cut milling."""),
    240: dict(text="""
Centring: either to the diameter Q344 (Q343 = 1, depth from the point angle T-ANGLE of the tool)
or to the depth Q201 (Q343 = 0). Dwell Q211."""),
    241: dict(text="""
Single-lip deep-hole drilling: with Q253 to the deepened starting point Q379 (pilot hole), switch
on the spindle there in direction Q426 at the speed Q428 (moving in and out with Q427), coolant via
the M functions Q429/Q430, drill with Q206, at the end dwell and retract with Q208. Optional infeed
Q202 with decrement Q212 down to Q205."""),
    # ---------------------------------------------------------------- Threads
    206: dict(text="""
Tapping with a floating tap holder: feed rate = speed × pitch (Q206), dwell Q211 at the bottom, the
direction of rotation is reversed for retracting."""),
    207: dict(text="""
Rigid tapping (spindle synchronised): LinuxCNC `G33.1` with the pitch Q239 (sign = right-hand /
left-hand thread). Needs a spindle encoder on the real machine.""", hinweis="G33.1"),
    209: dict(text="""
Like 207 with chip breaking: thread in steps of Q257, after every step retract by Q256 or reverse
the spindle. As `G33.1` always returns to its starting point, every step starts at the set-up
clearance.""", hinweis="G33.1, steps from the set-up clearance"),
    262: dict(text="""
Thread milling in a pre-drilled hole (nominal diameter Q335, pitch Q239): approach tangentially,
helix(es) over the thread depth Q201, Q355 threads per revolution offset. Q351 climb / up-cut
milling."""),
    263: dict(text="""
Thread milling with countersinking: first the countersink on the face (Q358/Q359), then the thread
like 262. The thread mill countersinks with its face."""),
    264: dict(text="""
Thread drilling/milling: drill (infeed Q202, chip breaking Q257/Q256), countersink on the face,
then mill the thread – all with one tool."""),
    265: dict(text="""
Helical thread drilling/milling: into solid material along a helix with the thread pitch, face
countersinking before or after the thread (Q360)."""),
    267: dict(text="""
Outside thread milling on a stud: face countersinking (optional), then the thread from outside
around the nominal diameter Q335."""),
    # ---------------------------------------------------------------- Pockets
    251: dict(text="""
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
and departure arcs. 253 uses the same path (helix at the slot end), 252 its own (see there)."""),
    252: dict(text="""
Circular pocket with diameter Q223, otherwise like 251.

Roughing path: the helix lies next to the centre and ends tangentially in the pocket centre. From
there a spiral of semicircles runs outwards whose centres lie alternately in the pocket centre and
offset by half the stepover. So there are no transitions between the paths. On the outside a full
circle on the wall path completes the pocket, then the tool leaves inwards on an arc and lifts
off at the same time."""),
    253: dict(text="""
Straight slot with length Q218 and width Q219, rotated by Q374. Reciprocating or helical plunging
inside the slot, finishing of the walls.

Roughing path: the helix sits at the end of the slot centre line and ends tangentially in a thin
loop around the centre line. From there an S-arc leads onto the wall path; afterwards the tool
leaves inwards on an arc and lifts off at the same time."""),
    254: dict(text="""
Circular slot on a pitch circle (centre Q216/Q217, pitch circle diameter Q375, starting angle Q376,
angular length Q248), width Q219. Several slots with angle step Q378 and number Q377."""),
    256: dict(text="""
Rectangular stud Q218 × Q219 from a blank size Q424 × Q425: the tool approaches from outside
(approach position Q437) and works inwards in laps."""),
    257: dict(text="""
Circular stud with diameter Q223 from the blank diameter Q222."""),
    258: dict(text="""
Polygon stud: regular polygon with Q572 corners, related to the inscribed / circumscribed circle
(Q573/Q571), corner radius or chamfer Q220."""),
    # ---------------------------------------------------------------- Face milling
    232: dict(text="""
Face milling of a surface (starting point Q225/Q226, size Q218 × Q219) from Q227 to Q386 in infeeds
Q202, line by line according to strategy Q389. Path overlap Q370, finishing allowance Q369."""),
    233: dict(text="""
Face milling with milling direction Q350 and limits Q347–Q349: on a limited side the tool does not
move beyond the edge (e.g. at a wall), otherwise it moves past it by the lateral set-up clearance
Q357."""),
    # ---------------------------------------------------------------- Patterns
    220: dict(text="""
Point pattern on a circle / pitch circle (centre Q216/Q217, diameter Q244, starting / end angle
Q245/Q246, step Q247, number Q241). The last defined machining cycle is called at every point.
Q301 = 1: move to the 2nd set-up clearance between the points."""),
    221: dict(text="""
Point pattern in lines: starting point Q225/Q226, spacings Q237/Q238, number of columns Q242 and
rows Q243, angle of rotation Q224."""),
    # ---------------------------------------------------------------- SL
    14: dict(text="""
Define contours: list of the subprograms (LBL) that together make up a contour. In SL cycles the
first contour decides whether it is a pocket (direction with RL/RR) or an island; further contours
are added or subtracted depending on their direction.""",
             beispiel="""CYCL DEF 14.0 KONTUR
CYCL DEF 14.1 KONTURLABEL 1/2/3"""),
    20: dict(text="""
Contour data for the SL cycles 21–24: milling depth Q1, path overlap Q2, allowance for side Q3 and
floor Q4, surface Q5, set-up clearances Q6/Q7, inside radius Q8, direction of rotation Q9."""),
    21: dict(text="""
Pilot drilling at the plunging points that 22 uses later."""),
    22: dict(text="""
Clearing out the SL contour (pockets minus islands) in offset paths; fine roughing with a smaller
tool via Q18 (coarse roughing tool)."""),
    23: dict(text="""
Floor finishing: the floor is milled to the final dimension (allowance Q4 removed)."""),
    24: dict(text="""
Side finishing: the walls are finished to the final dimension with tool radius compensation."""),
    25: dict(text="""
Contour train: follow an open or closed contour (depth Q1, infeed Q10). The side comes from the
contour (RL/RR) or from 270; Q15 +1 = climb milling (with RR the contour is run backwards),
−1 = up-cut milling. With 270, approach and departure on an arc, a straight line or
perpendicular.""", hinweis="radius compensation via LinuxCNC G41.1/G42.1"),
    270: dict(text="""
Contour train data for 25 and 275: type of approach Q390 (1 arc, 2 tangential straight line,
3 perpendicular), radius compensation Q391 (0 none, 1 RL, 2 RR), radius Q392, angle Q393 and
distance Q394."""),
    275: dict(text="""
Trochoidal contour slot: a slot of width Q219 along a contour. Without compensation the contour is
the slot centre, with RL/RR one slot wall. Roughing uses advancing full circles (feed per circle
Q436) – small wrap angle, smooth cut; afterwards the walls are finished with Q385 (round slot
ends)."""),
    # ---------------------------------------------------------------- Contour pockets
    271: dict(text="""
Contour pocket data for free contours from cycle 14: surface Q203, depth Q201, allowances Q368/
Q369, clearance height Q260. Q569 = 1: the first contour is the boundary (open pocket)."""),
    272: dict(text="""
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
  ramp or arc instead of vertically.""",
              hinweis="approximation: offset paths instead of a true trochoidal path"),
    273: dict(text="""
Floor finishing: floor to final dimension, the side allowance remains."""),
    274: dict(text="""
Side finishing: walls to final dimension in infeeds Q338."""),
    277: dict(text="""
Chamfer: break the edges of the area with a chamfer or centring tool (T-ANGLE); Q353 depth of the
tool tip, Q359 chamfer width."""),
    1271: dict(text="""
Contour pocket figure rectangle Q218 × Q219, corners Q660/Q220, angle of rotation Q224. Q650:
pocket, island or face. Data for 272–277."""),
    1272: dict(text="Contour pocket figure circle, diameter Q223."),
    1273: dict(text="Contour pocket figure slot or ridge (width Q219, length Q218)."),
    1278: dict(text="Contour pocket figure polygon with Q572 corners."),
    1281: dict(text="""
Rectangular boundary Q651 × Q652 around a figure, e.g. for islands or faces. The boundary acts as
the edge of the machining area; position via Q654–Q656. Where the blank (`BLK FORM`) extends beyond
the boundary, it is a wall and the tool stays inside. Only where the boundary lies on or outside the
blank edge does the tool run past it for face milling."""),
    1282: dict(text="Circular boundary Q653. Wall and overrun as for 1281."),
    # ---------------------------------------------------------------- Coordinate transformation
    8: dict(text="""
Mirroring about the given axes (reference: active datum). Arcs, radius compensation and cycle
paths are converted as well.""", hinweis="calculated in the translator, LinuxCNC cannot mirror",
            beispiel="CYCL DEF 8.0 SPIEGELUNG\nCYCL DEF 8.1 X Y"),
    10: dict(text="Rotation of the working plane about Z.", hinweis="LinuxCNC `G10 L2 P0 R`"),
    11: dict(text="Scaling factor for all axes (about the centre CC).", hinweis="calculated in the translator"),
    26: dict(text="Axis-specific scaling factor with its own centre.", hinweis="calculated in the translator"),
    247: dict(text="""
Activate a datum from the datum table: Q339 = row number 0…8 (G54…G59.3)."""),
    # ---------------------------------------------------------------- Special
    2028: dict(text="""
LCNC-Cyclo's own cycle (not a Heidenhain number): like LinuxCNC `G28`/`G30` it moves to the stored
position in machine coordinates – **always Z first**, then, depending on Q597, X/Y and the rotary
axes, without an intermediate point. Q596: 0 = home position (`G28`, position #5161…), 1 = 2nd position
(`G30`, #5181…, e.g. change or park position). The positions are set in LinuxCNC with `G28.1`/`G30.1`
or in the parameter file; without an entry it is the machine zero (reference). Typically at the start
and end of the program – the simulation then starts at the right place instead of at the workpiece
datum.""", hinweis="`G91 G28 Z0`, `G28 X0 Y0`, `G90`",
               beispiel="""CYCL DEF 2028 GRUNDSTELLUNG ~
  Q596=+0 ;Position ~
  Q597=+1 ;Achsen"""),
    9: dict(text="Dwell time in seconds.", hinweis="G4"),
    12: dict(text="Define a program as a cycle that is called with CYCL CALL / M99.", hinweis="o<name> call"),
    13: dict(text="Orient the spindle to an angle.", hinweis="M19 R"),
    32: dict(text="Path tolerance for fast contour machining.", hinweis="G64 P"),
    225: dict(text="""
Engraving: text from `QS500="…"` in our own single-stroke font (A–Z, 0–9, ÄÖÜß, Ø, °, % and
punctuation; lower-case letters are engraved in upper case). Straight (reference point Q367, angle
of rotation Q374) or on / inside an arc (Q516, radius Q517). Q513 character height, Q514 character
spacing, Q574 maximum text length (the font is scaled down), depth Q201 in infeeds Q202.""",
              beispiel="""CYCL DEF 225 GRAVIEREN ~
  QS500="PART 4711" ;Text ~
  Q513=+8 ;Character height ~
  Q516=+0 ;Text layout ~
  Q201=-0.3 ;Depth ~
  ...
L X+50 Y+20 R0 FMAX M99"""),
    2225: dict(text="""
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
with width and height before the cycle runs.""",
               hinweis="counter via `(MSG,CYCLO-ZAEHLER …)` after the call",
               beispiel="""CYCL DEF 2225 BESCHRIFTEN ~
  QS500="SN {N:4} {YYMMDD}" ;Text ~
  Q513=+5 ;Character height ~
  Q574=+60 ;Max. text length ~
  Q602=+0 ;Text too long ~
  Q600=+1 ;Counter start value ~
  Q601=+1 ;Counter step ~
  Q603=+0 ;Test text ~
  ...
L X+50 Y+20 R0 FMAX M99"""),
}

# Kapitel aus der deutschen Liste; fehlt ein englischer Text, bleibt das Feld leer
TEXTS = {n: dict(kapitel=_DE[n]["kapitel"], **_EN.get(n, {})) for n in _DE}
TEXTS.update({n: v for n, v in _EN.items() if n not in _DE})

_missing = sorted(set(_DE) - set(_EN))
assert not _missing, f"englische Zyklentexte fehlen: {_missing}"
