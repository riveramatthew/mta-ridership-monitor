# Findings

Checked against the live API on December 30, 2026. Rerun the queries before quoting
these numbers, because recent counts get filled in.

## 1. 39 missing counts, in three groups

| Mode | Missing | Dates | Pattern |
|---|---|---|---|
| SIR | 32 | June 21, 2020 to August 15, 2021 | All on Saturdays and Sundays |
| CBD Entries, CRZ Entries | 3 each | December 21 to 23, 2026 | Rows published without counts |
| Bus | 1 | December 26, 2026 | Single day |

The SIR cause is not stated in the metadata reviewed. Question for the publisher:
was weekend data not collected, or lost?

[Query](https://data.ny.gov/resource/sayj-mze2.json?$where=count%20IS%20NULL&$order=date,mode)

## 2. The metadata says "Weekdays", but the data covers every day

"Data Frequency" is listed as Weekdays. Each of the seven main modes has 2,494 rows,
which is exactly the number of calendar days from March 1, 2020 to December 28, 2026.
Saturdays and Sundays each have as many rows as weekdays, about 356 or 357.

Suggested fix: change Data Frequency to Daily.

[Query](https://data.ny.gov/resource/sayj-mze2.json?$select=mode,date_extract_dow(date)%20as%20dow,count(*)%20as%20n&$group=mode,dow&$order=mode,dow&$limit=100)

## 3. The congestion series is later than its last row suggests

| | Last row | Last real count | Age on December 30 |
|---|---|---|---|
| Seven main modes | December 28 | December 28 | 2 days |
| CBD and CRZ Entries | December 23 | December 20 | 10 days |

A freshness check based on the last row would report 7 days, not 10.

## No problems found

No repeated date-mode pairs, and no missing dates in any series.
