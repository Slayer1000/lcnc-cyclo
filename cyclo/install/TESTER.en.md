# Giving testers access

[Deutsch](TESTER.md) · **English**

The repo is private. Testers get read access via a **deploy key**: an SSH key
that is valid only for this one repo and may only read. Testers do not need a GitHub account, and
every access can be revoked individually.

## Procedure

1. The tester gets the script from the public repo `Slayer1000/lcnc-cyclo-tester`
   (instructions there in the README). The script there is a copy of
   `cyclo/install/lcnc-cyclo-tester.sh`: when changing it here, please update it there as well.
2. The tester runs it in Debian 13 (under WSL2 or natively):

       bash lcnc-cyclo-tester.sh

   The first time, the script creates its own key and shows a line
   `ssh-ed25519 AAAA… lcnc-cyclo-tester name@computer` (under WSL it is already in the
   clipboard). The tester sends you this line.
3. On GitHub in the repo: *Settings → Deploy keys → Add deploy key*
   - Title: name of the tester
   - Key: the line that was sent
   - do **not** tick *Allow write access*
4. The tester presses Enter in the waiting script (or starts it again). If the repo can be reached,
   the script fetches the current state (`--depth 1`), installs everything and builds LinuxCNC with
   LCNC-Cyclo. Afterwards the commands `cyclo-mock`, `cyclo-MikronSIM` etc. and
   `cyclo-update` for updating are available. Optional for STEP files (CAD model): `cyclo-solidcraft-add`.

Revoking access: delete the same deploy key on GitHub.

## Notes

- If port 22 is blocked in the tester's network, the script switches to `ssh.github.com:443` by itself.
- Only check whether access works: `bash lcnc-cyclo-tester.sh --check`
- Why no normal collaborator access? In a private repo of a
  personal account, collaborators always get write access and could push to `master`.
  A deploy key without write access cannot do that.
