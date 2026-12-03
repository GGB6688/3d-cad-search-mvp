"""128-point surface cache and PCA-aligned symmetric Chamfer reranking."""
from pathlib import Path
import hashlib
import itertools
import json
import numpy as np
from scipy.spatial import cKDTree
import trimesh

POINTS = 128
SEED = 1701

def sample_mesh(path):
    mesh = trimesh.load_mesh(str(path), force='mesh')
    if not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError(f'Invalid mesh: {path}')
    points, _ = trimesh.sample.sample_surface(mesh, POINTS, seed=SEED)
    return np.asarray(points, dtype=np.float64)

def align(points):
    p = np.asarray(points, dtype=np.float64)
    if p.shape != (POINTS, 3) or not np.isfinite(p).all():
        raise ValueError('Expected 128 finite 3D surface points')
    p = p - p.mean(axis=0)
    radius = np.linalg.norm(p, axis=1).max()
    if radius <= 1e-12:
        raise ValueError('Degenerate cloud')
    p /= radius
    vals, axes = np.linalg.eigh(p.T @ p)
    axes = axes[:, np.argsort(vals)[::-1]]
    # Keep the PCA frame right-handed; never admit mirror reflections.
    if np.linalg.det(axes) < 0:
        axes[:, -1] *= -1
    return p @ axes

def distance_aligned(q, c):
    best = float('inf')
    for signs in itertools.product((-1, 1), repeat=3):
        if np.prod(signs) != 1:
            continue
        r = c * np.asarray(signs)
        d = (cKDTree(r).query(q)[0].mean() + cKDTree(q).query(r)[0].mean()) / 2
        best = min(best, float(d))
    return best

def build_cache(cache_dir):
    """Offline command; digest links each saved cloud to its exact STL bytes."""
    root = Path(cache_dir)
    metas = json.loads((root / 'index/parts_meta.json').read_text(encoding='utf-8'))
    ids, clouds, hashes = [], [], []
    for m in metas:
        path = root / m['mesh_rel']
        clouds.append(sample_mesh(path))
        ids.append(m['part_id'])
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
    out = root / 'contour_v02'
    out.mkdir(exist_ok=True)
    np.save(out / 'points.npy', np.asarray(clouds))
    (out / 'manifest.json').write_text(json.dumps(dict(ids=ids, hashes=hashes,
        points=POINTS, seed=SEED, schema=1)), encoding='utf-8')
    return len(ids)

class ContourCache:
    def __init__(self, cache_dir, metas):
        root = Path(cache_dir)
        folder = root / 'contour_v02'
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        if manifest.get('schema') != 1 or manifest.get('points') != POINTS:
            raise ValueError('Unsupported contour cache; rebuild it')
        ids = manifest['ids']
        if len(set(ids)) != len(ids) or set(ids) != {m['part_id'] for m in metas}:
            raise ValueError('Contour cache IDs do not match index; rebuild it')
        points = np.load(folder / 'points.npy', allow_pickle=False)
        if points.shape != (len(ids), POINTS, 3):
            raise ValueError('Contour cache shape mismatch')
        actual = {pid: h for pid, h in zip(ids, manifest['hashes'])}
        for m in metas:
            if hashlib.sha256((root / m['mesh_rel']).read_bytes()).hexdigest() != actual[m['part_id']]:
                raise ValueError('Contour mesh digest mismatch; rebuild cache')
        self.clouds = {pid: align(p) for pid, p in zip(ids, points)}

    def rerank(self, query_id, query_mesh, rows, weight=.25, tau=.5):
        if query_id is not None:
            q = self.clouds[query_id]
        else:
            q = align(sample_mesh(query_mesh))
        for row in rows:
            d = distance_aligned(q, self.clouds[row['part_id']])
            base = row['total_score']
            geometry = float(np.exp(-d / tau))
            row['baseline_score'] = base
            row['contour_distance'] = d
            row['sub_scores']['contour'] = round(geometry, 6)
            row['total_score'] = round((1-weight)*base + weight*geometry, 6)
        return sorted(rows, key=lambda r: (-r['total_score'], r['part_id']))

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache-dir', type=Path, required=True)
    args = parser.parse_args()
    print('Cached clouds:', build_cache(args.cache_dir))
