"""3MF mit B-rep-Flächennummern lesen (SolidCraft-Export ``format: "3mf-tagged"``).

Jedes Dreieck trägt im Attribut ``ft:face`` die Nummer der B-rep-Fläche, auf der es liegt;
``ft:faces`` am Objekt nennt die Zahl der Flächen. Das Netz ist verschweißt (gemeinsame
Eckpunkte), Dreiecke von außen gesehen gegen den Uhrzeigersinn, Einheit mm, Z oben.
Ohne Flächennummern (gewöhnliches 3MF) gilt das ganze Objekt als eine Fläche.
"""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass

import numpy as np

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
FT_PREFIX = "https://github.com/bherbruck/solidcraft/formats/3mf-face-tags/"
FT_KNOWN = (FT_PREFIX + "2026/10",)


@dataclass
class MeshBody:
    name: str
    vertices: np.ndarray      # (n, 3) float64
    triangles: np.ndarray     # (m, 3) int64
    face_of: np.ndarray       # (m,) int64 – B-rep-Fläche je Dreieck
    face_count: int


def _model_xml(path_or_bytes) -> bytes:
    data = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else None
    zf = zipfile.ZipFile(io.BytesIO(data) if data is not None else path_or_bytes)
    with zf:
        names = zf.namelist()
        cand = [n for n in names if n.lower().endswith(".model")]
        main = next((n for n in cand if n.lower() == "3d/3dmodel.model"), cand[0] if cand else None)
        if main is None:
            raise ValueError("3MF ohne Modellteil (3D/3dmodel.model)")
        return zf.read(main)


def read(path_or_bytes) -> list[MeshBody]:
    """Alle Netz-Objekte eines 3MF; Fehler bei kaputter Datei als ValueError."""
    try:
        root = ET.fromstring(_model_xml(path_or_bytes))
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError) as e:
        raise ValueError(f"3MF nicht lesbar: {e}") from e
    scale = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0, "meter": 1000.0,
             "inch": 25.4, "foot": 304.8}.get(root.get("unit", "millimeter"), 1.0)
    out = []
    for obj in root.iter(f"{{{CORE}}}object"):
        mesh = obj.find(f"{{{CORE}}}mesh")
        if mesh is None:
            continue
        ft = None
        for k in obj.attrib:
            if k.startswith("{") and k.endswith("}faces") and k[1:k.index("}")] in FT_KNOWN:
                ft = k[1:k.index("}")]
        verts = mesh.find(f"{{{CORE}}}vertices")
        tris = mesh.find(f"{{{CORE}}}triangles")
        V = np.array([(float(v.get("x")), float(v.get("y")), float(v.get("z")))
                      for v in verts.iter(f"{{{CORE}}}vertex")], dtype=float).reshape(-1, 3) * scale
        tl = list(tris.iter(f"{{{CORE}}}triangle"))
        T = np.array([(int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))) for t in tl],
                     dtype=np.int64).reshape(-1, 3)
        if ft:
            key = f"{{{ft}}}face"
            F = np.array([int(t.get(key, 0)) for t in tl], dtype=np.int64)
            nf = int(obj.get(f"{{{ft}}}faces", int(F.max()) + 1 if len(F) else 0))
        else:
            F = np.zeros(len(T), dtype=np.int64)
            nf = 1
        name = obj.get("name") or f"Body{obj.get('id', len(out) + 1)}"
        out.append(MeshBody(name, V, T, F, nf))
    if not out:
        raise ValueError("3MF enthält kein Netz")
    return out


def write(path, bodies: list[MeshBody]):
    """3MF mit Flächennummern schreiben (für Tests und als Zwischenspeicher)."""
    ns = FT_KNOWN[0]
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<model unit="millimeter" xml:lang="en-US" xmlns="{CORE}" xmlns:ft="{ns}">', "<resources>"]
    for i, b in enumerate(bodies, start=1):
        parts.append(f'<object id="{i}" type="model" name="{b.name}" ft:faces="{b.face_count}"><mesh><vertices>')
        parts += [f'<vertex x="{x!r}" y="{y!r}" z="{z!r}"/>' for x, y, z in b.vertices.tolist()]
        parts.append("</vertices><triangles>")
        parts += [f'<triangle v1="{a}" v2="{c}" v3="{d}" ft:face="{f}"/>'
                  for (a, c, d), f in zip(b.triangles.tolist(), b.face_of.tolist())]
        parts.append("</triangles></mesh></object>")
    parts.append("</resources><build>")
    parts += [f'<item objectid="{i}"/>' for i in range(1, len(bodies) + 1)]
    parts.append("</build></model>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml",
                    '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/'
                    'package/2006/content-types"><Default Extension="model" ContentType="application/'
                    'vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        zf.writestr("3D/3dmodel.model", "\n".join(parts))
