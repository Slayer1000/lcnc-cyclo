# Testteil für den CAD-Import

`testteil.json` ist ein SolidCraft-Befehlsskript: Block 160 × 80 × 30 mit Rechtecktasche (R5),
Kreistasche, schräger Nut, L-Tasche, Absatz, 4 Durchgangsbohrungen Ø6,8, 2 Bohrungen Ø10 mit
Bohrspitze und einer flachen Bohrung Ø5.

Erzeugt mit `solidcraft-cli` (Fork Slayer1000/solidcraft, Stand 14.11.2026):

    solidcraft-cli run testteil.json --out testteil.step --quiet
    python3 -c "from cyclo.cad import solidcraft; solidcraft.convert('testteil.step', '/tmp/x')"
    cp /tmp/x/model.3mf testteil.3mf; cp /tmp/x/faces.json testteil.faces.json

`testteil.3mf` (Netz mit Flächennummern) und `testteil.faces.json` (Flächendaten) sind das, was
Cyclo von SolidCraft bekommt – die Tests brauchen SolidCraft daher nicht. Mit
`CYCLO_SOLIDCRAFT=<pfad zu solidcraft-cli> pytest tests/test_cad.py` läuft zusätzlich der Weg über
das echte Programm. Die STEP-Datei liegt als Beispiel in `examples/cad/TESTTEIL.step`.
