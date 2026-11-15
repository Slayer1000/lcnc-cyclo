"""Favoriten, zuletzt benutzte Dateien und Papierkorb der Dateiverwaltung.

Alles liegt im Arbeitsordner der Oberfläche (``[CYCLO] WORK_DIR``, Vorgabe ``~/.lcnc-cyclo``):
``dateien.json`` (Favoriten, Zuletzt) und ``papierkorb/`` (gelöschte Dateien mit Herkunft in
``papierkorb/index.json``). Gelöschte Programme lassen sich jederzeit wiederherstellen; endgültig
weg sind sie erst nach „Papierkorb leeren“.
"""

from __future__ import annotations

import datetime
import json
import os
import shutil

RECENT_MAX = 25


class FileStore:
    def __init__(self, work_dir: str):
        self.dir = work_dir
        self.path = os.path.join(work_dir, "dateien.json")
        self.trash_dir = os.path.join(work_dir, "papierkorb")
        self.favorites: list[str] = []
        self.recent: list[str] = []
        self._load()

    # ------------------------------------------------------------ Speichern
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.favorites = [p for p in d.get("favorites", []) if isinstance(p, str)]
            self.recent = [p for p in d.get("recent", []) if isinstance(p, str)]
        except (OSError, ValueError):
            pass

    def _save(self):
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"favorites": self.favorites, "recent": self.recent}, f, indent=1)
        os.replace(tmp, self.path)

    # ------------------------------------------------------------ Favoriten / Zuletzt
    def is_favorite(self, path: str) -> bool:
        return os.path.abspath(path) in self.favorites

    def toggle_favorite(self, path: str) -> bool:
        p = os.path.abspath(path)
        if p in self.favorites:
            self.favorites.remove(p)
        else:
            self.favorites.append(p)
        self._save()
        return p in self.favorites

    def touch(self, path: str):
        p = os.path.abspath(path)
        if p in self.recent:
            self.recent.remove(p)
        self.recent.insert(0, p)
        del self.recent[RECENT_MAX:]
        self._save()

    # ------------------------------------------------------------ Papierkorb
    def _index_path(self):
        return os.path.join(self.trash_dir, "index.json")

    def _index(self) -> dict:
        try:
            with open(self._index_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _write_index(self, idx: dict):
        os.makedirs(self.trash_dir, exist_ok=True)
        with open(self._index_path() + ".tmp", "w", encoding="utf-8") as f:
            json.dump(idx, f, indent=1, ensure_ascii=False)
        os.replace(self._index_path() + ".tmp", self._index_path())

    def delete(self, path: str) -> str:
        """Datei oder Ordner in den Papierkorb verschieben. Rückgabe: Name im Papierkorb."""
        src = os.path.abspath(path)
        if not os.path.exists(src):
            raise FileNotFoundError(src)
        os.makedirs(self.trash_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"{stamp}_{os.path.basename(src)}"
        n = 1
        while os.path.exists(os.path.join(self.trash_dir, name)):
            n += 1
            name = f"{stamp}-{n}_{os.path.basename(src)}"
        shutil.move(src, os.path.join(self.trash_dir, name))
        idx = self._index()
        idx[name] = {"origin": src, "deleted": datetime.datetime.now().isoformat(timespec="seconds")}
        self._write_index(idx)
        for lst in (self.favorites, self.recent):
            if src in lst:
                lst.remove(src)
        self._save()
        return name

    def trash(self) -> list[dict]:
        """Inhalt des Papierkorbs, neueste zuerst: [{"name", "origin", "deleted"}]."""
        idx = self._index()
        out = []
        for name, info in idx.items():
            if os.path.exists(os.path.join(self.trash_dir, name)):
                out.append({"name": name, **info})
        return sorted(out, key=lambda e: e.get("deleted", ""), reverse=True)

    def restore(self, name: str) -> str:
        """Zurück an den alten Ort; ist der belegt, mit Zusatz „(wiederhergestellt)“. Rückgabe: Ziel."""
        idx = self._index()
        info = idx.get(name)
        if not info:
            raise KeyError(name)
        dst = info["origin"]
        if os.path.exists(dst):
            base, ext = os.path.splitext(dst)
            dst = f"{base} (wiederhergestellt){ext}"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(os.path.join(self.trash_dir, name), dst)
        del idx[name]
        self._write_index(idx)
        return dst

    def empty_trash(self) -> int:
        n = 0
        for e in self.trash():
            p = os.path.join(self.trash_dir, e["name"])
            if os.path.isdir(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
            n += 1
        self._write_index({})
        return n
