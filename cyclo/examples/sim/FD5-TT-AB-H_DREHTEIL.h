0 BEGIN PGM FD5-TT-AB-H_DREHTEIL MM
1 * - Beispielteil für die Simulation FD5-TT-AB-H: Drehteil auf dem Drehtisch B (Achse senkrecht)
2 * - Nullpunkt: Rundtisch-Mitte oben, Rohteil auf 80 mm Spannturm; Y zeigt nach oben (Drehachse), Z zur Spindel
3 * - Der Drehmeißel steht waagerecht in der Spindel: der Radius wird in Z programmiert (X 0)
4 BLK FORM CYLINDER Y R40 L60 DIST+140
5 * - Plandrehen 1 mm
6 TOOL CALL 1 Z S300
7 L Z+150 R0 FMAX
8 L X+0 Y+139 FMAX
9 L Z+45 FMAX
10 L Z-0.5 F150
11 L Y+142 FMAX
12 * - Außendurchmesser Ø 76 bis Y+95
13 L Z+39 Y+142 FMAX
14 L Y+95 F200
15 L Z+45 F200
16 L Y+142 FMAX
17 L Z+38 Y+142 FMAX
18 L Y+95 F200
19 L Z+45 F200
20 L Y+142 FMAX
21 * - Absatz Ø 60 bis Y+125 mit Fase 2 x 45°
22 L Z+36 Y+142 FMAX
23 L Y+125 F200
24 L Z+45 F200
25 L Y+142 FMAX
26 L Z+34 Y+142 FMAX
27 L Y+125 F200
28 L Z+45 F200
29 L Y+142 FMAX
30 L Z+32 Y+142 FMAX
31 L Y+125 F200
32 L Z+45 F200
33 L Y+142 FMAX
34 L Z+26 Y+141 FMAX
35 L Z+30 Y+137 F100
36 L Y+125 F150
37 L Z+45 F200
38 L Z+150 FMAX
39 * - Schlüsselfläche am Absatz (Drehtisch steht), Gegenseite mit B 180°
40 TOOL CALL 2 Z S4000 F600
41 L A+0 B+0 FMAX M3
42 L X-40 Y+130 FMAX
43 L Z+25 FMAX
44 L X+40 F600
45 L Z+60 FMAX
46 L X-40 Y+135 FMAX
47 L Z+25 FMAX
48 L X+40 F600
49 L Z+60 FMAX
50 * - B 180°: Gegenseite (im Abtragsbild ist nur die Seite zur Spindel zu sehen)
51 L B+180 FMAX
52 L X-40 Y+130 FMAX
53 L Z+25 FMAX
54 L X+40 F600
55 L Z+60 FMAX
56 L X-40 Y+135 FMAX
57 L Z+25 FMAX
58 L X+40 F600
59 L Z+60 FMAX
60 L B+0 FMAX
61 * - Radiale Bohrung Ø 6 in den Ø 76, 18 tief
62 TOOL CALL 5 Z S2500 F250
63 L X+0 Y+110 FMAX M3
64 L Z+42 FMAX
65 L Z+20 F250
66 L Z+150 FMAX M30
67 END PGM FD5-TT-AB-H_DREHTEIL MM
