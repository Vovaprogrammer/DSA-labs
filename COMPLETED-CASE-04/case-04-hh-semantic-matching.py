#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ДЗ 4. Семантический подбор резюме и вакансий (кейс hh.ru).

Данные: python scripts/generate_data.py --variant N --only embeddings
Запуск: python COMPLETED-CASE-04/case-04-hh-semantic-matching.py --variant N
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import random
from pathlib import Path

import numpy as np

K = 10


def read_embeddings(path: Path) -> tuple[list[str], np.ndarray]:
    """Прочитать идентификаторы и координаты векторов из CSV."""
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        rows = list(reader)
    ids = [row[0] for row in rows]
    vectors = np.array([row[1:] for row in rows], dtype=float)
    return ids, vectors


def cosine_similarity(query: np.ndarray, vectors: np.ndarray) -> np.ndarray:
    """Косинусная близость запроса к одному или нескольким ненулевым векторам."""
    dots = np.einsum("...i,i->...", vectors, query)
    norms = np.linalg.norm(vectors, axis=-1) * np.linalg.norm(query)
    return dots / norms


def exact_top_k(query: np.ndarray, base: np.ndarray, k: int) -> list[int]:
    """Линейный скан с отбором k лучших индексов в минимальной куче."""
    if k <= 0 or len(base) == 0:
        return []

    scores = cosine_similarity(query, base)
    best: list[tuple[float, int]] = []
    for index, score in enumerate(scores):
        item = (float(score), -index)
        if len(best) < k:
            heapq.heappush(best, item)
        elif item > best[0]:
            heapq.heapreplace(best, item)
    return [-index for _score, index in sorted(best, reverse=True)]


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def reference_cosine(query: np.ndarray, vector: np.ndarray) -> float:
    """Независимый эталон косинусной близости на math.fsum."""
    dot = math.fsum(float(x) * float(y) for x, y in zip(query, vector))
    return dot / (math.hypot(*query) * math.hypot(*vector))


def self_check_exact(seed: int) -> None:
    query = np.array([1.0, 0.0])
    base = np.array([[2.0, 0.0], [0.0, 3.0], [-4.0, 0.0], [2.0, 0.0]])
    expect(np.allclose(cosine_similarity(query, base), [1, 0, -1, 1]), "Косинус")
    expect(exact_top_k(query, base[:1], 1) == [0], "Одна вакансия")
    expect(exact_top_k(query, base, 10) == [0, 3, 1, 2], "k больше базы")
    expect(exact_top_k(query, base, 2) == [0, 3], "Равные оценки")
    expect(exact_top_k(query, base, 0) == [], "k = 0")
    expect(exact_top_k(query, base[:0], 10) == [], "Пустая база")

    rng = random.Random(seed)
    for _ in range(200):
        size = rng.randint(1, 40)
        dim = rng.randint(2, 24)
        base = np.array([[rng.gauss(0, 1) for _ in range(dim)] for _ in range(size)])
        query = np.array([rng.gauss(0, 1) for _ in range(dim)])
        k = rng.randint(1, size + 2)
        reference = sorted(
            range(size), key=lambda i: (-reference_cosine(query, base[i]), i)
        )
        expect(exact_top_k(query, base, k) == reference[:k], "Сверка с эталоном")
    print("self_check_exact: OK")


def check_ground_truth(
    answers: list[list[int]], resume_ids: list[str], vacancy_ids: list[str], matches: dict
) -> None:
    """Проверить долю результатов точного поиска из кластера своего резюме."""
    relevant = 0
    total = 0
    fully_relevant = 0
    for resume_id, answer in zip(resume_ids, answers):
        expected = set(matches[resume_id])
        hits = sum(vacancy_ids[i] in expected for i in answer)
        relevant += hits
        total += len(answer)
        fully_relevant += hits == len(answer)
    print(f"Точный поиск: {relevant}/{total} релевантных вакансий")
    print(f"Все top-{K} релевантны для {fully_relevant}/{len(resume_ids)} резюме")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", type=int, required=True)
    parser.add_argument(
        "--data", type=Path, default=Path(__file__).resolve().parents[1] / "data/generated"
    )
    args = parser.parse_args()

    manifest = json.loads((args.data / "manifest.json").read_text(encoding="utf-8"))
    if manifest["variant"] != args.variant or "embeddings" not in manifest["sets"]:
        parser.error("Сгенерируйте embeddings для указанного варианта")

    resume_ids, resumes = read_embeddings(args.data / "embeddings_resumes.csv")
    vacancy_ids, vacancies = read_embeddings(args.data / "embeddings_vacancies.csv")
    truth = json.loads(
        (args.data / "embeddings_ground_truth.json").read_text(encoding="utf-8")
    )
    matches = truth["matches"]

    print(f"Резюме: {len(resume_ids)}, вакансии: {len(vacancy_ids)}")
    print(f"Размерность: {resumes.shape[1]}, профессий: {truth['k']}")
    print(f"Эталонных списков: {len(matches)}")
    sizes = [len(ids) for ids in matches.values()]
    print(f"Релевантных вакансий на резюме: {min(sizes)}–{max(sizes)}")

    self_check_exact(30 + args.variant)
    exact_answers = [exact_top_k(query, vacancies, K) for query in resumes]
    check_ground_truth(exact_answers, resume_ids, vacancy_ids, matches)


if __name__ == "__main__":
    main()
