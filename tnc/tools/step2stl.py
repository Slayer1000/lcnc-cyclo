"""STEP-Baugruppe -> je Bauteil ein binäres STL (fein) + grobe Variante (_grob), Koordinaten wie im CAD.

Benötigt: pip install gmsh fast-simplification
Aufruf:   python3 step2stl.py maschine.step zielordner
"""
import gmsh, sys, os, struct, re
import numpy as np, fast_simplification as fs
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
gmsh.option.setNumber("Geometry.OCCImportLabels", 1)
gmsh.model.occ.importShapes(src); gmsh.model.occ.synchronize()
gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 10)
gmsh.option.setNumber("Mesh.MeshSizeMax", 80); gmsh.option.setNumber("Mesh.MeshSizeMin", 3)
gmsh.model.mesh.generate(2)
ntags, coords, _ = gmsh.model.mesh.getNodes()
P = coords.reshape(-1, 3); idx = np.zeros(int(ntags.max()) + 1, dtype=np.int64); idx[ntags.astype(np.int64)] = np.arange(len(ntags))
def write(fn, pts, faces):
    tri = pts[faces]
    n = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]); l = np.linalg.norm(n, axis=1, keepdims=True); n = n/np.where(l==0,1,l)
    with open(fn, "wb") as f:
        f.write(b"linuxcncTNC".ljust(80, b" ")); f.write(struct.pack("<I", len(tri)))
        rec = np.zeros(len(tri), dtype=[("n","<f4",3),("v","<f4",(3,3)),("a","<u2")]); rec["n"]=n; rec["v"]=tri
        f.write(rec.tobytes())
for dim, tag in gmsh.model.getEntities(3):
    full = gmsh.model.getEntityName(dim, tag)
    parts = [p.split(":")[0] for p in full.split("/") if p and not p.startswith("=>") and p not in ("SOLID", "Shapes")]
    name = parts[-1]
    tris = []
    for _, st in gmsh.model.getBoundary([(dim, tag)], oriented=False):
        types, _, nodes = gmsh.model.mesh.getElements(2, abs(st))
        for t, nd in zip(types, nodes):
            if t == 2: tris.append(idx[np.array(nd, dtype=np.int64)].reshape(-1, 3))
    F = np.vstack(tris)
    used, inv = np.unique(F, return_inverse=True); pts = P[used]; F = inv.reshape(-1, 3)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name.replace("ö","oe")).strip("_").lower()
    for suffix, target in (("", 6000), ("_grob", 700)):
        red = 1 - min(1.0, target / len(F))
        if red > 0:
            p2, f2 = fs.simplify(pts.astype(np.float32), F.astype(np.int32), target_reduction=red)
        else:
            p2, f2 = pts, F
        write(f"{out}/{slug}{suffix}.stl", np.asarray(p2, float), np.asarray(f2))
    print(slug, len(F), "->", len(f2))
gmsh.finalize()
