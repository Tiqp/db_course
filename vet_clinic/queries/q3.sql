/* 
Получить отчет по популярности животных тех или иных видов за последние три года. 
Отчет вывести в виде: Вид животного; количество уникальных животных этого вида на приеме за год; 
	изменение количества уникальных животных в % относительно предыдущего года; процент от общего числа животных за год; 
	изменение в % доли животных этого вида в общем числе животных относительно прошлогодней доли.
 */

WITH params AS (
    SELECT EXTRACT(YEAR FROM CURRENT_DATE)::int - 3 AS y_from,
           EXTRACT(YEAR FROM CURRENT_DATE)::int - 1 AS y_to
),

all_anim AS (
SELECT
	COUNT(DISTINCT a.id_pet) as cnt_all,
	EXTRACT(YEAR FROM a.start_appt)::int as year
FROM appointment a
CROSS JOIN params
WHERE a.status = 'исполнен'
	AND EXTRACT(YEAR FROM a.start_appt) BETWEEN params.y_from - 1 AND params.y_to
GROUP BY year
),

by_species as (
SELECT
	p.id_species,
	EXTRACT(YEAR FROM a.start_appt)::int as year,
	COUNT(DISTINCT a.id_pet) as cnt_animal
FROM appointment a
JOIN pet p ON p.id = a.id_pet
CROSS JOIN params
WHERE a.status = 'исполнен'
	AND EXTRACT(YEAR FROM a.start_appt) BETWEEN params.y_from - 1 AND params.y_to
GROUP BY p.id_species, year
),

by_anim as (SElECT
	s.id AS id_species,
	y.year,
	COALESCE(bs.cnt_animal, 0) as cnt_animal,
	COALESCE(bs.cnt_animal, 0) * 100.0 / NULLIF(aa.cnt_all, 0) AS percent
FROM animal_species s
CROSS JOIN params
CROSS JOIN generate_series(params.y_from - 1, params.y_to) as y(year)
LEFT JOIN by_species bs ON bs.id_species = s.id AND bs.year = y.year
LEFT JOIN all_anim aa ON aa.year = y.year
),

with_prev as (
SELECT
	id_species,
	year,
	cnt_animal,
	percent,
	lag(cnt_animal) OVER (PARTITION BY id_species ORDER BY year) AS prev_cnt_animal,
	lag(percent) OVER (PARTITION BY id_species ORDER BY year) AS prev_percent
FROM by_anim
)

SELECT
	ans.name as вид,
	year as год,
	cnt_animal as количество_жив,
	ROUND((cnt_animal - prev_cnt_animal)* 100.0 / NULLIF(prev_cnt_animal, 0), 1) as изменение_количества,
	ROUND(percent, 1) as доля_вида,
	ROUND((percent - prev_percent)* 100.0 / NULLIF(prev_percent, 0), 1) as изменение_доли
FROM with_prev wp
JOIN animal_species ans ON ans.id = wp.id_species 
CROSS JOIN params
WHERE wp.year >= params.y_from
ORDER BY id_species, year