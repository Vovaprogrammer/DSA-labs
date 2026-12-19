#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ДЗ 3. Обнаружение аномалий в журналах событий ОС (кейс ГК «Астра») — стартовая заготовка.

Заготовка — это каркас, а не решение: заполните все TODO самостоятельно
в соответствии с КИМ-03 и правилами использования генеративного ИИ
(docs/ai-verification.md).

Журнал — CSV со строками «timestamp;process;event_type;details», где
timestamp — дата и время события в формате ISO 8601, строки упорядочены
по времени. При чтении время переводится в секунды от первого события.
Журнал и файл-ответ своего варианта:
    python scripts/generate_data.py --variant N --only logs

Запуск: python COMPLETED-CASE-03/case-03-astra-log-anomalies.py --variant N --log <журнал.csv>
"""
from __future__ import annotations

import argparse
import csv
import random
import statistics
import time
from collections import Counter
from datetime import datetime

# Запись журнала: (timestamp, process, event_type, details)
Record = tuple[float, str, str, str]
Key = tuple[str, str]

WINDOW = 10.0  # ширина скользящего окна, секунд (фиксирована КИМ-03)
BURST_TYPES = ("login", "net_conn", "exec")
BURST_THRESHOLD = 10

# ---------------------------------------------------------------------------
# 1. Хеш-таблица с цепочечным хешированием (переносится из ЛР 8)
# ---------------------------------------------------------------------------

P = 31


def poly_hash(key: Key, mod: int) -> int:
    """Полиномиальный хеш ключа-пары по схеме Горнера из ЛР 8."""
    h = 0
    for char in "\0".join(key):
        h = (h * P + ord(char)) % mod
    return h


class HashTable:
    """Хеш-таблица «ключ → значение» с цепочками (собственная, из ЛР 8).

    Каждый ключ уникален и лежит в цепочке своего бакета;
    число элементов равно сумме длин цепочек.
    """

    MAX_LOAD_FACTOR = 0.75

    def __init__(self, capacity: int = 8) -> None:
        self.capacity = capacity
        self.size = 0
        self.buckets: list[list[tuple[Key, int]]] = [[] for _ in range(capacity)]

    def _index(self, key: Key) -> int:
        """Индекс бакета для ключа при текущей ёмкости."""
        return poly_hash(key, self.capacity)

    def put(self, key: Key, value: int) -> None:
        """Вставить пару или обновить значение существующего ключа."""
        bucket = self.buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self.size += 1
        if self.size / self.capacity > self.MAX_LOAD_FACTOR:
            self._rehash()

    def get(self, key: Key, default: int | None = None) -> int | None:
        """Вернуть значение по ключу или default, если ключа нет."""
        bucket = self.buckets[self._index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        return default

    def _rehash(self) -> None:
        """Удвоить число бакетов и заново распределить все пары."""
        new_capacity = 2 * self.capacity
        new_buckets: list[list[tuple[Key, int]]] = [[] for _ in range(new_capacity)]
        for bucket in self.buckets:
            for key, value in bucket:
                index = poly_hash(key, new_capacity)
                new_buckets[index].append((key, value))
        self.buckets = new_buckets
        self.capacity = new_capacity

    def items(self) -> list[tuple[Key, int]]:
        """Все пары (ключ, значение) — для сверки с эталоном (dict/Counter)."""
        return [item for bucket in self.buckets for item in bucket]


# ---------------------------------------------------------------------------
# 2. Этапы детектора аномалий
# ---------------------------------------------------------------------------


def parse_log(path: str) -> list[Record]:
    """Чтение журнала CSV «timestamp;process;event_type;details».

    Возвращает список записей (float, str, str, str) в порядке файла.
    Время записи — секунды от первого события.
    """
    records: list[Record] = []
    origin = None
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.reader(file, delimiter=";")
        next(reader, None)  # пропускаем заголовок
        for timestamp, process, event_type, details in reader:
            event_time = datetime.fromisoformat(timestamp)
            if origin is None:
                origin = event_time
            seconds = (event_time - origin).total_seconds()
            records.append((seconds, process, event_type, details))
    return records


def event_frequencies(records: list[Record]) -> HashTable:
    """Частоты типов событий по процессам: ключ (process, event_type) → счётчик.

    Ожидаемое время O(n) при ограниченной длине ключей.
    """
    table = HashTable()
    for _timestamp, process, event_type, _details in records:
        key = (process, event_type)
        count = table.get(key)
        table.put(key, 1 if count is None else count + 1)
    return table


def burst_windows(
    records: list[Record], event_type: str, window: float, threshold: int
) -> list[tuple[float, float, int]]:
    """Всплесковые аномалии: окна [t; t + window), где событий заданного типа
    больше threshold.

    Контракт (ему же следует наивный эталон _naive_burst_windows): левой
    границей окна поочерёдно берётся каждое событие типа event_type; если
    число таких событий в окне превышает threshold, в результат добавляется
    (t_начала, t_конца, счётчик). Журнал упорядочен по времени.

    Фильтрация и движение двух указателей занимают O(n) времени.
    """
    times = [timestamp for timestamp, _, event, _ in records if event == event_type]
    result: list[tuple[float, float, int]] = []
    left = right = 0

    while left < len(times):
        start = times[left]
        end = start + window
        while right < len(times) and times[right] < end:
            right += 1
        count = right - left

        # Одинаковые метки задают одинаковые окна, включая все события в start.
        while left < len(times) and times[left] == start:
            if count > threshold:
                result.append((start, end, count))
            left += 1

    return result


def find_all(text: str, pattern: str) -> list[int]:
    """Все вхождения pattern в text, включая перекрывающиеся.

    Реализуется алгоритмом из ЛР 7 — КМП или Бойер–Мур; выбор обосновать
    в отчёте (длины сигнатур, размер алфавита, характер текста).
    Ожидаемая сложность: TODO.
    """
    # TODO: префикс-функция (КМП) либо таблицы сдвигов (Бойер–Мур)
    raise NotImplementedError


def find_signatures(records: list[Record],
                    signatures: list[str]) -> list[tuple[int, str, int]]:
    """Сигнатурные аномалии: вхождения сигнатур в поле details.

    Возвращает список (номер строки журнала с нуля, сигнатура, позиция
    вхождения в details), в порядке просмотра журнала. Использует find_all.
    """
    # TODO: пройти по записям, для каждой сигнатуры вызвать find_all
    raise NotImplementedError


def load_answer_positions(path: str) -> set[int]:
    """Чтение файла-ответа генератора: номера строк журнала с внедрёнными
    аномалиями (для итоговой верификации детектора, не для разработки!)."""
    # TODO: разобрать файл-ответ, вернуть множество номеров строк
    raise NotImplementedError


def detector_metrics(found_lines: set[int],
                     answer_lines: set[int]) -> tuple[float, float]:
    """Точность и полнота детектора по файлу-ответу.

    precision = TP / (TP + FP), recall = TP / (TP + FN); при пустом
    множестве found_lines точность считается равной 0.0 (аналогично
    полнота при пустом answer_lines). Возвращает (precision, recall).
    """
    # TODO: пересечения множеств; аккуратно обработать пустые множества
    raise NotImplementedError


# ---------------------------------------------------------------------------
# 3. Наивные эталоны для сверки (шаг 3 методики верификации)
# ---------------------------------------------------------------------------


def _naive_substring_positions(text: str, pattern: str) -> list[int]:
    """Эталон для поиска сигнатур: все вхождения через str.find (с перекрытиями)."""
    positions: list[int] = []
    start = 0
    while True:
        i = text.find(pattern, start)
        if i == -1:
            return positions
        positions.append(i)
        start = i + 1


def _naive_burst_windows(
    records: list[Record], event_type: str, window: float, threshold: int
) -> list[tuple[float, float, int]]:
    """Наивный эталон окон: двойной цикл O(k²) — только для сверки на малых данных."""
    times = [t for (t, _p, e, _d) in records if e == event_type]
    result: list[tuple[float, float, int]] = []
    for t0 in times:
        cnt = sum(1 for t in times if t0 <= t < t0 + window)
        if cnt > threshold:
            result.append((t0, t0 + window, cnt))
    return result


# ---------------------------------------------------------------------------
# 4. Репрезентативные тесты и инварианты (шаги 1–3 методики верификации)
# ---------------------------------------------------------------------------


def expect(condition: bool, message: str) -> None:
    """Сообщить об ошибке проверки, в том числе при запуске с -O."""
    if not condition:
        raise AssertionError(message)


def check_invariants(table: HashTable) -> None:
    """Проверить размещение, уникальность и число ключей."""
    seen: set[Key] = set()
    expect(table.capacity == len(table.buckets), "неверная ёмкость")
    for i, bucket in enumerate(table.buckets):
        for key, _value in bucket:
            expect(poly_hash(key, table.capacity) == i, "ключ не в своём бакете")
            expect(key not in seen, "повторяющийся ключ")
            seen.add(key)
    expect(len(seen) == table.size, "неверное число ключей")
    expect(table.size / table.capacity <= table.MAX_LOAD_FACTOR, "пропущен rehash")


def check_frequencies(records: list[Record], table: HashTable) -> None:
    """Сверить частоты с Counter и проверить инварианты таблицы."""
    reference = Counter((process, event_type) for _, process, event_type, _ in records)
    check_invariants(table)
    items = table.items()
    expect(dict(items) == reference, "частоты отличаются от Counter")
    expect(sum(count for _, count in items) == len(records), "неверная сумма частот")


def self_check_frequencies(seed: int) -> None:
    """Граничные и случайные случаи для таблицы и подсчёта частот."""
    table = HashTable()
    first, second = ("log", "exec"), ("gol", "exec")
    expect(table.get(first) is None, "ошибка поиска отсутствующего ключа")
    expect(table.get(first, 0) == 0, "неверное значение по умолчанию")
    expect(
        poly_hash(first, table.capacity) == poly_hash(second, table.capacity),
        "нет коллизии",
    )
    table.put(first, 1)
    table.put(second, 2)
    table.put(first, 3)
    expect(table.get(first) == 3 and table.get(second) == 2, "ошибка в цепочке")
    expect(table.size == 2, "обновление создало дубликат")
    check_invariants(table)

    # 500 вставок и обновлений, в том числе несколько рехеширований.
    rng = random.Random(seed)
    table = HashTable()
    reference: dict[Key, int] = {}
    expected_capacity = table.capacity
    for _ in range(500):
        key = (f"proc{rng.randint(0, 9)}", f"ev{rng.randint(0, 4)}")
        value = rng.randint(0, 100)
        reference[key] = value
        table.put(key, value)
        if len(reference) / expected_capacity > table.MAX_LOAD_FACTOR:
            expected_capacity *= 2
        expect(table.capacity == expected_capacity, "неверный порог rehash")
        expect(table.get(key) == value, "неверное значение")
        expect(dict(table.items()) == reference, "расхождение с dict")
        check_invariants(table)

    # Пустой журнал, одна запись, повторения и различающиеся пары ключей.
    demo: list[Record] = [
        (0.0, "init", "START", "boot sequence"),
        (1.5, "sshd", "AUTH_FAIL", "invalid password for root"),
        (2.0, "sshd", "AUTH_FAIL", "invalid password for admin"),
        (3.2, "sshd", "EXEC", "job=backup"),
        (4.0, "cron", "EXEC", "job=backup"),
    ]
    for records in ([], demo[:1], [demo[0]] * 100, demo):
        check_frequencies(records, event_frequencies(records))

    for _ in range(200):
        records = [
            (float(i), f"proc{rng.randint(0, 9)}", f"ev{rng.randint(0, 4)}", "")
            for i in range(rng.randint(0, 200))
        ]
        check_frequencies(records, event_frequencies(records))
    print("self_check_frequencies: OK")


def self_check_windows(seed: int) -> None:
    """Сверить скользящее окно с наивным эталоном на малых журналах."""
    burst = [(float(i), "sshd", "login", "") for i in range(6)]
    quiet = [(100.0 + 20.0 * i, "sshd", "login", "") for i in range(4)]
    boundary = [
        (0.0, "sshd", "login", ""),
        (0.0, "bash", "login", ""),
        (4.0, "sshd", "login", ""),
        (9.0, "sshd", "exec", ""),
        (10.0, "sshd", "login", ""),
        (10.0, "bash", "login", ""),
    ]
    cases = [
        ([], 3, []),
        (burst[:1], 1, []),
        (burst[:1], 0, [(0.0, 10.0, 1)]),
        (quiet, 1, []),
        (burst + quiet, 4, [(0.0, 10.0, 6), (1.0, 11.0, 5)]),
        (boundary, 2, [(0.0, 10.0, 3), (0.0, 10.0, 3), (4.0, 14.0, 3)]),
    ]
    for records, threshold, expected in cases:
        result = burst_windows(records, "login", WINDOW, threshold)
        expect(result == expected, "ошибка на граничном случае окна")
        expect(
            result == _naive_burst_windows(records, "login", WINDOW, threshold),
            "расхождение с наивным эталоном окна",
        )
    expect(burst_windows(boundary, "logout", WINDOW, 0) == [], "тип отсутствует")

    rng = random.Random(seed)
    for _ in range(200):
        records = []
        timestamp = 0.0
        for _ in range(rng.randint(0, 100)):
            timestamp += rng.randint(0, 5)
            records.append((timestamp, "sshd", rng.choice(BURST_TYPES), ""))
        event_type = rng.choice(BURST_TYPES)
        window = rng.choice((1.0, 5.0, WINDOW))
        threshold = rng.randint(0, 8)
        expect(
            burst_windows(records, event_type, window, threshold)
            == _naive_burst_windows(records, event_type, window, threshold),
            "расхождение с наивным эталоном на случайном журнале",
        )
    print("self_check_windows: OK")


def self_check(seed: int) -> None:
    """Граничные и типовые случаи + сверка с эталонами из стандартной библиотеки."""
    self_check_frequencies(seed)
    self_check_windows(seed)

    # --- поиск сигнатур: перекрытия, отсутствие вхождений, сверка с str.find ---
    text = "abababa segfault at 0xdead segfault"
    for pattern in ("aba", "segfault", "нет такой строки", "a"):
        assert find_all(text, pattern) == _naive_substring_positions(text, pattern)
    rec: list[Record] = [(0.0, "kernel", "MSG", text)]
    assert [(0, "segfault", 8), (0, "segfault", 27)] == find_signatures(rec, ["segfault"])

    # --- метрики детектора: типовой случай и пустые множества ---
    precision, recall = detector_metrics({1, 2, 3}, {2, 3, 4})
    assert abs(precision - 2 / 3) < 1e-9 and abs(recall - 2 / 3) < 1e-9
    assert detector_metrics(set(), {1}) == (0.0, 0.0)  # детектор ничего не нашёл
    print("self_check: OK")


# ---------------------------------------------------------------------------
# 5. Бенчмарк этапов детектора (методика — docs/reproducibility.md)
# ---------------------------------------------------------------------------

REPEATS = 5


def bench(fn, *args) -> float:
    """Медиана времени выполнения fn(*args) по REPEATS запускам, с прогревом."""
    fn(*args)  # прогрев — не учитывается
    times = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        fn(*args)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


def run_benchmarks(records: list[Record]) -> None:
    """Замеры этапов детектора на префиксах журнала разного размера."""
    sizes = [n for n in (1_000, 3_000, 10_000, 30_000, 100_000) if n <= len(records)]
    for n in sizes:
        prefix = records[:n]
        print(f"\nn={n}:")
        print(f"  частоты:    t={bench(event_frequencies, prefix):.6f} c")
        print(f"  окно {WINDOW:.0f} c:   t="
              f"{bench(burst_windows, prefix, 'AUTH_FAIL', WINDOW, 5):.6f} c")
        print(f"  сигнатуры:  t={bench(find_signatures, prefix, ['segfault']):.6f} c")
    # TODO: подставить тип события, порог и сигнатуры своего варианта;
    # TODO: построить графики «время — размер журнала» и сопоставить
    #       наблюдаемый рост с аналитическими оценками сложности в отчёте.


# ---------------------------------------------------------------------------
# 6. Точка входа
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", type=int, required=True, help="номер варианта")
    ap.add_argument("--log", required=True, help="путь к CSV-журналу")
    ap.add_argument("--event-type", nargs="+", default=BURST_TYPES, help="типы событий")
    ap.add_argument(
        "--threshold", type=int, default=BURST_THRESHOLD, help="порог всплеска"
    )
    args = ap.parse_args()
    records = parse_log(args.log)
    self_check_frequencies(30 + args.variant)
    self_check_windows(30 + args.variant)
    frequencies = event_frequencies(records)
    check_frequencies(records, frequencies)
    print(f"Вариант {args.variant}. Записей: {len(records)}")
    print(f"Различных пар (process, event_type): {frequencies.size}")
    print("process;event_type;count")
    for (process, event_type), count in sorted(frequencies.items()):
        print(f"{process};{event_type};{count}")
    print("Сверка с Counter: OK")

    print(f"\nВсплесковые окна: {WINDOW:g} с, число событий > {args.threshold}")
    for event_type in args.event_type:
        windows = burst_windows(records, event_type, WINDOW, args.threshold)
        print(f"{event_type}: {len(windows)} окон")
        for start, end, count in windows:
            print(f"{start};{end};{count}")


if __name__ == "__main__":
    main()
