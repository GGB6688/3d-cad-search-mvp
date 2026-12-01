"""Self-retrieval utilities for BRepNet face embeddings."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np


@dataclass(frozen=True)
class RetrievalResult:
    rank: int
    name: str
    score: float
    is_self: bool


@dataclass(frozen=True)
class QueryEvaluation:
    query_name: str
    face_count: int
    selected_face_count: int
    self_rank: int
    self_score: float
    top1_hit: bool
    top_k: tuple[RetrievalResult, ...]


@dataclass(frozen=True)
class EvaluationSummary:
    query_count: int
    top1_hits: int
    top1_rate: float
    mean_self_rank: float
    queries: tuple[QueryEvaluation, ...]


def load_embeddings(path: str | Path) -> np.ndarray:
    """Load a BRepNet ``.embeddings`` file as ``faces x features``."""
    embeddings = np.loadtxt(Path(path), dtype=float)
    return np.atleast_2d(embeddings)


def directed_face_set_score(query: np.ndarray, target: np.ndarray) -> float:
    """Return the official notebook's directed query-to-target score."""
    query = np.asarray(query, dtype=float)
    target = np.asarray(target, dtype=float)
    if query.ndim != 2 or target.ndim != 2:
        raise ValueError("query and target embeddings must be two-dimensional")
    if query.shape[1] != target.shape[1]:
        raise ValueError("query and target feature dimensions must match")
    if query.shape[0] == 0 or target.shape[0] == 0:
        raise ValueError("query and target must contain at least one face")

    pairwise_distances = np.linalg.norm(
        query[:, np.newaxis, :] - target[np.newaxis, :, :], axis=2
    )
    return float(np.min(pairwise_distances, axis=1).sum())


def load_embedding_directory(directory: str | Path) -> dict[str, np.ndarray]:
    """Load all ``*.embeddings`` files from a directory by file stem."""
    directory = Path(directory)
    return {
        path.stem: load_embeddings(path)
        for path in sorted(directory.glob("*.embeddings"), key=lambda item: item.name)
    }


def parse_face_indices(spec: str, face_count: int) -> list[int]:
    """Parse ``all`` or a comma-separated list of zero-based face indices."""
    if face_count <= 0:
        raise ValueError("face_count must be positive")
    if spec.strip().lower() == "all":
        return list(range(face_count))

    parts = [part.strip() for part in spec.split(",") if part.strip()]
    if not parts:
        raise ValueError("face selection must not be empty")
    try:
        indices = [int(part) for part in parts]
    except ValueError as error:
        raise ValueError("face selection must contain integer indices") from error
    if len(indices) != len(set(indices)):
        raise ValueError("face selection contains duplicate indices")
    if any(index < 0 or index >= face_count for index in indices):
        raise ValueError(f"face index out of range for {face_count} faces")
    return indices


def rank_candidates(
    dataset: Mapping[str, np.ndarray],
    query_name: str,
    *,
    top_k: int | None = None,
    face_indices: Sequence[int] | None = None,
) -> list[RetrievalResult]:
    """Rank candidate solids using the official directed face-set score."""
    if query_name not in dataset:
        raise KeyError(f"query {query_name!r} was not found")
    query = np.asarray(dataset[query_name], dtype=float)
    if face_indices is not None:
        query = query[list(face_indices)]

    scored = [
        (name, directed_face_set_score(query, target))
        for name, target in dataset.items()
    ]
    scored.sort(key=lambda item: (item[1], item[0]))
    if top_k is not None:
        scored = scored[:top_k]

    return [
        RetrievalResult(rank=index, name=name, score=score, is_self=name == query_name)
        for index, (name, score) in enumerate(scored, start=1)
    ]


