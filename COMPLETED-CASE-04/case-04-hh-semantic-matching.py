#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ДЗ 4. Семантический подбор резюме и вакансий (кейс hh.ru).

Данные: python scripts/generate_data.py --variant N --only embeddings
Запуск: python COMPLETED-CASE-04/case-04-hh-semantic-matching.py --variant N
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np


def read_embeddings(path: Path) -> tuple[list[str], np.ndarray]:
    """Прочитать идентификаторы и координаты векторов из CSV."""
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        rows = list(reader)
    ids = [row[0] for row in rows]
    vectors = np.array([row[1:] for row in rows], dtype=float)
    return ids, vectors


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
    truth = json.loads((args.data / "embeddings_ground_truth.json").read_text(encoding="utf-8"))
    matches = truth["matches"]

    print(f"Резюме: {len(resume_ids)}, вакансии: {len(vacancy_ids)}")
    print(f"Размерность: {resumes.shape[1]}, профессий: {truth['k']}")
    print(f"Эталонных списков: {len(matches)}")
    sizes = [len(ids) for ids in matches.values()]
    print(f"Релевантных вакансий на резюме: {min(sizes)}–{max(sizes)}")


if __name__ == "__main__":
    main()
