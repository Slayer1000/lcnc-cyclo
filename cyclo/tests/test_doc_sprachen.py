"""Repo-Dokumente gibt es deutsch (``X.md``) und englisch (``X.en.md``), wie die Hilfe.

Jedes Dokument mit Sprachumschalter braucht die andere Sprache, und beide verweisen aufeinander.
Wer ein deutsches Dokument ändert, ändert die englische Fassung mit.
"""

import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKIP = {".git", "node_modules", "vendor"}
TOP_SKIP = {"src", "docs", "lib", "share", "debian"}  # LinuxCNC selbst


def _docs():
    for root, dirs, files in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in SKIP and not (root == REPO and d in TOP_SKIP)]
        for f in files:
            if f.endswith(".md") and not f.endswith(".en.md"):
                p = os.path.join(root, f)
                if "[English](" in open(p, encoding="utf-8").read():
                    yield p


def test_jedes_dokument_hat_beide_sprachen():
    docs = list(_docs())
    assert len(docs) >= 40
    for de in docs:
        en = de[:-3] + ".en.md"
        assert os.path.isfile(en), f"englische Fassung fehlt: {os.path.relpath(en, REPO)}"
        s_de = open(de, encoding="utf-8").read()
        s_en = open(en, encoding="utf-8").read()
        assert f"[English]({os.path.basename(en)})" in s_de, de
        assert f"[Deutsch]({os.path.basename(de)})" in s_en, en


def test_gleiche_gliederung():
    for de in _docs():
        en = de[:-3] + ".en.md"
        h = lambda p: [len(m) for m in re.findall(r"^(#+) ", open(p, encoding="utf-8").read(), re.M)]
        assert h(de) == h(en), f"Überschriften weichen ab: {os.path.relpath(de, REPO)}"
