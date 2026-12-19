# Отчёт по ДЗ 3. Обнаружение аномалий в журналах событий ОС

**Вариант 14**. Seed `30 + 14 = 44`.

**Окружение** — Python 3.11.9, Intel Core i5-12400F.

## 1. Генерация журнала событий

```powershell
python scripts/generate_data.py --variant 14 --only logs
```

Созданы `data/generated/logs_events.csv` и `data/generated/logs_answers.json`. Журнал содержит 100 189 записей формата `timestamp;process;event_type;details`: 100 000 обычных событий и 189 дополнительных записей с внедрёнными аномалиями. Файл-ответ предназначен для итоговой верификации (пункт 6 задания).

Функция `parse_log` читает записи CSV в порядке файла и переводит временные метки ISO 8601 в секунды относительно первой записи журнала.

```powershell
python COMPLETED-CASE-03/case-03-astra-log-anomalies.py --variant 14 --log data/generated/logs_events.csv
```

Прочитаны все 100 189 записей, поля совпадают с CSV, временные метки не убывают. Дополнительно проверены пустой журнал, переход через полночь и одинаковые временные метки.
