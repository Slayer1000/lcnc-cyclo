"""CAD-Modelle (STEP über SolidCraft) für Programmieren: Anzeige, Geometrie erkennen, Zyklen vorbelegen.

SolidCraft ist optional und wird nicht mitgeliefert. Ist in den Einstellungen der Pfad zu
``solidcraft-cli`` eingetragen, liest Cyclo STEP-Dateien darüber ein:

  STEP --solidcraft-cli--> 3MF mit Flächennummern je Dreieck + exakte Flächendaten (Ebene, Zylinder)

Alles Weitere (Lage zum Bezugspunkt, Bohrungen/Taschen/Planflächen erkennen, Dialog-Sätze
erzeugen) rechnet Cyclo selbst in Python – ohne SolidCraft-Code.

Module:
  * ``threemf``   – 3MF mit Flächennummern lesen (und für Tests schreiben)
  * ``solidcraft`` – Programm finden, aufrufen, Ergebnis zwischenspeichern
  * ``model``     – Netz je Körper, Flächen analysieren, Lage (Modell → Programm), Anklicken
  * ``features``  – Bohrungen, Taschen, Planflächen, Konturen erkennen
  * ``todialog``  – Dialog-Sätze (Zyklen, PATTERN DEF, LBL-Konturen) und Markierungen
"""