def evaluate_self_retrieval(
    dataset: Mapping[str, np.ndarray],
    *,
    face_spec: str = "all",
    top_k: int = 5,
) -> EvaluationSummary:
    """Use every solid as a query and summarize whether it retrieves itself."""
    if not dataset:
        raise ValueError("embedding dataset is empty")

    query_evaluations: list[QueryEvaluation] = []
    for query_name in sorted(dataset):
        face_count = int(np.asarray(dataset[query_name]).shape[0])
        face_indices = parse_face_indices(face_spec, face_count)
        full_ranking = rank_candidates(
            dataset, query_name, face_indices=face_indices
        )
        self_result = next(item for item in full_ranking if item.is_self)
        query_evaluations.append(
            QueryEvaluation(
                query_name=query_name,
                face_count=face_count,
                selected_face_count=len(face_indices),
                self_rank=self_result.rank,
                self_score=self_result.score,
                top1_hit=self_result.rank == 1,
                top_k=tuple(full_ranking[:top_k]),
            )
        )

    top1_hits = sum(item.top1_hit for item in query_evaluations)
    return EvaluationSummary(
        query_count=len(query_evaluations),
        top1_hits=top1_hits,
        top1_rate=top1_hits / len(query_evaluations),
        mean_self_rank=float(
            np.mean([item.self_rank for item in query_evaluations])
        ),
        queries=tuple(query_evaluations),
    )


def write_evaluation_outputs(
    summary: EvaluationSummary, output_dir: str | Path
) -> dict[str, Path]:
    """Write the evaluation summary as JSON and two analysis-ready CSV files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": output_dir / "summary.json",
        "queries_csv": output_dir / "query_summary.csv",
        "top_k_csv": output_dir / "top_k.csv",
    }

    paths["json"].write_text(
        json.dumps(asdict(summary), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    with paths["queries_csv"].open("w", encoding="utf-8-sig", newline="") as file:
        fieldnames = [
            "query_name",
            "face_count",
            "selected_face_count",
            "self_rank",
            "self_score",
            "top1_hit",
        ]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for query in summary.queries:
            writer.writerow({name: getattr(query, name) for name in fieldnames})

    with paths["top_k_csv"].open("w", encoding="utf-8-sig", newline="") as file:
        fieldnames = [
            "query_name",
            "rank",
            "candidate_name",
            "score",
            "is_self",
        ]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for query in summary.queries:
            for result in query.top_k:
                writer.writerow(
                    {
                        "query_name": query.query_name,
                        "rank": result.rank,
                        "candidate_name": result.name,
                        "score": result.score,
                        "is_self": result.is_self,
                    }
                )

    return paths


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate whether BRepNet embedding files retrieve themselves."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    evaluate_parser = subparsers.add_parser(
        "evaluate", help="Evaluate every .embeddings file as a query."
    )
    evaluate_parser.add_argument("--embeddings-dir", type=Path, required=True)
    evaluate_parser.add_argument("--output-dir", type=Path, required=True)
    evaluate_parser.add_argument("--faces", default="all")
    evaluate_parser.add_argument("--top-k", type=int, default=5)

    demo_parser = subparsers.add_parser(
        "demo", help="Generate deterministic synthetic embeddings and evaluate them."
    )
    demo_parser.add_argument("--output-dir", type=Path, required=True)
    demo_parser.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args(argv)
    if args.top_k <= 0:
        parser.error("--top-k must be positive")

    if args.command == "demo":
        embeddings_dir = args.output_dir / "embeddings"
        embeddings_dir.mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(20260902)
        names = [
            "bracket_A",
            "bracket_B",
            "cover_A",
            "flange_A",
            "housing_A",
            "shaft_A",
        ]
        for index, name in enumerate(names):
            face_count = 4 + index % 3
            embeddings = rng.normal(
                loc=index * 3.0, scale=0.35, size=(face_count, 16)
            )
            np.savetxt(embeddings_dir / f"{name}.embeddings", embeddings)
        output_dir = args.output_dir / "results"
        face_spec = "all"
    else:
        embeddings_dir = args.embeddings_dir
        output_dir = args.output_dir
        face_spec = args.faces

    dataset = load_embedding_directory(embeddings_dir)
    if not dataset:
        parser.error(f"no .embeddings files found in {embeddings_dir}")
    summary = evaluate_self_retrieval(
        dataset, face_spec=face_spec, top_k=args.top_k
    )
    write_evaluation_outputs(summary, output_dir)

    print(f"Queries: {summary.query_count}")
    print(f"Top-1 hits: {summary.top1_hits}/{summary.query_count}")
    print(f"Top-1 rate: {summary.top1_rate:.2%}")
    print(f"Mean self rank: {summary.mean_self_rank:.3f}")
    print(f"Results: {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
