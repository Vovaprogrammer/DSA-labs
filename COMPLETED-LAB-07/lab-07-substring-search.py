#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЛР 7. Сравнительный анализ КМП, Рабина–Карпа и Бойера–Мура — стартовая заготовка.

Заготовка — это каркас, а не решение: заполните все TODO самостоятельно
в соответствии с КИМ-07 и правилами использования генеративного ИИ
(docs/ai-verification.md).

Соглашения:
- каждая функция поиска возвращает пару (occurrences, comparisons):
  список ВСЕХ индексов вхождений шаблона (включая перекрывающиеся,
  по возрастанию) и число выполненных сравнений символов;
- пустой шаблон считаем не встречающимся: возвращаем ([], 0);
- таблицу плохого символа стройте словарём {символ: индекс}, а не списком
  на 256 позиций — тексты могут содержать произвольные символы Юникода.

Запуск: python lab07-substring-search-starter.py --variant N
"""
from __future__ import annotations

import argparse
import random
import statistics
import time

# ---------------------------------------------------------------------------
# 1. Алгоритмы поиска подстрок (реализуются вручную, без re и str.find
#    в основной части; str.find используется только в эталоне для сверки)
# ---------------------------------------------------------------------------


def naive_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Вернуть все индексы вхождений и число сравнений символов.

    При 1 <= m <= n худшее время O((n - m + 1) * m).
    Дополнительная память O(1) без учёта списка вхождений.
    """
    n, m = len(text), len(pattern)
    if m == 0:
        return [], 0

    occurrences = []
    comparisons = 0
    for s in range(n - m + 1):
        j = 0
        while j < m:
            comparisons += 1
            if text[s + j] != pattern[j]:
                break
            j += 1
        if j == m:
            occurrences.append(s)

    return occurrences, comparisons


def prefix_function(pattern: str) -> list[int]:
    """Построить префикс-функцию шаблона за O(m) времени и памяти.

    pi[i] — длина наибольшего собственного префикса строки
    pattern[:i + 1], совпадающего с её суффиксом.
    """
    m = len(pattern)
    pi = [0] * m
    k = 0
    for i in range(1, m):
        while True:
            if pattern[i] == pattern[k]:
                k += 1
                break
            if k == 0:
                break
            k = pi[k - 1]
        pi[i] = k
    return pi


def kmp_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Найти все вхождения алгоритмом Кнута–Морриса–Пратта.

    Время O(n + m), дополнительная память O(m) без списка вхождений.
    Счётчик учитывает сравнения символов текста и шаблона при поиске.
    """
    m = len(pattern)
    if m == 0:
        return [], 0

    pi = prefix_function(pattern)
    occurrences = []
    comparisons = 0
    k = 0
    for i, char in enumerate(text):
        while True:
            comparisons += 1
            if char == pattern[k]:
                k += 1
                break
            if k == 0:
                break
            k = pi[k - 1]
        if k == m:
            occurrences.append(i - m + 1)
            k = pi[m - 1]

    return occurrences, comparisons


def rabin_karp_search(
    text: str, pattern: str, base: int = 256, mod: int = 1_000_000_007
) -> tuple[list[int], int]:
    """Поиск Рабина–Карпа с полиномиальным хешем по модулю mod.

    Время O(n + m) при редких совпадениях хешей, до O(nm) в худшем случае.
    Дополнительная память O(1) без учёта списка вхождений.
    """
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0

    high = pow(base, m - 1, mod)
    hp = ht = 0
    for j in range(m):
        hp = (hp * base + ord(pattern[j])) % mod
        ht = (ht * base + ord(text[j])) % mod

    occurrences = []
    comparisons = 0
    for s in range(n - m + 1):
        if hp == ht:
            for j in range(m):
                comparisons += 1
                if text[s + j] != pattern[j]:
                    break
            else:
                occurrences.append(s)

        if s < n - m:
            ht = ((ht - ord(text[s]) * high) * base + ord(text[s + m])) % mod

    return occurrences, comparisons


def bad_char_table(pattern: str) -> dict[str, int]:
    """Вернуть индекс последнего вхождения каждого символа шаблона."""
    return {char: i for i, char in enumerate(pattern)}


def boyer_moore_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Найти все вхождения по эвристике плохого символа.

    Построение таблицы занимает O(m), худшее время поиска O(nm).
    Дополнительная память O(m) без учёта списка вхождений.
    """
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0

    last = bad_char_table(pattern)
    occurrences = []
    comparisons = 0
    s = 0
    while s <= n - m:
        j = m - 1
        while j >= 0:
            comparisons += 1
            if text[s + j] != pattern[j]:
                break
            j -= 1

        if j < 0:
            occurrences.append(s)
            s += 1
        else:
            c = text[s + j]
            s += max(1, j - last.get(c, -1))

    return occurrences, comparisons


# ---------------------------------------------------------------------------
# 2. Репрезентативные тесты и инварианты (шаги 1–3 методики верификации)
# ---------------------------------------------------------------------------


def reference_occurrences(text: str, pattern: str) -> list[int]:
    """Эталон из стандартной библиотеки: все вхождения через str.find
    с шагом 1 (перекрывающиеся вхождения учитываются)."""
    if not pattern:
        return []
    result = []
    pos = text.find(pattern)
    while pos != -1:
        result.append(pos)
        pos = text.find(pattern, pos + 1)
    return result


