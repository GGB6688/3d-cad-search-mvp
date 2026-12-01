"""Open CASCADE (.stp/.step) analyzer, 3D mesh exporter, and feature extractor."""

from __future__ import annotations

import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")

import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
import trimesh

from OCP.Bnd import Bnd_OBB
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GeomAbs import (
    GeomAbs_BSplineSurface,
    GeomAbs_Cone,
    GeomAbs_Cylinder,
    GeomAbs_Plane,
    GeomAbs_Sphere,
    GeomAbs_Torus,
)
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS


SURFACE_TYPES = ("plane", "cylinder", "cone", "torus", "sphere", "bspline", "other")


@dataclass
class PartAnalysis:
    part_id: str
    file_name: str
    status: str
    error: str
    obb_dims: list[float]
    aspect_ratios: list[float]
    lm: float
    ms: float
    ls: float
    fill_ratio: float
    volume: float
    surface_area: float
    sphericity: float
    solid_count: int
    face_count: int
    edge_count: int
    face_type_hist: dict[str, int]
    face_area_hist: dict[str, float]
    rule_features: dict[str, Any]
    shape_vec: list[float]
    feature_vec: list[float]
    mesh_path: str
    thumb_path: str

    def to_meta_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("shape_vec", None)
        data.pop("feature_vec", None)
        return data


def _classify_surface(geom_type: Any) -> str:
    if geom_type == GeomAbs_Plane:
        return "plane"
    if geom_type == GeomAbs_Cylinder:
        return "cylinder"
    if geom_type == GeomAbs_Cone:
        return "cone"
    if geom_type == GeomAbs_Torus:
        return "torus"
    if geom_type == GeomAbs_Sphere:
        return "sphere"
    if geom_type == GeomAbs_BSplineSurface:
        return "bspline"
    return "other"


def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    if norm < 1e-12:
        return vec.astype(np.float32)
    return (vec / norm).astype(np.float32)


def _compute_shape_vector(
    mesh: trimesh.Trimesh,
    obb_dims: list[float],
    fill_ratio: float,
    sphericity: float,
    seed: int = 20261201,
) -> np.ndarray:
    """Compute a 72-D rotation- and scale-invariant 3D shape descriptor."""
    rng = np.random.default_rng(seed)
    n_pts = 1024
    if len(mesh.faces) > 0:
        pts, _ = trimesh.sample.sample_surface(mesh, n_pts, seed=seed)
    else:
        pts = np.zeros((n_pts, 3), dtype=np.float64)

    pts = np.asarray(pts, dtype=np.float64)
    pts = pts - pts.mean(axis=0, keepdims=True)
    rms = float(np.sqrt(np.mean(np.sum(pts ** 2, axis=1))))
    if rms > 1e-9:
        pts = pts / rms

    # D2 pairwise distance histogram (32 bins in [0, 3.0])
    idx1 = rng.integers(0, n_pts, size=4096)
    idx2 = rng.integers(0, n_pts, size=4096)
    dists = np.linalg.norm(pts[idx1] - pts[idx2], axis=1)
    d2_hist, _ = np.histogram(dists, bins=32, range=(0.0, 3.0))
    d2_hist = d2_hist.astype(np.float32) / max(float(d2_hist.sum()), 1.0)

    # D1 radial distance from centroid (16 bins in [0, 2.0])
    radii = np.linalg.norm(pts, axis=1)
    d1_hist, _ = np.histogram(radii, bins=16, range=(0.0, 2.0))
    d1_hist = d1_hist.astype(np.float32) / max(float(d1_hist.sum()), 1.0)

    # A3 triplet angles (16 bins in [0, pi])
    a1 = rng.integers(0, n_pts, size=2048)
    a2 = rng.integers(0, n_pts, size=2048)
    a3 = rng.integers(0, n_pts, size=2048)
    v1 = pts[a2] - pts[a1]
    v2 = pts[a3] - pts[a1]
    n1 = np.linalg.norm(v1, axis=1)
    n2 = np.linalg.norm(v2, axis=1)
    valid = (n1 > 1e-8) & (n2 > 1e-8)
    if np.any(valid):
        cos_ang = np.clip(
            np.sum(v1[valid] * v2[valid], axis=1) / (n1[valid] * n2[valid]),
            -1.0,
            1.0,
        )
        angles = np.arccos(cos_ang)
        a3_hist, _ = np.histogram(angles, bins=16, range=(0.0, math.pi))
        a3_hist = a3_hist.astype(np.float32) / max(float(a3_hist.sum()), 1.0)
    else:
        a3_hist = np.zeros(16, dtype=np.float32)

    # PCA eigenvalues & global proportions (8 dims)
    cov = np.cov(pts.T) if len(pts) > 3 else np.eye(3)
    eigvals = np.sort(np.maximum(np.linalg.eigvalsh(cov), 0.0))[::-1]
    eig_sum = float(eigvals.sum())
    eig_norm = (eigvals / eig_sum) if eig_sum > 1e-9 else np.array([1.0, 0.0, 0.0])

    l_dim, m_dim, s_dim = obb_dims
    lm = l_dim / max(m_dim, 1e-9)
    ms = m_dim / max(s_dim, 1e-9)
    global_props = np.array(
        [
            eig_norm[0],
            eig_norm[1],
            eig_norm[2],
            math.log1p(lm) / 3.0,
            math.log1p(ms) / 3.0,
            fill_ratio,
            sphericity,
            s_dim / max(l_dim, 1e-9),
        ],
        dtype=np.float32,
    )

    vec = np.concatenate(
        [
            _l2_normalize(d2_hist) * 0.45,
            _l2_normalize(d1_hist) * 0.20,
            _l2_normalize(a3_hist) * 0.20,
            _l2_normalize(global_props) * 0.45,
        ]
    )
    return _l2_normalize(vec)


