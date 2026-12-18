#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЛР 8. Хеш-таблица с отдельным цепочечным хешированием — стартовая заготовка.

Заготовка — это каркас, а не решение: заполните все TODO самостоятельно
в соответствии с КИМ-08 и правилами использования генеративного ИИ
(docs/ai-verification.md).

Запуск: python COMPLETED-LAB-08/lab-08-hash-table.py --variant 14
"""
from __future__ import annotations

import argparse
import platform
import random
import statistics
import string
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Хеш-функции для строковых ключей
# ---------------------------------------------------------------------------

P = 31  # основание полинома (простое число, близкое к размеру алфавита)


def poly_hash(key: str, mod: int) -> int:
    """Полиномиальный хеш строки по модулю mod.

    h(s) = (s[0]·P^(k-1) + s[1]·P^(k-2) + … + s[k-1]) mod mod,
    где s[i] — код символа (ord). Ожидаемое свойство: равномерное
    распределение ключей по бакетам (обосновать в отчёте).
    """
    h = 0
    for char in key:
        h = (h * P + ord(char)) % mod
    return h


def bad_hash(key: str, mod: int) -> int:
    """Заведомо плохая хеш-функция: только первый символ ключа.

    Все ключи с общим первым символом попадают в один бакет — используется
    в эксперименте с гистограммой длин цепочек как контрпример.
    """
    return (ord(key[0]) if key else 0) % mod


# ---------------------------------------------------------------------------
# 2. Хеш-таблица с отдельными цепочками
# ---------------------------------------------------------------------------


class HashTable:
    """Хеш-таблица: бакеты — списки пар (ключ, значение) (отдельные цепочки).

    Инварианты (проверяются в check_invariants):
      1) каждая пара лежит в бакете с индексом hash_fn(ключ, число бакетов);
      2) сумма длин всех цепочек равна len(таблицы);
      3) ключи внутри таблицы не повторяются.
    """

    INITIAL_CAPACITY = 8

    def __init__(self, capacity: int = INITIAL_CAPACITY, hash_fn=poly_hash,
                 max_load_factor: float = 0.75) -> None:
        self._buckets: list[list[tuple[str, object]]] = [[] for _ in range(capacity)]
        self._size = 0
        self._hash_fn = hash_fn
        # max_load_factor=float("inf") отключает rehash — нужно в эксперименте,
        # где коэффициент загрузки задаётся вручную
        self._max_load_factor = max_load_factor

    def _bucket_index(self, key: str) -> int:
        """Индекс бакета для ключа при текущем числе бакетов."""
        return self._hash_fn(key, len(self._buckets))

    @property
    def load_factor(self) -> float:
        """Коэффициент загрузки α = размер / число бакетов."""
        return self._size / len(self._buckets)

    def put(self, key: str, value: object) -> None:
        """Вставить пару или обновить значение существующего ключа."""
        bucket = self._buckets[self._bucket_index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self._size += 1
        if self.load_factor > self._max_load_factor:
            self._rehash()

    def get(self, key: str, default: object = None) -> object:
        """Вернуть значение по ключу или default, если ключа нет."""
        bucket = self._buckets[self._bucket_index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        return default

    def delete(self, key: str) -> None:
        """Удалить ключ; если ключа нет — возбудить KeyError."""
        bucket = self._buckets[self._bucket_index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                del bucket[i]
                self._size -= 1
                return
        raise KeyError(key)

    def __len__(self) -> int:
        return self._size

    def _rehash(self) -> None:
        """Удвоить число бакетов и заново распределить все пары."""
        new_capacity = 2 * len(self._buckets)
        new_buckets = [[] for _ in range(new_capacity)]
        for bucket in self._buckets:
            for key, value in bucket:
                index = self._hash_fn(key, new_capacity)
                new_buckets[index].append((key, value))
        self._buckets = new_buckets

    def chain_lengths(self) -> list[int]:
        """Длины всех цепочек — сырьё для гистограммы."""
        return [len(bucket) for bucket in self._buckets]


# ---------------------------------------------------------------------------
# 3. Верификация: инварианты, граничные случаи, сверка с dict
# ---------------------------------------------------------------------------


def check_invariants(table: HashTable) -> None:
    """Программная проверка инвариантов таблицы (см. docstring HashTable)."""
    n_buckets = len(table._buckets)
    seen: set[str] = set()
    for i, bucket in enumerate(table._buckets):
        for key, _value in bucket:
            assert table._hash_fn(key, n_buckets) == i, \
                f"ключ {key!r} лежит не в своём бакете"
            assert key not in seen, f"ключ {key!r} встречается дважды"
            seen.add(key)
    assert sum(table.chain_lengths()) == len(table), \
        "сумма длин цепочек не равна размеру таблицы"


def random_keys(rng: random.Random, n: int, length: int = 8) -> list[str]:
    """n различных случайных строковых ключей фиксированной длины."""
    keys = []
    seen = set()
    while len(keys) < n:
        key = "".join(rng.choice(string.ascii_lowercase) for _ in range(length))
        if key not in seen:
            seen.add(key)
            keys.append(key)
    return keys


def self_check() -> None:
    """Граничные и типовые случаи + сверка поведения с эталоном dict."""
    t = HashTable()
    assert len(t) == 0
    assert t.get("нет") is None  # отсутствующий ключ -> default
    t.put("a", 1)
    t.put("a", 2)  # обновление значения, а не дубликат
    assert len(t) == 1 and t.get("a") == 2
    t.delete("a")
    assert len(t) == 0
    try:
        t.delete("a")
        raise AssertionError("delete отсутствующего ключа обязан дать KeyError")
    except KeyError:
        pass

    # rehash: после массовой вставки α не превышает порога, ключи не теряются
    t = HashTable()
    rng = random.Random(0)
    for key in random_keys(rng, 100):
        t.put(key, 0)
    assert len(t) == 100 and t.load_factor <= t._max_load_factor
    check_invariants(t)

    # сверка с dict на последовательности случайных операций
    t, etalon = HashTable(), {}
    keys = random_keys(rng, 40)
    for _ in range(2000):
        key, op = rng.choice(keys), rng.random()
        if op < 0.5:
            value = rng.randint(0, 999)
            t.put(key, value)
            etalon[key] = value
        elif op < 0.8:
            assert t.get(key, -1) == etalon.get(key, -1)
        elif key in etalon:
            t.delete(key)
            del etalon[key]
        assert len(t) == len(etalon)
    check_invariants(t)
    print("self_check: OK")


# ---------------------------------------------------------------------------
# 4. Эксперимент: гистограмма длин цепочек для двух хеш-функций
# ---------------------------------------------------------------------------


def chain_length_experiment(seed: int, n_keys: int = 2000, capacity: int = 512) -> None:
    """Распределение длин цепочек: poly_hash против bad_hash на одном наборе ключей."""
    from matplotlib import pyplot as plt

    rng = random.Random(seed)
    keys = random_keys(rng, n_keys)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True, layout="constrained")
    fig.suptitle(f"Длины цепочек · вариант {seed - 30} · n={n_keys}, m={capacity}")

    for ax, fn in zip(axes, (poly_hash, bad_hash)):
        # ёмкость фиксирована (rehash отключён), чтобы гистограммы были сравнимы
        table = HashTable(capacity=capacity, hash_fn=fn, max_load_factor=float("inf"))
        for key in keys:
            table.put(key, 0)
        check_invariants(table)
        lengths = table.chain_lengths()
        print(f"{fn.__name__}: max цепочка = {max(lengths)}, "
              f"пустых бакетов = {lengths.count(0)} из {capacity}")

        bins = [k - 0.5 for k in range(max(lengths) + 2)]
        ax.hist(lengths, bins=bins, edgecolor="white", log=True)
        ax.set_title(fn.__name__)
        ax.set_xlabel("Длина цепочки")
        ax.set_xlim(-0.5, max(lengths) + 0.5)
        ax.set_ylim(0.8, capacity * 1.2)
        ax.grid(axis="y", alpha=0.25)

    axes[0].set_ylabel("Число бакетов (лог. шкала)")
    plot_dir = Path(__file__).resolve().with_name("plots")
    plot_dir.mkdir(exist_ok=True)
    fig.savefig(plot_dir / f"lab08_variant{seed - 30}_chains.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Бенчмарк: среднее время операций от α (методика — docs/reproducibility.md)
# ---------------------------------------------------------------------------

ALPHAS = [0.1, 0.25, 0.5, 0.75, 1.0, 2.0]
CAPACITY = 4096  # фиксированная ёмкость: α регулируется числом ключей
N_PROBES = 1000  # число операций get в одном замере
PUT_BATCH_SIZE = 100  # 10 серий вставок с восстановлением начального α
PUT_BATCHES = N_PROBES // PUT_BATCH_SIZE
REPEATS = 5


def bench(setup, operation, batch_size: int, batches: int = 1) -> list[float]:
    """Время в мкс/операцию для каждого повтора; подготовка вне таймера."""
    times = []
    for repeat in range(REPEATS + 1):
        elapsed = 0.0
        for _ in range(batches):
            mapping = setup()
            t0 = time.perf_counter()
            operation(mapping)
            elapsed += time.perf_counter() - t0
        if repeat > 0:
            times.append(elapsed * 1e6 / (batch_size * batches))
    return times


def run_benchmarks(seed: int) -> dict:
    """Среднее время get и вставки новых ключей при разных α."""
    rng = random.Random(seed)
    results = {}
    print(f"variant={seed - 30}  seed={seed}  python={platform.python_version()}")
    print(f"cpu={platform.processor()}")
    print(f"capacity={CAPACITY}  warmup=1  repeats={REPEATS}  get_ops={N_PROBES}"
          f"  put_batches={PUT_BATCHES}  put_batch_size={PUT_BATCH_SIZE}")
    for target_alpha in ALPHAS:
        n = int(CAPACITY * target_alpha)
        alpha = n / CAPACITY
        all_keys = random_keys(rng, n + PUT_BATCH_SIZE)
        keys, new_keys = all_keys[:n], all_keys[n:]
        probes = [rng.choice(keys) for _ in range(N_PROBES)]

        def make_table() -> HashTable:
            table = HashTable(capacity=CAPACITY, max_load_factor=float("inf"))
            for key in keys:
                table.put(key, 0)
            return table

        def make_dict() -> dict:
            return dict.fromkeys(keys, 0)

        def get_batch(mapping) -> None:
            for key in probes:
                mapping.get(key)

        def put_table(table: HashTable) -> None:
            for key in new_keys:
                table.put(key, 1)

        def put_dict(etalon: dict) -> None:
            for key in new_keys:
                etalon[key] = 1

        print(f"\nalpha={alpha:.4f}  n={n}")
        for name, setup, put in (
            ("HashTable", make_table, put_table),
            ("dict", make_dict, put_dict),
        ):
            for operation, fn, batch_size, batches in (
                ("get", get_batch, N_PROBES, 1),
                ("put", put, PUT_BATCH_SIZE, PUT_BATCHES),
            ):
                times = bench(setup, fn, batch_size, batches)
                median_us = statistics.median(times)
                results[operation, name, alpha] = median_us
                runs = ", ".join(f"{value:.6f}" for value in times)
                print(f"  {operation:<3} {name:<9} median_us={median_us:.6f}"
                      f"  runs_us=[{runs}]")
    return results


def plot_benchmark_results(results: dict, variant: int) -> None:
    """Графики времени get и put в зависимости от начального α."""
    from matplotlib import pyplot as plt

    alphas = [int(CAPACITY * alpha) / CAPACITY for alpha in ALPHAS]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), sharey=True, layout="constrained")
    fig.suptitle(f"Среднее время операций · вариант {variant}")
    for ax, operation in zip(axes, ("get", "put")):
        for name, marker in (("HashTable", "o"), ("dict", "s")):
            times = [results[operation, name, alpha] for alpha in alphas]
            ax.plot(alphas, times, marker=marker, label=name)
        ax.set_title(operation)
        ax.set_xlabel("Начальный коэффициент загрузки α")
        ax.set_xticks(alphas, [str(alpha) for alpha in ALPHAS])
        ax.grid(alpha=0.25)
        ax.legend()
    axes[0].set_ylim(bottom=0)
    axes[0].set_ylabel("Медиана времени, мкс/операция")

    plot_dir = Path(__file__).resolve().with_name("plots")
    plot_dir.mkdir(exist_ok=True)
    fig.savefig(plot_dir / f"lab08_variant{variant}_benchmark.png", dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", type=int, required=True, help="номер варианта")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--chains-only", action="store_true", help="только гистограммы цепочек")
    mode.add_argument("--benchmark-only", action="store_true", help="только замеры времени")
    args = ap.parse_args()
    seed = 30 + args.variant
    random.seed(seed)
    self_check()
    if not args.benchmark_only:
        chain_length_experiment(seed)
    if not args.chains_only:
        results = run_benchmarks(seed)
        plot_benchmark_results(results, args.variant)


if __name__ == "__main__":
    main()
