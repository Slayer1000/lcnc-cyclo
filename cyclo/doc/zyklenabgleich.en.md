# Matching the cycles against CAM output

[Deutsch](zyklenabgleich.md) · **English**

Goal: put every machining cycle once against the output of a CAM system (Fusion post processor
for LinuxCNC) and align the path strategy wherever the CAM path is gentler or cleaner.
The meaning of the parameters (Q parameters) stays unchanged.

## Procedure per cycle

1. Create a small test program with the cycle in dialog (blank 100 × 100 × 20, datum
   bottom left on the top surface, tool D10, ANGLE 3°). Save the translated G-code output.
2. Program the same geometry in Fusion (matching strategy, same tool, same
   depth, infeed, stepover), output it with the LinuxCNC post.
3. Give both files to the chat together with the prompt below.

## Prompt template

```text
Cycle comparison cycle <NO> <NAME> (repo lcnc-cyclo, rules: cyclo/doc/zyklenabgleich.md).
Attached: <NO>Cyclo.ngc (dialog + translated G-code), <NO>fusion.ngc (Fusion post).
Fusion strategy: <e.g. 2D pocket / 2D contour / drilling>, tool <D, type>, particulars: <…>.

Please:
1. Simulate both files with our tracer and show the paths side by side as a picture.
2. Table Fusion vs. Cyclo on these points:
   - Approach/plunging (height, helix/ramp/vertical, angle, diameter)
   - Stepover and step-down, number of passes/levels
   - Corners (radii of the paths, sharp changes of direction)
   - Transitions between passes and levels (tangential, lift-off, return path)
   - Finishing (approach/departure, clearing), departure at the end
   - Idle moves, duplicate blocks, feed rates
   - Collision/dimensional accuracy (wall, floor, islands)
3. Assess what we take over (the meaning of the Q parameters stays) and what deliberately stays different.
4. Implement in cyclo/dialog/cyclegen.py (use the shared path helpers in pathgeom.py), add tests in
   tests/test_cycles.py (dimensions, changes of direction, pitch, no wall violation),
   adapt the help 07_zyklen.md (German and English), run all tests, commit and push.
5. Update the status table in cyclo/doc/zyklenabgleich.md and zyklenabgleich.en.md.
```

## Status

| Cycle | Topic | Status |
|---|---|---|
| 251 | Rectangular pocket | aligned: rounded ring corners, S transitions with moving start, helix from 1 mm above the surface, tangential departure/finishing |
| 252 | Circular pocket | aligned: semicircle spiral without transitions, helix beside the centre ends tangentially in the start of the spiral, full circle at the wall, tangential departure |
| 253 | Slot | aligned: helix at the slot end ends tangentially in a thin inner loop, S transition to the wall path; reciprocating plunge (Q366=2) still open |
| 254 | Circular slot | open |
| 256 | Rectangular boss | open |
| 257 | Circular boss | open |
| 258 | Polygon boss | open |
| 200–209, 240, 241 | Drilling, reaming, deep drilling, tapping | open |
| 262–267 | Thread milling | open |
| 220, 221 | Point patterns | open (positioning only) |
| 232, 233 | Face milling | open |
| 272 | Contour pocket roughing | newly developed: adaptive roughing (helix, spiral, growing fronts, open boundary from outside); compared against Fusion 2D adaptive 80 × 80 R18 and a free contour |
| 14, 20–25, 270, 271, 273, 274, 277, 1271 ff. | other contour pockets, contour train | open |
| 275 | Trochoidal slot | open |
