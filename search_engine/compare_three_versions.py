"""Same-machine old-300 V0.1 / new-2000 V0.1 / new-2000 V0.2 comparison.

Both candidate caches must contain library parts only. Queries are external
cached exam parts. Reject leakage before searching. Categories are proxy labels.
"""
import argparse
import csv
import json
import platform
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from search_engine.searcher import CADMultiModalSearcher
from search_engine.contour_reranker_v02 import ContourCache

def compare(old_cache, new_cache, query_cache, queries_csv, exam_manifest, out_dir):
    with Path(exam_manifest).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    # Accept documented project file column names, never infer IDs from row numbers.
    def file_id(row):
        for key in ('file', '文件名', 'file_name', 'part_id'):
            if row.get(key): return Path(row[key]).stem
        raise ValueError('Manifest requires file/文件名/file_name/part_id column')
    exam_ids = {file_id(r) for r in rows}
    if len(exam_ids) != 200:
        raise ValueError('Expected exactly 200 distinct exam IDs')
    with Path(queries_csv).open(encoding='utf-8-sig', newline='') as f:
        queries = [file_id(r) for r in csv.DictReader(f)]
    if not queries or len(set(queries)) != len(queries) or not set(queries) <= exam_ids:
        raise ValueError('Queries must be unique and belong to exam manifest')
    # Query features are arrays only. Never build a searchable exam FAISS index.
    query_root = Path(query_cache)/'index'
    query_metas = json.loads((query_root/'parts_meta.json').read_text(encoding='utf-8'))
    query_shapes = np.load(query_root/'shape_vectors.npy',allow_pickle=False)
    query_features = np.load(query_root/'feature_vectors.npy',allow_pickle=False)
    query_indices = {m['part_id']:i for i,m in enumerate(query_metas)}
    configs = [('旧300库V0.1', old_cache, 'v01', 300),
               ('新2000库V0.1', new_cache, 'v01', 2000),
               ('新2000库V0.2', new_cache, 'v02', 2000)]
    summaries, details = [], []
    for label, cache, version, expected in configs:
        s = CADMultiModalSearcher(Path(cache))
        if len(s.metas) != expected:
            raise ValueError(f'{label}: expected {expected} candidates, found {len(s.metas)}')
        if exam_ids & set(s.id_to_idx):
            raise ValueError(f'{label}: exam candidate leakage detected')
        exam_hashes = {r.get('sha','').lower() for r in rows} - {''}
        if exam_hashes & {m.get('source_sha256','').lower() for m in s.metas}:
            raise ValueError(f'{label}: exam SHA leakage detected')
        if version == 'v02': s.contours = ContourCache(s.cache_dir, s.metas)
        times, h1, h5 = [], 0, 0
        for qid in queries:
            idx = query_indices[qid]
            meta = dict(query_metas[idx])
            mesh = str(Path(query_cache)/meta['mesh_rel'])
            q = SimpleNamespace(shape_vec=query_shapes[idx],
                feature_vec=query_features[idx], mesh_path=mesh,
                to_meta_dict=lambda m=meta: dict(m))
            response = s.search(query_analysis=q, version=version, top_k=10)
            times.append(response['latency_ms'])
            found = response['results']
            h1 += bool(found and found[0]['category'] == meta['category'])
            h5 += any(r['category'] == meta['category'] for r in found[:5])
            for r in found:
                details.append(dict(run=label, query_id=qid, candidate=r['part_id'],
                    rank=r['rank'], score=r['total_score'], elapsed_ms=response['latency_ms']))
        summaries.append(dict(run=label, candidates=expected, queries=len(queries),
            top1_category_proxy=h1/len(queries), top5_category_proxy=h5/len(queries),
            mean_ms=float(np.mean(times)), p95_ms=float(np.percentile(times,95)),
            machine=platform.platform(), note='同类代理指标，非人工相关性准确率；含上传件采样，不含STEP解析'))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [('three_way_summary.csv',summaries),('three_way_details.csv',details)]:
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return summaries

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    for key in ('old-cache','new-cache','query-cache','queries-csv','exam-manifest','out-dir'):
        p.add_argument('--'+key,required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(compare(**vars(a)),ensure_ascii=False,indent=2))
