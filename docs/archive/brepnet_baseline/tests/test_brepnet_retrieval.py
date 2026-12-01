import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from brepnet_retrieval import (
    directed_face_set_score,
    evaluate_self_retrieval,
    load_embedding_directory,
    load_embeddings,
    parse_face_indices,
    rank_candidates,
    write_evaluation_outputs,
)


class LoadEmbeddingsTests(unittest.TestCase):
    def test_single_face_file_is_loaded_as_a_two_dimensional_matrix(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "single.embeddings"
            np.savetxt(path, np.array([[1.0, 2.0, 3.0]]))

            embeddings = load_embeddings(path)

        self.assertEqual(embeddings.shape, (1, 3))
        np.testing.assert_allclose(embeddings, [[1.0, 2.0, 3.0]])


class DirectedFaceSetScoreTests(unittest.TestCase):
    def test_score_sums_each_query_faces_nearest_target_distance(self):
        query = np.array([[0.0, 0.0], [3.0, 0.0]])
        target = np.array([[0.0, 0.0], [4.0, 0.0], [10.0, 0.0]])

        score = directed_face_set_score(query, target)

        self.assertAlmostEqual(score, 1.0)

    def test_score_rejects_mismatched_embedding_dimensions(self):
        query = np.zeros((2, 3))
        target = np.zeros((4, 2))

        with self.assertRaisesRegex(ValueError, "feature dimensions"):
            directed_face_set_score(query, target)


class RankingTests(unittest.TestCase):
    def test_candidates_are_fully_sorted_and_self_is_first_with_zero_score(self):
        dataset = {
            "far": np.array([[10.0, 0.0]]),
            "query": np.array([[0.0, 0.0], [3.0, 0.0]]),
            "near": np.array([[0.0, 0.0], [4.0, 0.0]]),
        }

        results = rank_candidates(dataset, "query", top_k=3)

        self.assertEqual([item.name for item in results], ["query", "near", "far"])
        self.assertEqual([item.rank for item in results], [1, 2, 3])
        self.assertAlmostEqual(results[0].score, 0.0)
        self.assertTrue(results[0].is_self)

    def test_directory_loader_reads_only_embedding_files_in_name_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            np.savetxt(directory / "b.embeddings", [[2.0, 2.0]])
            np.savetxt(directory / "a.embeddings", [[1.0, 1.0]])
            (directory / "notes.txt").write_text("ignore me", encoding="utf-8")

            dataset = load_embedding_directory(directory)

        self.assertEqual(list(dataset), ["a", "b"])


class FaceSelectionTests(unittest.TestCase):
    def test_all_and_comma_separated_face_selections_are_parsed(self):
        self.assertEqual(parse_face_indices("all", 3), [0, 1, 2])
        self.assertEqual(parse_face_indices("2,0", 3), [2, 0])

    def test_out_of_range_and_duplicate_faces_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "out of range"):
            parse_face_indices("3", 3)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse_face_indices("1,1", 3)


class SelfRetrievalEvaluationTests(unittest.TestCase):
    def test_evaluation_reports_top1_rate_and_each_self_rank(self):
        dataset = {
            "a": np.array([[0.0, 0.0], [0.0, 1.0]]),
            "b": np.array([[5.0, 0.0], [5.0, 1.0]]),
            "c": np.array([[10.0, 0.0], [10.0, 1.0]]),
        }

        summary = evaluate_self_retrieval(dataset, top_k=3)

        self.assertEqual(summary.query_count, 3)
        self.assertEqual(summary.top1_hits, 3)
        self.assertAlmostEqual(summary.top1_rate, 1.0)
        self.assertAlmostEqual(summary.mean_self_rank, 1.0)
        self.assertEqual([item.self_rank for item in summary.queries], [1, 1, 1])

    def test_evaluation_outputs_include_machine_and_table_formats(self):
        dataset = {
            "a": np.array([[0.0, 0.0]]),
            "b": np.array([[2.0, 0.0]]),
        }
        summary = evaluate_self_retrieval(dataset, top_k=2)

        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            paths = write_evaluation_outputs(summary, output_dir)
            payload = json.loads(paths["json"].read_text(encoding="utf-8"))
            with paths["queries_csv"].open(encoding="utf-8-sig", newline="") as file:
                query_rows = list(csv.DictReader(file))
            with paths["top_k_csv"].open(encoding="utf-8-sig", newline="") as file:
                top_k_rows = list(csv.DictReader(file))

        self.assertEqual(payload["query_count"], 2)
        self.assertEqual(len(query_rows), 2)
        self.assertEqual(len(top_k_rows), 4)
        self.assertEqual(query_rows[0]["query_name"], "a")
        self.assertEqual(top_k_rows[0]["candidate_name"], "a")


class CommandLineTests(unittest.TestCase):
    def test_demo_command_creates_embeddings_and_a_complete_evaluation(self):
        script = Path(__file__).resolve().parents[1] / "brepnet_retrieval.py"
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "demo_output"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "demo",
                    "--output-dir",
                    str(output_dir),
                    "--top-k",
                    "3",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            summary = json.loads(
                (output_dir / "results" / "summary.json").read_text(encoding="utf-8")
            )
            embedding_files = list((output_dir / "embeddings").glob("*.embeddings"))

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Top-1 rate: 100.00%", completed.stdout)
        self.assertEqual(len(embedding_files), 6)
        self.assertEqual(summary["query_count"], 6)
        self.assertEqual(summary["top1_hits"], 6)


if __name__ == "__main__":
    unittest.main()