def _compute_feature_vector(
    face_type_hist: dict[str, int],
    face_area_hist: dict[str, float],
    solid_count: int,
    face_count: int,
    edge_count: int,
    obb_dims: list[float],
    cyl_radii: list[float],
    inner_cyl_count: int,
) -> np.ndarray:
    """Compute a 32-D B-Rep structural & machining-feature vector."""
    total_faces = max(face_count, 1)
    total_area = max(sum(face_area_hist.values()), 1e-9)

    count_frac = np.array(
        [face_type_hist[k] / total_faces for k in SURFACE_TYPES], dtype=np.float32
    )
    area_frac = np.array(
        [face_area_hist[k] / total_area for k in SURFACE_TYPES], dtype=np.float32
    )

    topo = np.array(
        [
            math.log1p(face_count) / 5.0,
            math.log1p(edge_count) / 6.0,
            min(edge_count / total_faces, 10.0) / 10.0,
            math.log1p(solid_count) / 3.0,
            math.log1p(face_type_hist["cylinder"]) / 4.0,
            math.log1p(face_type_hist["torus"]) / 4.0,
        ],
        dtype=np.float32,
    )

    l_dim = max(obb_dims[0], 1e-9)
    if cyl_radii:
        r_min = min(cyl_radii)
        r_max = max(cyl_radii)
        r_med = float(np.median(cyl_radii))
        r_distinct = len({round(r, 3) for r in cyl_radii})
        r_ratio = min(r_max / max(r_min, 1e-9), 20.0) / 20.0
        inner_frac = inner_cyl_count / max(len(cyl_radii), 1)
        rel_radii = np.clip(np.array(cyl_radii, dtype=np.float32) / l_dim, 0.0, 0.6)
        r_hist, _ = np.histogram(rel_radii, bins=6, range=(0.0, 0.6))
        r_hist = r_hist.astype(np.float32) / max(float(r_hist.sum()), 1.0)
    else:
        r_min = r_max = r_med = 0.0
        r_distinct = 0
        r_ratio = 0.0
        inner_frac = 0.0
        r_hist = np.zeros(6, dtype=np.float32)

    cyl_stats = np.array(
        [
            math.log1p(r_distinct) / 3.0,
            min(r_max / l_dim, 1.0),
            min(r_min / l_dim, 1.0),
            min(r_med / l_dim, 1.0),
            r_ratio,
            inner_frac,
        ],
        dtype=np.float32,
    )

    vec = np.concatenate(
        [
            _l2_normalize(count_frac) * 0.35,
            _l2_normalize(area_frac) * 0.35,
            _l2_normalize(topo) * 0.25,
            _l2_normalize(cyl_stats) * 0.25,
            _l2_normalize(r_hist) * 0.20,
        ]
    )
    return _l2_normalize(vec)


