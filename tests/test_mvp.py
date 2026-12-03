"""End-to-end verification tests for mvp_app (zero external test dependencies)."""

from __future__ import annotations

import io
import json
import tempfile
import sys
import unittest
from pathlib import Path

from fastapi import UploadFile

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MVP_ROOT = Path(__file__).resolve().parents[1]
if str(MVP_ROOT) not in sys.path:
    sys.path.insert(0, str(MVP_ROOT))

from backend.app import (
    CACHE_DIR,
    FRONTEND_DIR,
    VENDOR_DIR,
    SearchRequest,
    index,
    list_parts,
    search_by_id,
    search_by_upload,
    stats,
)


class MVPAppTests(unittest.TestCase):
    def test_frontend_and_vendor_assets(self) -> None:
        html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("三维 CAD 多模态智能检索", html)
        self.assertNotIn("库内选取 (561)", html)
        self.assertIn("subset_key_counts", html)
        self.assertIn("MVP v0.2", html)
        self.assertIn("如 00000339", html)
        self.assertNotIn("00031561", html)
        self.assertIn("library 2,000 件", html)
        resp = index()
        self.assertTrue(Path(resp.path).exists())

        for js_file in ("three.min.js", "OrbitControls.js", "STLLoader.js"):
            p = VENDOR_DIR / js_file
            self.assertTrue(p.exists(), msg=f"Missing {js_file}")
            self.assertGreater(p.stat().st_size, 1000)

    def test_stats_and_parts_listing(self) -> None:
        data = stats()
        metas = json.loads((CACHE_DIR/'index/parts_meta.json').read_text(encoding='utf-8'))
        self.assertEqual(data["total_indexed"], len(metas))
        self.assertEqual(data["subset_key_counts"].get("library"), len(metas))
        example = list_parts(q="00000339", limit=5)
        self.assertGreaterEqual(example["count"], 1)
        eval_count = sum(bool(m.get('is_eval_50')) for m in metas)
        self.assertEqual(data["eval_50_count"], eval_count)

        p = list_parts(only_eval_50=True, limit=100)
        self.assertEqual(p["count"], min(eval_count, 100))

    def test_search_weights_and_modes(self) -> None:
        pid = list_parts(limit=1)['items'][0]['part_id']
        d1 = search_by_id(
            SearchRequest(
                query_part_id=pid,
                w_shape=0.9,
                w_feature=0.05,
                w_size=0.05,
                size_mode="scale_invariant",
                exclude_self=True,
                top_k=5,
            )
        )
        self.assertEqual(len(d1["results"]), 5)
        self.assertFalse(any(item["part_id"] == pid for item in d1["results"]))

        d2 = search_by_id(
            SearchRequest(
                query_part_id=pid,
                w_shape=0.3,
                w_feature=0.2,
                w_size=0.5,
                size_mode="strict",
                size_tolerance_pct=25,
                exclude_self=True,
                top_k=5,
            )
        )
        self.assertGreaterEqual(len(d2["results"]), 1)

    def test_upload_real_step_file(self) -> None:
        sample_stp = PROJECT_ROOT / "⑤子集构建_交付" / "调试" / "00002150.stp"
        if sample_stp.exists():
            raw = sample_stp.read_bytes()
        else:
            # Portable fallback: generated STEP fixture, never checked into Git.
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
            from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
            with tempfile.TemporaryDirectory(dir=CACHE_DIR) as td:
                path = Path(td)/'fixture.stp'
                writer = STEPControl_Writer()
                writer.Transfer(BRepPrimAPI_MakeBox(2., 3., 4.).Shape(), STEPControl_AsIs)
                writer.Write(str(path))
                raw = path.read_bytes()
        upload = UploadFile(filename="00002150.stp", file=io.BytesIO(raw))
        body = search_by_upload(
            file=upload,
            w_shape=50,
            w_feature=30,
            w_size=20,
            top_k=6,
        )
        self.assertEqual(len(body["results"]), 6)
        mesh_url = body["query_summary"]["mesh_url"]
        self.assertTrue(mesh_url.startswith("/api/cache/uploads/") and mesh_url.endswith(".stl"))
        mesh_file = CACHE_DIR / mesh_url.removeprefix("/api/cache/")
        self.assertTrue(mesh_file.exists())
        self.assertGreater(mesh_file.stat().st_size, 500)


if __name__ == "__main__":
    unittest.main()
