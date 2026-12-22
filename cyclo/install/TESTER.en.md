# Trying out LCNC-Cyclo (testers and users)

[Deutsch](TESTER.md) · **English**

The repo is public. To try it out you need neither a GitHub account nor a key.

## Installation

In Debian 13 (under WSL2 or natively), as a normal user, one line in the terminal:

    curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash

The script (`cyclo/install/lcnc-cyclo-tester.sh`)

1. checks whether GitHub can be reached,
2. fetches the current state via HTTPS into `~/lcnc-cyclo` (`--depth 1`, read only),
3. calls `install-debian13.sh`: installs all packages, builds LinuxCNC with LCNC-Cyclo and creates the
   commands `cyclo-mock`, `cyclo-MikronSIM`, one `cyclo-<name>` per simulation machine etc.

Updating: `cyclo-update`. Optional for STEP files (CAD model): `cyclo-solidcraft-add`.

## Options

- Only check whether GitHub can be reached: `… | bash -s -- --check`
- Run the tests after building: `… | bash -s -- --tests`
- Other target folder: `… | CYCLO_DIR=~/cnc/lcnc-cyclo bash`
- Look at the script first, then run it: download it and `bash lcnc-cyclo-tester.sh` (same options)

## Feedback

Please report bugs and ideas as an issue in the repo: https://github.com/Slayer1000/lcnc-cyclo/issues

## Notes

- Earlier tester installations used SSH with a deploy key. Running the script again switches an
  existing checkout to HTTPS; the deploy keys on GitHub (*Settings → Deploy keys*) are no longer needed
  and can be deleted.
- For development (push) use `cyclo/install/install-debian13.sh` or `install-nobara.sh` instead, see
  [README](../README.en.md#installation-dependencies-build-start-commands).
