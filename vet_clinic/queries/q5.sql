/* 
Вывести серию показателей для конкретного питомца, упорядоченную по дате. 
Отчет представить в виде: Дата показания; единица измерения; значение; разница с предыдущем показанием; 
процентное измене-ние относительно предыдущего; отклонение от среднего значения по всей серии; признак увеличивается или уменьшается показатель.
 */
SELECT
    orec.record_time AS дата_показания,
    i.unit AS единица,
    m.value AS значение,
    m.value - lag(m.value) OVER w AS разница_пред,
    round(100.0 * (m.value - lag(m.value) OVER w) / NULLIF(lag(m.value) OVER w, 0), 1) AS изменение,
    round(m.value - avg(m.value) OVER (PARTITION BY i.id), 2) AS отклонение_от_сред,
    CASE
      WHEN m.value > lag(m.value) OVER w THEN 'увеличивается'
      WHEN m.value < lag(m.value) OVER w THEN 'уменьшается'
    	WHEN m.value = lag(m.value) OVER w THEN 'без изменений'
    	ELSE '-'
	  END AS динамика
FROM measurement m
JOIN indicator i ON i.id = m.id_indicator
JOIN observation_record orec ON orec.id = m.id_observation_record
JOIN observation o ON o.id = orec.id_observation
JOIN pet p ON p.id = o.id_pet
WHERE p.vet_passport_number = '64396226902566920561' -- питоменц
  AND i.name = 'Вес' -- показатель
WINDOW w AS (PARTITION BY i.id ORDER BY orec.record_time)
ORDER BY orec.record_time;