def _extract_trimesh_from_shape(shape: Any) -> trimesh.Trimesh:
    mesh_gen = BRepMesh_IncrementalMesh(shape, 0.02, True, 0.35, True)
    mesh_gen.Perform()

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    offset = 0

    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None and tri.NbTriangles() > 0:
            trsf = loc.Transformation()
            n_nodes = tri.NbNodes()
            for i in range(1, n_nodes + 1):
                p = tri.Node(i).Transformed(trsf)
                verts.append((p.X(), p.Y(), p.Z()))
            is_rev = face.Orientation() == TopAbs_REVERSED
            for i in range(1, tri.NbTriangles() + 1):
                i1, i2, i3 = tri.Triangle(i).Get()
                if is_rev:
                    faces.append((offset + i1 - 1, offset + i3 - 1, offset + i2 - 1))
                else:
                    faces.append((offset + i1 - 1, offset + i2 - 1, offset + i3 - 1))
            offset += n_nodes
        exp.Next()

    if not verts or not faces:
        return trimesh.Trimesh()

    tmesh = trimesh.Trimesh(vertices=np.array(verts, dtype=np.float64), faces=np.array(faces, dtype=np.int64), process=True)
    # Center mesh at origin for clean 3D viewer orbiting
    if len(tmesh.vertices) > 0:
        tmesh.vertices -= tmesh.centroid
    return tmesh


