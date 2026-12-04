#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЛР 6. Линейный, бинарный и интерполяционный поиск.

Каждая функция поиска работает с отсортированным по неубыванию массивом
и возвращает пару (индекс или -1, число сравнений ключа с элементами массива).

Запуск: python COMPLETED-LAB-06/lab-06-search.py --variant 14
"""
from __future__ import annotations

import argparse
import bisect
import random
import statistics
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Алгоритмы поиска (реализуются вручную, без in/index/bisect в основной части)
# ---------------------------------------------------------------------------


def linear_search(a: list[int], key: int) -> tuple[int, int]:
    """Найти первое вхождение ключа последовательным просмотром.

    Худшее время O(n), дополнительная память O(1).
    """
    for i, value in enumerate(a):
        if value == key:
            return i, i + 1
    return -1, len(a)


def binary_search(a: list[int], key: int) -> tuple[int, int]:
    """Найти любое вхождение ключа делением отрезка пополам.

    Худшее время O(log n), дополнительная память O(1).
    """
    lo, hi = 0, len(a) - 1
    comparisons = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        value = a[mid]
        comparisons += 1
        if value == key:
            return mid, comparisons
        comparisons += 1
        if value < key:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1, comparisons


def interpolation_search(a: list[int], key: int) -> tuple[int, int]:
    """Найти любое вхождение ключа линейной интерполяцией позиции.

    Среднее время успешного поиска на равномерных ключах O(log log n),
    худшее время O(n), дополнительная память O(1).
    """
    lo, hi = 0, len(a) - 1
    comparisons = 0
    while lo <= hi:
        lower, upper = a[lo], a[hi]
        comparisons += 1
        if key < lower:
            break
        comparisons += 1
        if key > upper:
            break

        span = upper - lower
        if span == 0:
            return lo, comparisons

        pos = lo + (key - lower) * (hi - lo) // span
        value = a[pos]
        comparisons += 1
        if value == key:
            return pos, comparisons
        comparisons += 1
        if value < key:
            lo = pos + 1
        else:
            hi = pos - 1
    return -1, comparisons


# ---------------------------------------------------------------------------
# 2. Данные по варианту: два распределения, присутствующие/отсутствующие ключи
# ---------------------------------------------------------------------------


def make_dataset(n: int, distribution: str, rng: random.Random) -> list[int]:
    """Отсортированный массив n ключей: 'uniform' — равномерное распределение,
    'exponential' — неравномерное (экспоненциальное, значения сгущаются у нуля)."""
    if distribution == "uniform":
        return sorted(rng.randint(0, 10 * n) for _ in range(n))
    if distribution == "exponential":
        return sorted(int(rng.expovariate(1.0 / 1000.0)) for _ in range(n))
    raise ValueError(f"неизвестное распределение: {distribution!r}")


def pick_keys(a: list[int], rng: random.Random, count: int,
              present: bool) -> list[int]:
    """count ключей для серии поисков: присутствующие берутся из массива,
    отсутствующие подбираются вне множества его значений."""
    if present:
        return [a[rng.randrange(len(a))] for _ in range(count)]
    have = set(a)
    hi = (a[-1] if a else 0) + 2
    keys: list[int] = []
    while len(keys) < count:
        k = rng.randint(-hi, hi)
        if k not in have:
            keys.append(k)
    return keys


# ---------------------------------------------------------------------------
# 3. Репрезентативные тесты и инварианты (шаги 1–3 методики верификации)
# ---------------------------------------------------------------------------

ALGORITHMS = [
    ("linear", linear_search),
    ("binary", binary_search),
    ("interpolation", interpolation_search),
]


def self_check() -> None:
    """Граничные случаи + сверка с эталоном (оператор in, list.index, bisect)."""
    for name, fn in ALGORITHMS:
        # Пустой массив: элемент не найден, сравнений нет.
        assert fn([], 1) == (-1, 0), f"{name}: пустой массив"
        # Один элемент: найден / не найден.
        assert fn([7], 7)[0] == 0, f"{name}: один элемент, ключ найден"
        assert fn([7], 3)[0] == -1, f"{name}: один элемент, ключ отсутствует"
        # Первый, последний и отсутствующие ключи (внутри и вне диапазона).
        a = [1, 3, 3, 5, 8, 13, 21]
        assert fn(a, 1)[0] == 0, f"{name}: первый элемент"
        assert fn(a, 21)[0] == len(a) - 1, f"{name}: последний элемент"
        assert fn(a, 4)[0] == -1, f"{name}: отсутствующий ключ внутри диапазона"
        assert fn(a, 100)[0] == -1, f"{name}: ключ вне диапазона"

    # Сверка с эталоном стандартной библиотеки на случайных массивах.
    rng = random.Random(0)
    for _ in range(300):
        a = sorted(rng.randint(0, 60) for _ in range(rng.randint(1, 40)))
        key = rng.randint(-5, 65)
        # Эталон присутствия ключа — bisect_left (и, эквивалентно, оператор in).
        j = bisect.bisect_left(a, key)
        present = j < len(a) and a[j] == key
        assert present == (key in a)
        for name, fn in ALGORITHMS:
            idx, cmp_count = fn(a, key)
            assert cmp_count >= 1, f"{name}: счётчик сравнений не ведётся"
            if present:
                # При дубликатах бинарный/интерполяционный могут вернуть
                # любое вхождение — проверяем значение по индексу.
                assert idx != -1 and a[idx] == key, f"{name}: ключ не найден"
            else:
                assert idx == -1, f"{name}: найден отсутствующий ключ"
        # Линейный поиск обязан возвращать первое вхождение — эталон list.index.
        if present:
            assert linear_search(a, key)[0] == a.index(key)
    print("self_check: OK")


# ---------------------------------------------------------------------------
# 4. Бенчмарк: сравнения и время от n (методика — docs/reproducibility.md)
# ---------------------------------------------------------------------------

SIZES = [1_000, 3_000, 10_000, 30_000, 100_000]
REPEATS = 5      # число повторов серии замеров (берётся медиана)
N_KEYS = 200     # число ключей в одной серии поисков
DISTRIBUTIONS = {"uniform": "Равномерное", "exponential": "Экспоненциальное"}


def bench(fn, a: list[int], keys: list[int]) -> tuple[float, list[float]]:
    """Вернуть среднее число сравнений с прогрева и времена серий в мс."""
    comparisons = statistics.mean(fn(a, k)[1] for k in keys)
    times_ms = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        for k in keys:
            fn(a, k)
        times_ms.append((time.perf_counter() - t0) * 1000)
    return comparisons, times_ms


def run_benchmarks(seed: int) -> dict:
    """Собрать средние сравнения и медианное время для всех серий."""
    rng = random.Random(seed)
    results = {}
    print(f"seed={seed}  queries={N_KEYS}  warmup=1  repeats={REPEATS}")
    for distribution in DISTRIBUTIONS:
        print(f"\ndistribution={distribution}")
        for n in SIZES:
            a = make_dataset(n, distribution, rng)
            present_keys = pick_keys(a, rng, N_KEYS, present=True)
            absent_keys = pick_keys(a, rng, N_KEYS, present=False)
            for key_type, keys in (("present", present_keys), ("absent", absent_keys)):
                for name, fn in ALGORITHMS:
                    comparisons, times_ms = bench(fn, a, keys)
                    median_ms = statistics.median(times_ms)
                    results[distribution, key_type, name, n] = comparisons, median_ms
                    runs_ms = ", ".join(f"{value:.6f}" for value in times_ms)
                    print(
                        f"  n={n:>7}  key={key_type:<7}  {name:<13}"
                        f"  comparisons={comparisons:>10.3f}"
                        f"  median_ms={median_ms:.6f}  runs_ms=[{runs_ms}]"
                    )
    return results


def plot_results(results: dict, variant: int) -> None:
    """По одному рисунку на распределение, с осями log-log."""
    from matplotlib import pyplot as plt

    plot_dir = Path(__file__).resolve().with_name("plots")
    plot_dir.mkdir(exist_ok=True)
    styles = {
        "linear": ("Линейный", "o"),
        "binary": ("Бинарный", "s"),
        "interpolation": ("Интерполяционный", "^"),
    }
    metrics = ("Среднее число сравнений на запрос", f"Медиана {N_KEYS} поисков, мс")
    for distribution, title in DISTRIBUTIONS.items():
        fig, axes = plt.subplots(
            2, 2, figsize=(10, 7), sharex=True, sharey="row", layout="constrained"
        )
        fig.suptitle(f"{title} распределение · вариант {variant}")
        axes[0, 0].set_title("Ключ присутствует")
        axes[0, 1].set_title("Ключ отсутствует")
        for row, metric in enumerate(metrics):
            axes[row, 0].set_ylabel(metric)
            for column, key_type in enumerate(("present", "absent")):
                ax = axes[row, column]
                for name, (label, marker) in styles.items():
                    values = [results[distribution, key_type, name, n][row] for n in SIZES]
                    ax.loglog(SIZES, values, marker=marker, label=label)
                ax.grid(alpha=0.25)
        for ax in axes[1]:
            ax.set_xticks(SIZES, [f"{n:,}".replace(",", " ") for n in SIZES])
            ax.set_xlabel("Размер массива n")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncols=3, frameon=False)
        fig.savefig(plot_dir / f"lab06_variant{variant}_{distribution}.png", dpi=150)
        plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", type=int, required=True, help="номер варианта")
    args = ap.parse_args()
    seed = 30 + args.variant
    self_check()
    results = run_benchmarks(seed)
    plot_results(results, args.variant)


if __name__ == "__main__":
    main()
