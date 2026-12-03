"""Read the supplied v2 ZIP into retrieval caches without changing its sources.

This is the search integration adapter, not the member-1 sampling/expansion
script. Library candidates and external exam query arrays stay separate.
"""
import argparse
import csv
import hashlib
import io
import json
import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
import faiss
from cad_core.step_analyzer import analyze_step_file
from search_engine.contour_reranker_v02 import build_cache

def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def worker(task):
    archive, entry, row, folder, thumbs = task
    folder = Path(folder)
    pid = Path(row['文件名']).stem
    temporary = folder/'scratch'/row['文件名']
    with zipfile.ZipFile(archive) as z:
        raw = z.read(entry)
    temporary.write_bytes(raw)
    try:
        analysis = analyze_step_file(temporary, pid, folder/'meshes'/f'{pid}.stl',
            folder/'thumbs'/f'{pid}.png' if thumbs else None)
        if analysis.status != 'ok':
            raise ValueError(f'{pid}: {analysis.error}')
        meta = analysis.to_meta_dict()
        meta.update(mesh_path='', thumb_path='', mesh_rel=f'meshes/{pid}.stl',
            thumb_rel=f'thumbs/{pid}.png' if thumbs else '',
            category=row['零件大类'], subset=row['所属集合'],
            subset_cn='检索库' if row['所属集合']=='library' else '外部考试查询',
            is_eval_50=row['所属集合']=='exam', source_sha256=row['SHA256'])
        return meta, analysis.shape_vec, analysis.feature_vec
    finally:
        temporary.unlink(missing_ok=True)

def write_cache(folder, results, candidate):
    folder = Path(folder)
    target=folder/'index'
    target.mkdir(exist_ok=True)
    ordered=sorted(results,key=lambda r:r[0]['part_id'])
    metas=[r[0] for r in ordered]
    shape=np.asarray([r[1] for r in ordered],dtype=np.float32)
    feature=np.asarray([r[2] for r in ordered],dtype=np.float32)
    (target/'parts_meta.json').write_text(json.dumps(metas,ensure_ascii=False),encoding='utf-8')
    np.save(target/'shape_vectors.npy',shape)
    np.save(target/'feature_vectors.npy',feature)
    if candidate:
        for name, vec in [('shape',shape),('feature',feature)]:
            index=faiss.IndexFlatIP(vec.shape[1]); index.add(vec)
            (target/f'{name}.faiss').write_bytes(faiss.serialize_index(index).tobytes())
        (target/'build_stats.json').write_text(json.dumps(dict(indexed_ok=len(metas),
            index_version='library_v2_ocp_faiss',failed_count=0)),encoding='utf-8')
    else:
        # Exam arrays are a query source, never a searchable candidate index.
        assert not list(target.glob('*.faiss'))
    return metas

def prepare(archive, out, old_manifest, queries_csv, workers=4, thumbnails=True):
    archive, out = Path(archive).resolve(), Path(out).resolve()
    if out.exists():
        raise ValueError('Output exists; choose a fresh cache folder, do not overwrite')
    old_ids={Path(r['文件名']).stem for r in read_csv(old_manifest)}
    queries=read_csv(queries_csv)
    query_ids={Path(r['file']).stem for r in queries}
    with zipfile.ZipFile(archive) as z:
        manifest=next(n for n in z.namelist() if n.endswith('/子集清单.csv'))
        prefix=manifest.rsplit('/',1)[0]
        rows=list(csv.DictReader(io.StringIO(z.read(manifest).decode('utf-8-sig'))))
        groups={key:[r for r in rows if r['所属集合']==key] for key in ('library','exam','debug')}
        for key,n in [('library',2000),('exam',200),('debug',61)]:
            if len(groups[key])!=n: raise ValueError(f'{key} count is not {n}')
        names={k:{r['文件名'] for r in v} for k,v in groups.items()}
        hashes={k:{r['SHA256'].lower() for r in v} for k,v in groups.items()}
        for a,b in [('library','exam'),('library','debug'),('debug','exam')]:
            if names[a]&names[b] or hashes[a]&hashes[b]: raise ValueError('Dataset overlap')
        if len(old_ids)!=300 or not old_ids<={Path(n).stem for n in names['library']}:
            raise ValueError('Original 300 library items are missing')
        if len(query_ids)!=50 or not query_ids<={Path(n).stem for n in names['exam']}:
            raise ValueError('Expected 50 distinct exam queries')
        for row in rows:
            entry=f"{prefix}/{row['所属集合']}/{row['文件名']}"
            if hashlib.sha256(z.read(entry)).hexdigest()!=row['SHA256'].lower():
                raise ValueError(f"Content digest mismatch: {row['文件名']}")
        query_sha={Path(r['文件名']).stem:r['SHA256'].lower() for r in groups['exam']}
        for q in queries:
            if q.get('sha') and q['sha'].lower()!=query_sha[Path(q['file']).stem]:
                raise ValueError('Frozen query SHA mismatch')
    out.mkdir(parents=True)
    plan=[(r,out/'library2000') for r in groups['library']]
    plan += [(r,out/'exam_queries') for r in groups['exam'] if Path(r['文件名']).stem in query_ids]
    for sub in ('library2000','exam_queries'):
        for f in ('scratch','meshes','thumbs'):(out/sub/f).mkdir(parents=True)
    results={'library':[],'exam':[]}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs={pool.submit(worker,(str(archive),f"{prefix}/{r['所属集合']}/{r['文件名']}",r,str(folder),thumbnails)):r for r,folder in plan}
        for count, future in enumerate(as_completed(jobs),1):
            row=jobs[future]
            results[row['所属集合']].append(future.result())
            if count%100==0 or count==len(plan): print(f'Parsed {count}/{len(plan)}',flush=True)
    write_cache(out/'library2000',results['library'],True)
    write_cache(out/'exam_queries',results['exam'],False)
    old_results=[r for r in results['library'] if r[0]['part_id'] in old_ids]
    (out/'old300').mkdir()
    write_cache(out/'old300',old_results,True)
    # Reuse the identical newly parsed geometries in the old300 baseline.
    for folder in ('meshes','thumbs'):
        (out/'old300'/folder).mkdir()
        for pid in old_ids:
            suffix='.stl' if folder=='meshes' else '.png'
            src=out/'library2000'/folder/(pid+suffix)
            if src.exists(): shutil.copyfile(src,out/'old300'/folder/src.name)
    build_cache(out/'library2000')
    for sub in ('library2000','exam_queries'):(out/sub/'scratch').rmdir()
    with (out/'exam_manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['file','sha']);w.writeheader()
        w.writerows({'file':r['文件名'],'sha':r['SHA256']} for r in groups['exam'])
    audit=dict(counts={k:len(v) for k,v in groups.items()},sha_checked=len(rows),
        query_count=len(query_ids),exam_in_candidates=0,debug_in_candidates=0,
        original300_retained=len(old_results),candidate_cache='library2000',
        exam_query_faiss_created=False)
    (out/'input_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    return audit

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('archive','out','old-manifest','queries-csv'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--no-thumbs',action='store_true')
    a=p.parse_args()
    print(json.dumps(prepare(a.archive,a.out,a.old_manifest,a.queries_csv,a.workers,not a.no_thumbs),ensure_ascii=False,indent=2))
