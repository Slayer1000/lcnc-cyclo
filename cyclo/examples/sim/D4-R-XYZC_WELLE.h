0 BEGIN PGM D4-R-XYZC_WELLE MM
1 * - Beispielteil für die Drehmaschinen-Simulation D4-R-XYZC: Welle mit Absatz
2 * - Nullpunkt: Drehmitte an der Planseite, Rohteil Ø 50 x 91 im Futter (Backen bis Z-70)
3 * - X ist der Radius (G8); das Werkzeug kommt von oben (+X)
4 BLK FORM CYLINDER Z R25 L91 DIST+1
5 * - Plandrehen auf Z 0
6 TOOL CALL 1 Z S1500
7 L X+30 Y+0 Z+5 R0 FMAX M3
8 L Z+0 FMAX
9 L X-0.5 F100
10 L Z+2 FMAX
11 * - Außendurchmesser Ø 44 bis Z-60
12 L X+24 Z+2 FMAX
13 L Z-60 F200
14 L X+30 F200
15 L Z+2 FMAX
16 L X+23 Z+2 FMAX
17 L Z-60 F200
18 L X+30 F200
19 L Z+2 FMAX
20 L X+22.2 Z+2 FMAX
21 L Z-60 F200
22 L X+30 F200
23 L Z+2 FMAX
24 * - Zapfen Ø 30 bis Z-25
25 L X+20 Z+2 FMAX
26 L Z-25 F200
27 L X+30 F200
28 L Z+2 FMAX
29 L X+18 Z+2 FMAX
30 L Z-25 F200
31 L X+30 F200
32 L Z+2 FMAX
33 L X+16.2 Z+2 FMAX
34 L Z-25 F200
35 L X+30 F200
36 L Z+2 FMAX
37 * - Schlichten mit Fase 2 x 45°
38 L X+12 Z+1 FMAX
39 L X+15 Z-2 F100
40 L Z-25 F150
41 L X+22 F150
42 L Z-60 F150
43 L X+30 F200
44 L Z+5 FMAX
45 * - Schlüsselflächen SW 24 am Zapfen (angetriebenes Werkzeug, Spindel steht auf C)
46 TOOL CALL 2 Z S3000 F300
47 L C+0 FMAX M3
48 L X+30 Y-22 Z-8 FMAX
49 L X+12 F200
50 L Y+22 F300
51 L X+30 FMAX
52 L X+30 Y-22 Z-15 FMAX
53 L X+12 F200
54 L Y+22 F300
55 L X+30 FMAX
56 * - Gegenseite: C 180° (in der Abtragsansicht ist nur die Oberseite zu sehen)
57 L C+180 FMAX
58 L X+30 Y-22 Z-8 FMAX
59 L X+12 F200
60 L Y+22 F300
61 L X+30 FMAX
62 L X+30 Y-22 Z-15 FMAX
63 L X+12 F200
64 L Y+22 F300
65 L X+30 FMAX
66 L Y+0 C+0 FMAX
67 * - Querbohrungen Ø 6 (angetriebenes Werkzeug radial, durchgehend)
68 TOOL CALL 3 Z S2500 F120
69 L X+30 Y+0 Z-40 FMAX M3
70 L Z-40 FMAX
71 L X+24 FMAX
72 L X-23 F120
73 L X+30 FMAX
74 L X+80 Z+100 FMAX M30
75 END PGM D4-R-XYZC_WELLE MM
