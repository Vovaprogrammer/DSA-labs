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


def random_hyperplanes(m: int, dim: int, rng: random.Random) -> np.ndarray:
    """Случайные нормали к m гиперплоскостям."""
    return np.array([[rng.gauss(0, 1) for _ in range(dim)] for _ in range(m)])


def lsh_signature(vector: np.ndarray, planes: np.ndarray) -> int:
    """Бит i равен 1, если скалярное произведение с нормалью неотрицательно."""
    signature = 0
    for i, dot in enumerate(planes @ vector):
        if dot >= 0:
            signature |= 1 << i
    return signature


class BucketHashTable:
    """Хеш-таблица «подпись → индексы вакансий» с отдельными цепочками."""

    def __init__(self, n_slots: int = 1024) -> None:
        self._slots: list[list[tuple[int, list[int]]]] = [[] for _ in range(n_slots)]

    def _slot_index(self, signature: int) -> int:
        return signature % len(self._slots)

    def add(self, signature: int, index: int) -> None:
        chain = self._slots[self._slot_index(signature)]
        for key, indices in chain:
            if key == signature:
                indices.append(index)
                return
        chain.append((signature, [index]))

    def get(self, signature: int) -> list[int]:
        for key, indices in self._slots[self._slot_index(signature)]:
            if key == signature:
                return indices
        return []


def build_index(base: np.ndarray, planes: np.ndarray) -> BucketHashTable:
    table = BucketHashTable()
    for index, vector in enumerate(base):
        table.add(lsh_signature(vector, planes), index)
    return table


def lsh_top_k(
    query: np.ndarray, base: np.ndarray, k: int, planes: np.ndarray, table: BucketHashTable
) -> list[int]:
    """Точный отбор только среди вакансий из бакета подписи запроса."""
    candidates = table.get(lsh_signature(query, planes))
    local_ids = exact_top_k(query, base[candidates], k)
    return [candidates[i] for i in local_ids]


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


def reference_signature(vector: np.ndarray, planes: np.ndarray) -> int:
    return sum(
        2**i
        for i, plane in enumerate(planes)
        if math.fsum(float(x) * float(y) for x, y in zip(plane, vector)) >= 0
    )


def check_buckets(table: BucketHashTable, reference: dict[int, list[int]]) -> None:
    seen = set()
    for slot, chain in enumerate(table._slots):
        for signature, indices in chain:
            expect(signature % len(table._slots) == slot, "Неверная цепочка")
            expect(signature not in seen, "Повтор подписи")
            expect(indices == reference.get(signature), "Неверные кандидаты")
            expect(table.get(signature) == indices, "Ошибка get")
            seen.add(signature)
    expect(seen == reference.keys(), "Число записей в цепочках")


def check_index(base: np.ndarray, planes: np.ndarray, table: BucketHashTable) -> None:
    reference: dict[int, list[int]] = {}
    for index, vector in enumerate(base):
        reference.setdefault(reference_signature(vector, planes), []).append(index)
    check_buckets(table, reference)


def self_check_lsh(seed: int) -> None:
    planes = np.eye(2)
    query = np.array([1.0, -1.0])
    base = np.array([[1.0, -1.0], [-1.0, 1.0], [1.0, -1.0]])
    expect(lsh_signature(query, planes) == 1, "Знаки и порядок битов")
    expect(lsh_signature(query * 2, planes) == 1, "Масштабирование")
    expect(lsh_signature(np.array([0.0, -1.0]), planes) == 1, "Нулевой скалярный продукт")
    table = build_index(base, planes)
    expect(lsh_top_k(query, base, 1, planes, table) == [0], "Равные оценки в бакете")
    expect(lsh_top_k(query, base, 10, planes, table) == [0, 2], "Мало кандидатов")
    expect(lsh_top_k(-np.ones(2), base, 10, planes, table) == [], "Пустой бакет")

    rng = random.Random(seed)
    table = BucketHashTable(n_slots=8)
    reference: dict[int, list[int]] = {}
    for index in range(300):
        signature = rng.randrange(64)
        table.add(signature, index)
        reference.setdefault(signature, []).append(index)
    check_buckets(table, reference)
    for signature in range(65):
        expect(table.get(signature) == reference.get(signature, []), "Сверка с dict")

    for _ in range(200):
        size = rng.randint(1, 40)
        dim = rng.randint(2, 8)
        m = rng.randint(1, 8)
        k = rng.randint(1, size + 2)
        base = np.array([[rng.gauss(0, 1) for _ in range(dim)] for _ in range(size)])
        query = np.array([rng.gauss(0, 1) for _ in range(dim)])
        planes = random_hyperplanes(m, dim, rng)
        signature = reference_signature(query, planes)
        expect(0 <= signature < 2**m, "Диапазон подписи")
        expect(lsh_signature(query, planes) == signature, "Сверка подписи")
        table = build_index(base, planes)
        check_index(base, planes, table)
        candidates = {
            i for i in range(size) if reference_signature(base[i], planes) == signature
        }
        expected = [i for i in exact_top_k(query, base, size) if i in candidates][:k]
        expect(lsh_top_k(query, base, k, planes, table) == expected, "Отбор в бакете")
    print("self_check_lsh: OK")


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
    self_check_lsh(30 + args.variant)
    exact_answers = [exact_top_k(query, vacancies, K) for query in resumes]
    check_ground_truth(exact_answers, resume_ids, vacancy_ids, matches)

    planes = random_hyperplanes(8, vacancies.shape[1], random.Random(30 + args.variant))
    table = build_index(vacancies, planes)
    check_index(vacancies, planes, table)
    print("Сверка индекса LSH с эталоном: OK")


if __name__ == "__main__":
    main()
