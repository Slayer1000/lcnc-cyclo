# Tester freischalten

**Deutsch** · [English](TESTER.en.md)

Das Repo ist privat. Tester bekommen Lesezugriff über einen **Deploy Key**: einen SSH-Schlüssel,
der nur für dieses eine Repo gilt und nur lesen darf. Tester brauchen kein GitHub-Konto, und
jeder Zugang lässt sich einzeln wieder entziehen.

## Ablauf

1. Der Tester holt das Skript aus dem öffentlichen Repo `Slayer1000/lcnc-cyclo-tester`
   (Anleitung dort in der README). Das Skript dort ist eine Kopie von
   `cyclo/install/lcnc-cyclo-tester.sh`: bei Änderungen hier bitte dort mit aktualisieren.
2. Der Tester startet sie in Debian 13 (unter WSL2 oder nativ):

       bash lcnc-cyclo-tester.sh

   Beim ersten Mal erzeugt das Skript einen eigenen Schlüssel und zeigt eine Zeile
   `ssh-ed25519 AAAA… lcnc-cyclo-tester name@rechner` an (unter WSL liegt sie schon in der
   Zwischenablage). Diese Zeile schickt er dir.
3. Bei GitHub im Repo: *Settings → Deploy keys → Add deploy key*
   - Title: Name des Testers
   - Key: die geschickte Zeile
   - *Allow write access* **nicht** anhaken
4. Der Tester drückt im wartenden Skript Enter (oder startet es neu). Ist das Repo erreichbar,
   holt das Skript den aktuellen Stand (`--depth 1`), installiert alles und baut LinuxCNC mit
   LCNC-Cyclo. Danach gibt es die Befehle `cyclo-mock`, `cyclo-MikronSIM` usw. und
   `cyclo-update` zum Aktualisieren. Optional für STEP-Dateien (CAD-Modell): `cyclo-solidcraft-add`.

Zugang entziehen: denselben Deploy Key bei GitHub löschen.

## Hinweise

- Ist Port 22 im Netz des Testers gesperrt, weicht das Skript selbst auf `ssh.github.com:443` aus.
- Nur prüfen, ob der Zugang klappt: `bash lcnc-cyclo-tester.sh --check`
- Warum kein normaler Mitarbeiter-Zugang (Collaborator)? Bei einem privaten Repo eines
  persönlichen Kontos bekommen Collaborators immer Schreibrechte und könnten auf `master` pushen.
  Ein Deploy Key ohne Schreibzugriff kann das nicht.
