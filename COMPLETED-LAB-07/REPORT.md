# Отчёт по ЛР 7. Сравнительный анализ КМП, Рабина–Карпа и Бойера–Мура

**Вариант 14**. Seed `30 + 14 = 44`.

## 1. Алгоритмы поиска подстрок

Функции возвращают `(индексы вхождений, число сравнений символов)`. Индексы отсчитываются с нуля и идут по возрастанию. Учитываются перекрывающиеся вхождения. Для пустого шаблона результат `([], 0)`.

### 1.1. Наивный поиск

```python
def naive_search(text: str, pattern: str) -> tuple[list[int], int]:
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
```

Для текста длины `n` и шаблона длины `m` алгоритм проверяет сдвиги `s` от `0` до `n - m`. В каждом окне `j` равно числу совпавших символов с начала шаблона. При первом несовпадении проверка окна завершается, а при `j == m` найдено вхождение. Сдвиг на одну позицию сохраняет перекрытия. Для `T = aabaabaaabaaab` и `P = aabaaab` получаем вхождения на сдвигах `3` и `7` за `29` сравнений.

При `1 ≤ m ≤ n` худшее время — `O((n - m + 1) · m)`. Например, при поиске `aab` в `aaaaa` несовпадение обнаружится на третьем символе каждого из трёх окон. Рабочая память — `O(1)` без учёта списка вхождений.

### 1.2. Алгоритм Кнута–Морриса–Пратта

```python
def prefix_function(pattern: str) -> list[int]:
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
```

`pi[i]` — длина наибольшего собственного префикса строки `pattern[:i + 1]`, равного её суффиксу. Перед обработкой `pattern[i]` длина кандидата `k` равна `pi[i - 1]`. При совпадении кандидат удлиняется на один символ. При несовпадении `pi[k - 1]` даёт длину следующего подходящего кандидата. Для `aabaaab` получается `[0, 1, 0, 1, 2, 2, 3]`.

```python
def kmp_search(text: str, pattern: str) -> tuple[list[int], int]:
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
```

При поиске `k` — длина совпавшего префикса шаблона. При несовпадении переход `k = pi[k - 1]` сохраняет совпавший суффикс и оставляет текущий индекс текста `i` на месте. После полного совпадения переход `k = pi[m - 1]` сохраняет возможное перекрытие. Для `T = aabaabaaabaaab` и `P = aabaaab` КМП находит сдвиги `3` и `7` за `15` сравнений символов текста и шаблона.

Каждый переход по `pi` уменьшает `k`, а рост возможен максимум на единицу за символ. Поэтому построение `pi` занимает `O(m)`, поиск по готовой таблице — `O(n)`. Общее время — `O(n + m)`, рабочая память — `O(m)` без списка вхождений.

### 1.3. Алгоритм Рабина–Карпа

```python
def rabin_karp_search(
    text: str, pattern: str, base: int = 256, mod: int = 1_000_000_007
) -> tuple[list[int], int]:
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
```

Полиномиальный хеш строится последовательным умножением на `base` и прибавлением кода символа. При сдвиге окна вычитается вклад уходящего символа, остаток умножается на `base` и прибавляется код входящего символа. Степень `base ** (m - 1)` по модулю вычисляется один раз. При равенстве хешей окно проверяется посимвольно, и эти сравнения входят в счётчик. Например, `joaxiq` и `csyfax` дают одинаковый хеш `608376195`, а проверка отклоняет окно `csyfax` после сравнения `c` и `j`.

Построение первых хешей занимает `O(m)`, каждый сдвиг — `O(1)`. На `c` окон с совпавшими хешами требуется до `c · m` сравнений символов. При редких совпадениях время близко к `O(n + m)`, в худшем случае — `O(nm)`. Рабочая память — `O(1)` без списка вхождений.

### 1.4. Алгоритм Бойера–Мура с эвристикой плохого символа

```python
def bad_char_table(pattern: str) -> dict[str, int]:
    return {char: i for i, char in enumerate(pattern)}


def boyer_moore_search(text: str, pattern: str) -> tuple[list[int], int]:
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
```

Сравнения идут справа налево. При несовпадении плохим символом считается `c = text[s + j]`. Словарь `last` хранит последние позиции символов в шаблоне. Если `c` отсутствует, окно сдвигается на `j + 1`. Если последняя позиция `c` левее `j`, шаблон сдвигается на `j - last[c]`. Если она правее `j` или найдено полное вхождение, сдвиг равен единице. Для `login` в `in the log: login failed` проверяются сдвиги `0, 5, 7, 12, 13, 18`. Результат — `([12], 10)`.

Таблица строится за `O(m)` времени и занимает до `O(m)` памяти. В лучшем случае на каждое окно приходится одно сравнение и сдвиг на `m`, всего `⌊n / m⌋` сравнений. В худшем случае сдвиг равен единице и каждое окно требует `m` сравнений, поэтому время достигает `O(nm)`.
