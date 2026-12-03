"""Pose, persisted cache, API wiring and uploaded STEP integration checks."""
import io
import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from search_engine.contour_reranker_v02 import align, distance_aligned, ContourCache
from search_engine.searcher import CADMultiModalSearcher

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get('CAD_CACHE_DIR', str(ROOT/'data_cache')))

class ContourTests(unittest.TestCase):
    def test_rotation_scale_translation(self):
        rng = np.random.default_rng(8)
        p = rng.normal(size=(128, 3)) * [3, 2, 1]
        rotation, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        self.assertLess(distance_aligned(align(p), align(p @ rotation * 4 + 12)), 1e-10)

    def test_reflection_not_automatically_equivalent(self):
        p = np.random.default_rng(9).normal(size=(128, 3)) * [3, 2, 1]
        self.assertGreater(distance_aligned(align(p), align(p * [-1, 1, 1])), .001)

    def test_cached_query_never_samples_mesh(self):
        s = CADMultiModalSearcher(CACHE)
        s.contours = ContourCache(s.cache_dir, s.metas)
        with patch.object(s.contours, 'rerank', wraps=s.contours.rerank) as rerank, patch('search_engine.contour_reranker_v02.sample_mesh', side_effect=AssertionError('sampled')):
            out = s.search(query_part_id=s.metas[0]['part_id'], version='v02', top_k=10)
        self.assertEqual(len(rerank.call_args.args[2]), 30)
        self.assertEqual(len(out['results']), 10)
        self.assertTrue(all('contour' in r['sub_scores'] for r in out['results']))
        self.assertFalse(any(r['is_self'] for r in out['results']))

    def test_baseline_does_not_need_contour_cache(self):
        s = CADMultiModalSearcher(CACHE)
        with patch('search_engine.searcher.ContourCache', side_effect=AssertionError('loaded')):
            out = s.search(query_part_id=s.metas[0]['part_id'], version='v01')
        self.assertEqual(out['retrieval_version'], 'v01')

    def test_uploaded_step_route(self):
        # Create a genuine STEP solid and pass it through the actual upload route.
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
        from fastapi import UploadFile
        from backend.app import search_by_upload, search_by_id, SearchRequest
        with tempfile.TemporaryDirectory(dir=CACHE) as td:
            path = Path(td)/'box.stp'
            writer = STEPControl_Writer()
            writer.Transfer(BRepPrimAPI_MakeBox(2., 3., 4.).Shape(), STEPControl_AsIs)
            writer.Write(str(path))
            response = search_by_upload(
                file=UploadFile(filename='box.stp', file=io.BytesIO(path.read_bytes())),
                w_shape=.5, w_feature=.3, w_size=.2, size_mode='scale_invariant',
                size_tolerance_pct=None, category_filter=None, subset_filter=None,
                top_k=5, version='v02')
        self.assertEqual(len(response['results']), 5)
        self.assertEqual(response['retrieval_version'], 'v02')
        self.assertTrue(all('contour' in r['sub_scores'] for r in response['results']))
        pid = json.loads((CACHE/'index/parts_meta.json').read_text(encoding='utf-8'))[0]['part_id']
        result = search_by_id(SearchRequest(query_part_id=pid, version='v02'))
        self.assertEqual(result['retrieval_version'], 'v02')

    def test_lifespan_allows_v01_when_contour_missing(self):
        import asyncio
        from fastapi import HTTPException
        import backend.app as app_mod

        async def _enter():
            async with app_mod.lifespan(app_mod.app):
                pass

        with patch('backend.app.ContourCache', side_effect=FileNotFoundError('missing contour_v02')):
            asyncio.run(_enter())
        pid = json.loads((CACHE/'index/parts_meta.json').read_text(encoding='utf-8'))[0]['part_id']
        app_mod.get_searcher().contours = None
        v01 = app_mod.search_by_id(app_mod.SearchRequest(query_part_id=pid, version='v01'))
        self.assertEqual(v01['retrieval_version'], 'v01')
        with patch('search_engine.searcher.ContourCache', side_effect=FileNotFoundError('missing contour_v02')):
            with self.assertRaises(HTTPException) as ctx:
                app_mod.search_by_id(app_mod.SearchRequest(query_part_id=pid, version='v02'))
            self.assertEqual(ctx.exception.status_code, 503)

if __name__ == '__main__':
    unittest.main()
