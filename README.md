# LCNC-Cyclo

**English** · [Deutsch](#deutsch)

Fork of [LinuxCNC](https://github.com/LinuxCNC/linuxcnc) with a shop-floor oriented user
interface, dialog (conversational) programming and machining cycles – underneath, unmodified
LinuxCNC remains the control. Getting started: [cyclo/README.en.md](cyclo/README.en.md),
concept: [cyclo/ARCHITEKTUR.en.md](cyclo/ARCHITEKTUR.en.md), open items:
[cyclo/TODO.en.md](cyclo/TODO.en.md), user help: [cyclo/doc/help/en](cyclo/doc/help/en/README.md)
([PDF](cyclo/doc/LCNC-Cyclo_Help_ENG.pdf)),
simulation machines (3 to 6 axes, turning, each with an example part):
[configs/sim/cyclo](configs/sim/cyclo/).

Try it out on Debian 13 (also WSL2), no GitHub account needed:

```sh
curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash
```

LCNC-Cyclo is an independent project. HEIDENHAIN and TNC are trademarks of DR. JOHANNES HEIDENHAIN
GmbH; there is no connection to it. Origin and scope:
[cyclo/doc/help/en/11_hinweise.md](cyclo/doc/help/en/11_hinweise.md).

<a id="deutsch"></a>
### Deutsch

Fork von [LinuxCNC](https://github.com/LinuxCNC/linuxcnc) mit einer werkstattorientierten
Oberfläche, Dialogprogrammierung und Zyklen – LinuxCNC bleibt darunter
unverändert die Steuerung. Einstieg: [cyclo/README.md](cyclo/README.md),
Konzept: [cyclo/ARCHITEKTUR.md](cyclo/ARCHITEKTUR.md), offene Punkte: [cyclo/TODO.md](cyclo/TODO.md),
Bedienungshilfe: [cyclo/doc/hilfe](cyclo/doc/hilfe/README.md)
([PDF](cyclo/doc/LCNC-Cyclo_Hilfe_DE.pdf)), Simulationsmaschinen (3 bis 6 Achsen,
Drehen, je mit Beispielteil): [configs/sim/cyclo](configs/sim/cyclo/).

Ausprobieren unter Debian 13 (auch WSL2), ohne GitHub-Konto:

```sh
curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash
```

LCNC-Cyclo ist ein unabhängiges Projekt. HEIDENHAIN und TNC sind Marken der DR. JOHANNES HEIDENHAIN
GmbH; es besteht keine Verbindung zu ihr. Herkunft und Abgrenzung:
[cyclo/doc/hilfe/11_hinweise.md](cyclo/doc/hilfe/11_hinweise.md).

---


[![Badge GPL2]][License]
[![Badge LGPL]][License]

<div align = center>

<br>
  
# LinuxCNC
  
*Controlling CNC Machines*

<br>
  
[![Badge Translation]][Translation]
  
<br>
  
---

[<kbd> <br> Ｗｅｂｓｉｔｅ <br> </kbd>][Website] 
[<kbd> <br> Ｉｎｓｔａｌｌ <br> </kbd>][Ｉｎｓｔａｌｌ] 
[<kbd> <br> Ｂｕｉｌｄ <br> </kbd>][Ｂｕｉｌｄ] 
[<kbd> <br> Ｄｏｃｕｍｅｎｔａｔｉｏｎ <br> </kbd>][Ｄｏｃｕｍｅｎｔａｔｉｏｎ]  
  
---

<br>
  
It can drive milling machines, lathes, 3D printers, laser <br>
cutters, plasma cutters, robot arms, hexapods, and more.

LinuxCNC was initiated 25 years ago and evolved into a very <br>
international project with contributions from all over the globe.
  
With release 2.9 of LinuxCNC we also transitioned the <br>
documentation to the use of the public crowd translation <br>
services [Weblate] and invite all our users to contribute.
  
The translations we expect to help attract practitioners <br>
to the project and also helps educating enthusiasts of <br>
all age groups on automated machining.

<br>

## DISCLAIMER
  
<br>

```
  
Ｔｈｅ ａｕｔｈｏｒｓ ｏｆ ｔｈｉｓ ｓｏｆｔｗａｒｅ ａｃｃｅｐｔ
ａｂｓｏｌｕｔｅｌｙ ｎｏ ｌｉａｂｉｌｉｔｙ ｆｏｒ ａｎｙ
ｈａｒｍ　ｏｒ ｌｏｓｓ ｒｅｓｕｌｔｉｎｇ ｆｒｏｍ ｉｔｓ ｕｓｅ．

Ｉｔ ｉｓ ＥＸＴＲＥＭＥＬＹ ｕｎｗｉｓｅ ｔｏ　ｒｅｌｙ
ｏｎ ｓｏｆｔｗａｒｅ ａｌｏｎｅ ｆｏｒ ｓａｆｅｔｙ．

Any machinery capable of harming persons must have
provisions for completely removing power from all
motors, etc., before persons enter any danger area.

All machinery must be designed to comply with local 
and national safety codes, and the authors of this 
software cannot and do not, take any responsibility 
for such compliance.
  
```

<br>
  
</div>

<!----------------------------------------------------------------------------->

[Badge Translation]: https://hosted.weblate.org/widgets/linuxcnc/-/svg-badge.svg
[Badge GPL2]: https://img.shields.io/badge/Most-LGPL_3-blue.svg?style=for-the-badge 'The license this software is under'
[Badge LGPL]: https://img.shields.io/badge/Some-GPL_2-blue.svg?style=for-the-badge 'Some parts are under this license'

[Translation]: https://hosted.weblate.org/engage/linuxcnc/
[Weblate]: https://hosted.weblate.org/projects/linuxcnc/
[Website]: https://linuxcnc.org/

[Ｄｏｃｕｍｅｎｔａｔｉｏｎ]: http://linuxcnc.org/docs/devel/html/
[Ｉｎｓｔａｌｌ]: https://linuxcnc.org/docs/html/getting-started/getting-linuxcnc.html
[Ｂｕｉｌｄ]: https://linuxcnc.org/docs/html/code/building-linuxcnc.html
[License]: COPYING
