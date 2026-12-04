# Отчёт по ЛР 6. Линейный, бинарный и интерполяционный поиск

**Вариант 14**. Seed `30 + 14 = 44`.

## 1. Алгоритмы поиска

Каждая функция возвращает `(индекс, число сравнений)`. Если ключ отсутствует, индекс равен `-1`. Счётчик учитывает каждое сравнение искомого ключа с элементом массива. Все три алгоритма используют `O(1)` дополнительной памяти.

### 1.1. Линейный поиск

```python
def linear_search(a: list[int], key: int) -> tuple[int, int]:
    for i, value in enumerate(a):
        if value == key:
            return i, i + 1
    return -1, len(a)
```

Элементы проверяются слева направо до первого совпадения. На каждый просмотренный элемент приходится одно сравнение. Худшее время `O(n)`.

### 1.2. Бинарный поиск

```python
def binary_search(a: list[int], key: int) -> tuple[int, int]:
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
```

Если ключ есть, хотя бы одно вхождение остаётся в отрезке `[lo, hi]`. При несовпадении сравнение с `a[mid]` определяет, какую половину оставить. Индекс `mid` исключается, поэтому отрезок сокращается. Худшее время `O(log n)`.

### 1.3. Интерполяционный поиск

```python
def interpolation_search(a: list[int], key: int) -> tuple[int, int]:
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
```

Позиция оценивается по значениям на краях отрезка. Сравнения с краями входят в счётчик. Если ключ вне диапазона, поиск завершён. Если края равны и ключ в диапазоне, функция возвращает `lo` без деления. На равномерных ключах успешный поиск занимает в среднем `O(log log n)`, худшее время `O(n)`.

## 2. Данные для поиска

Для варианта 14 используется один генератор `random.Random(44)`. По заготовке для каждого размера (`1_000`, `3_000`, `10_000`, `30_000`, `100_000`) строятся два отсортированных массива.

- **Равномерный** — целые числа от `0` до `10 * n` включительно.
- **Экспоненциальный** — значения `rng.expovariate(1 / 1000)` с отброшенной дробной частью. Мелкие значения встречаются чаще крупных.

```python
a = make_dataset(n, distribution, rng)
present_keys = pick_keys(a, rng, N_KEYS, present=True)
absent_keys = pick_keys(a, rng, N_KEYS, present=False)
```

Для каждого массива берутся 200 присутствующих ключей по случайным индексам с возвращением. Ещё 200 ключей выбираются из `[-b, b]`, где `b = max(a) + 2`. Совпадения с элементами массива отбрасываются через `set(a)`. При сравнении алгоритмов массив и запросы общие.