def render_three_view_thumbnail(mesh: trimesh.Trimesh, out_path: Path, title: str = "") -> None:
    """Render an isometric + 3 orthographic views PNG thumbnail without OpenGL."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if len(mesh.faces) == 0:
        return

    # Subsample faces for fast rendering when meshes are dense
    v = mesh.vertices
    f = mesh.faces
    if len(f) > 1200:
        step = max(1, len(f) // 1200)
        f_vis = f[::step]
    else:
        f_vis = f

    polys = v[f_vis]
    # Compute subtle normal-based shading for better visual depth
    normals = mesh.face_normals[::max(1, len(f) // 1200)][: len(polys)] if len(f) > 1200 else mesh.face_normals
    light_dir = np.array([0.45, 0.55, 0.70])
    light_dir /= np.linalg.norm(light_dir)
    intensity = 0.45 + 0.50 * np.clip(np.abs(normals @ light_dir), 0.0, 1.0)
    face_colors = np.column_stack(
        [0.24 * intensity + 0.12, 0.54 * intensity + 0.16, 0.88 * intensity + 0.10, np.ones_like(intensity)]
    )

    max_half = float(np.max(np.abs(v))) * 1.15 if len(v) > 0 else 1.0
    max_half = max(max_half, 1e-4)

    fig = plt.figure(figsize=(4.4, 4.4), dpi=110)
    fig.patch.set_facecolor("#0f172a")
    views = [
        (1, "ISO", 28, -48),
        (2, "XY (Top)", 90, -90),
        (3, "XZ (Front)", 0, -90),
        (4, "YZ (Side)", 0, 0),
    ]
    for idx, label, elev, azim in views:
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        ax.set_facecolor("#1e293b")
        coll = Poly3DCollection(polys, facecolors=face_colors, edgecolor="none", linewidths=0.0)
        ax.add_collection3d(coll)
        ax.set_xlim(-max_half, max_half)
        ax.set_ylim(-max_half, max_half)
        ax.set_zlim(-max_half, max_half)
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(label, color="#cbd5e1", fontsize=7.5, pad=2)

    if title:
        fig.suptitle(title, color="#f8fafc", fontsize=9, y=0.98)
    plt.subplots_adjust(left=0.02, right=0.98, top=0.91, bottom=0.02, wspace=0.04, hspace=0.08)
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def _collect_unique_shapes(shape: Any, shape_type: Any) -> list[Any]:
    seen: dict[int, list[Any]] = {}
    exp = TopExp_Explorer(shape, shape_type)
    while exp.More():
        cur = exp.Current()
        bucket = seen.setdefault(hash(cur), [])
        if not any(cur.IsSame(item) for item in bucket):
            bucket.append(cur)
        exp.Next()
    return [item for bucket in seen.values() for item in bucket]


def analyze_step_file(
    step_path: str | Path,
    part_id: str,
    mesh_out_path: Path | None = None,
    thumb_out_path: Path | None = None,
) -> PartAnalysis:
    """Parse a STEP file with Open CASCADE and extract geometry, B-Rep features, vectors, mesh, and thumbnail."""
    step_path = Path(step_path)
    empty_hist = {k: 0 for k in SURFACE_TYPES}
    empty_area = {k: 0.0 for k in SURFACE_TYPES}

    reader = STEPControl_Reader()
    status = reader.ReadFile(str(step_path))
    if status != IFSelect_RetDone:
        return PartAnalysis(
            part_id=part_id,
            file_name=step_path.name,
            status="failed",
            error="STEPControl_Reader failed",
            obb_dims=[0.0, 0.0, 0.0],
            aspect_ratios=[1.0, 1.0, 1.0],
            lm=1.0,
            ms=1.0,
            ls=1.0,
            fill_ratio=0.0,
            volume=0.0,
            surface_area=0.0,
            sphericity=0.0,
            solid_count=0,
            face_count=0,
            edge_count=0,
            face_type_hist=empty_hist,
            face_area_hist=empty_area,
            rule_features={},
            shape_vec=[0.0] * 72,
            feature_vec=[0.0] * 32,
            mesh_path="",
            thumb_path="",
        )

    reader.TransferRoots()
    shape = reader.OneShape()

    # Solids, unique faces, unique edges
    solids = _collect_unique_shapes(shape, TopAbs_SOLID)
    solid_count = len(solids)

    faces = _collect_unique_shapes(shape, TopAbs_FACE)
    face_count = len(faces)

    edges = _collect_unique_shapes(shape, TopAbs_EDGE)
    edge_count = len(edges)

    # Volume & surface area
    vprops = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, vprops)
    volume = abs(float(vprops.Mass()))

    sprops = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, sprops)
    surface_area = abs(float(sprops.Mass()))

    # OBB dimensions
    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(shape, obb, True, True, True)
    raw_dims = sorted(
        [max(2.0 * obb.XHSize(), 1e-6), max(2.0 * obb.YHSize(), 1e-6), max(2.0 * obb.ZHSize(), 1e-6)],
        reverse=True,
    )
    l_dim, m_dim, s_dim = [round(float(x), 4) for x in raw_dims]
    obb_vol = max(l_dim * m_dim * s_dim, 1e-9)
    fill_ratio = float(np.clip(volume / obb_vol, 0.0, 1.0))
    lm = round(l_dim / max(m_dim, 1e-6), 4)
    ms = round(m_dim / max(s_dim, 1e-6), 4)
    ls = round(l_dim / max(s_dim, 1e-6), 4)
    aspect_ratios = [1.0, round(m_dim / max(l_dim, 1e-6), 4), round(s_dim / max(l_dim, 1e-6), 4)]
    sphericity = (
        float(np.clip((36.0 * math.pi * (volume ** 2)) ** (1.0 / 3.0) / max(surface_area, 1e-9), 0.0, 1.0))
        if surface_area > 1e-9 and volume > 0
        else 0.0
    )

    # Surface types & cylinder radii
    face_type_hist = {k: 0 for k in SURFACE_TYPES}
    face_area_hist = {k: 0.0 for k in SURFACE_TYPES}
    cyl_radii: list[float] = []
    inner_cyl_count = 0

    for raw_face in faces:
        face = TopoDS.Face(raw_face)
        adaptor = BRepAdaptor_Surface(face, False)
        surf_name = _classify_surface(adaptor.GetType())
        face_type_hist[surf_name] += 1

        fprops = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, fprops)
        face_area_hist[surf_name] += abs(float(fprops.Mass()))

        if surf_name == "cylinder":
            r = float(adaptor.Cylinder().Radius())
            if r > 0:
                cyl_radii.append(r)
                if face.Orientation() == TopAbs_REVERSED:
                    inner_cyl_count += 1

    cyl_radii.sort()
    r_min = round(cyl_radii[0], 4) if cyl_radii else 0.0
    r_max = round(cyl_radii[-1], 4) if cyl_radii else 0.0
    r_med = round(float(np.median(cyl_radii)), 4) if cyl_radii else 0.0
    r_distinct = len({round(r, 3) for r in cyl_radii}) if cyl_radii else 0

    rule_features = {
        "cylindrical_face_count": len(cyl_radii),
        "inner_cylindrical_count": inner_cyl_count,
        "cone_count": face_type_hist["cone"],
        "fillet_torus_count": face_type_hist["torus"],
        "r_min": r_min,
        "r_max": r_max,
        "r_med": r_med,
        "r_distinct": r_distinct,
        "r_max_to_length": round(r_max / max(l_dim, 1e-6), 4) if cyl_radii else 0.0,
    }

    mesh = _extract_trimesh_from_shape(shape)
    shape_vec = _compute_shape_vector(mesh, [l_dim, m_dim, s_dim], fill_ratio, sphericity)
    feature_vec = _compute_feature_vector(
        face_type_hist,
        face_area_hist,
        solid_count,
        face_count,
        edge_count,
        [l_dim, m_dim, s_dim],
        cyl_radii,
        inner_cyl_count,
    )

    mesh_rel = ""
    if mesh_out_path is not None and len(mesh.faces) > 0:
        mesh_out_path.parent.mkdir(parents=True, exist_ok=True)
        mesh.export(mesh_out_path, file_type="stl")
        mesh_rel = str(mesh_out_path)

    thumb_rel = ""
    if thumb_out_path is not None and len(mesh.faces) > 0:
        render_three_view_thumbnail(mesh, thumb_out_path, title=part_id)
        thumb_rel = str(thumb_out_path)

    return PartAnalysis(
        part_id=part_id,
        file_name=step_path.name,
        status="ok",
        error="",
        obb_dims=[l_dim, m_dim, s_dim],
        aspect_ratios=aspect_ratios,
        lm=lm,
        ms=ms,
        ls=ls,
        fill_ratio=round(fill_ratio, 4),
        volume=round(volume, 6),
        surface_area=round(surface_area, 6),
        sphericity=round(sphericity, 4),
        solid_count=solid_count,
        face_count=face_count,
        edge_count=edge_count,
        face_type_hist=face_type_hist,
        face_area_hist={k: round(v, 5) for k, v in face_area_hist.items()},
        rule_features=rule_features,
        shape_vec=shape_vec.tolist(),
        feature_vec=feature_vec.tolist(),
        mesh_path=mesh_rel,
        thumb_path=thumb_rel,
    )