def self_check() -> None:
    """Проверить индексы вхождений и точное число сравнений."""
    # префикс-функция: классические примеры (проверьте вручную на бумаге)
    assert prefix_function("abcabcd") == [0, 0, 0, 1, 2, 3, 0]
    assert prefix_function("aabaaab") == [0, 1, 0, 1, 2, 2, 3]

    # Коллизия из лекции: равные хеши, разные строки.
    assert rabin_karp_search("log csyfax end", "joaxiq") == ([], 1)

    algorithms = [naive_search, kmp_search, rabin_karp_search, boyer_moore_search]
    cases = [
        ("aaaa", "aa", [0, 1, 2], (6, 4, 6, 6)),
        ("aabaabaaabaaab", "aabaaab", [3, 7], (29, 15, 14, 20)),
        ("in the log: login failed", "login", [12], (27, 26, 5, 10)),
        ("abc", "abc", [0], (3, 3, 3, 3)),
        ("abc", "abcd", [], (0, 3, 0, 0)),
        ("abc", "z", [], (3, 3, 0, 3)),
        ("", "a", [], (0, 0, 0, 0)),
        ("abc", "", [], (0, 0, 0, 0)),
    ]
    for text, pattern, expected, counts in cases:
        assert reference_occurrences(text, pattern) == expected
        for search, count in zip(algorithms, counts, strict=True):
            result = search(text, pattern)
            assert result == (expected, count), (
                f"{search.__name__}: {text=}, {pattern=}, "
                f"получено {result}, ожидалось {(expected, count)}"
            )

    # Сверка индексов с эталоном на случайных строках над малым алфавитом.
    rng = random.Random(0)
    for _ in range(300):
        text = "".join(rng.choice("ab") for _ in range(rng.randint(1, 60)))
        pattern = "".join(rng.choice("ab") for _ in range(rng.randint(1, 5)))
        expected = reference_occurrences(text, pattern)
        for search in algorithms:
            occ, _ = search(text, pattern)
            assert occ == expected, (
                f"{search.__name__}: text={text!r}, pattern={pattern!r}, "
                f"получено {occ}, ожидалось {expected}"
            )
    print("self_check: OK")


# ---------------------------------------------------------------------------
# 3. Данные по варианту и бенчмарк (методика — docs/reproducibility.md;
#    полные наборы по варианту генерирует scripts/generate_data.py)
# ---------------------------------------------------------------------------

TEXT_SIZE = 100_000
PATTERN_LENGTHS = [4, 16, 64]
PATTERN_COPIES = 5
REPEATS = 5

# небольшой лексикон для естественно-подобного текста (частоты символов
# и длины слов ближе к обычному тексту, чем равномерный случайный шум)
LEXICON = [
    "data", "search", "pattern", "index", "hash", "log", "event", "system",
    "error", "server", "signal", "buffer", "stream", "packet", "record",
]


def make_small_alphabet_text(rng: random.Random, length: int) -> str:
    """Текст из равновероятных символов a и b."""
    return "".join(rng.choice("ab") for _ in range(length))


def make_natural_text(rng: random.Random, length: int) -> str:
    """Естественно-подобный текст: случайные слова лексикона через пробел."""
    words = []
    total = 0
    while total < length:
        word = rng.choice(LEXICON)
        words.append(word)
        total += len(word) + 1
    return " ".join(words)[:length]


def plant_pattern(
    rng: random.Random, text: str, pattern: str, start: int, count: int
) -> str:
    """Добавить count копий шаблона, сохранив вхождение в позиции start."""
    m = len(pattern)
    slots = range(start % m, len(text) - m + 1, m)
    candidates = [pos for pos in slots if pos != start]
    chars = list(text)
    for pos in rng.sample(candidates, count):
        chars[pos : pos + m] = pattern
    return "".join(chars)


def make_search_cases(seed: int) -> list[tuple[str, str, str]]:
    """Подготовить пары текста и шаблона для всех алгоритмов."""
    rng = random.Random(seed)
    texts = {
        "малый алфавит (ab)": make_small_alphabet_text(rng, TEXT_SIZE),
        "естественно-подобный": make_natural_text(rng, TEXT_SIZE),
    }
    cases = []
    for text_name, text in texts.items():
        for m in PATTERN_LENGTHS:
            start = rng.randrange(len(text) - m + 1)
            pattern = text[start : start + m]
            sample = plant_pattern(rng, text, pattern, start, PATTERN_COPIES)
            cases.append((text_name, sample, pattern))
    return cases


def bench(search, text: str, pattern: str) -> float:
    """Медиана времени выполнения search(text, pattern) по REPEATS запускам."""
    search(text, pattern)  # прогрев — не учитывается
    times = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        search(text, pattern)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


def run_benchmarks(seed: int) -> None:
    algorithms = [
        ("наивный", naive_search),
        ("КМП", kmp_search),
        ("Рабин–Карп", rabin_karp_search),
        ("Бойер–Мур", boyer_moore_search),
    ]
    for text_name, text, pattern in make_search_cases(seed):
        print(f"\nТекст: {text_name}, |T| = {len(text)}, |P| = {len(pattern)}")
        for name, search in algorithms:
            occurrences, comparisons = search(text, pattern)
            t = bench(search, text, pattern)
            print(f"  {name:<12} вхождений = {len(occurrences):>5}  "
                  f"сравнений = {comparisons:>10}  t = {t:.6f} c")
    # TODO: свести результаты в таблицы/графики (сравнения и время
    #       в зависимости от длины шаблона и типа текста);
    # TODO: сопоставить наблюдения с теоретическими оценками и написать
    #       отчёт о применимости: когда выбирать КМП, Рабина–Карпа,
    #       Бойера–Мура (размер алфавита, длина шаблона, характер текста).


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", type=int, required=True, help="номер варианта")
    args = ap.parse_args()
    seed = 30 + args.variant
    self_check()
    run_benchmarks(seed)


if __name__ == "__main__":
    main()
