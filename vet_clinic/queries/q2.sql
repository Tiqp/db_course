/* 
Получить статистику о приемах разных видов животных в разрезе по месяцам за прошлый год. 
Отчет должен содержать столбцы для каждого месяца года. 
Отчет вывести в виде: Вид животного; кол приемов с этим видом в месяц; сумма оплат приемов за месяц; 
	число раз-ных животных за этот месяц; число разных клиентов за этот месяц; имя животного этого вида, кот было в этом месяце на приемах чаще.
 */

WITH appts AS (
	SELECT
		a.id,
		a.id_pet,
		p.id_species,
		p.id_owner,
		date_trunc('month', a.start_appt) AS month
	FROM appointment a
	JOIN pet p ON p.id = a.id_pet
	WHERE a.status = 'исполнен' AND date_trunc('year', a.start_appt) = date_trunc('year', CURRENT_DATE) - INTERVAL '1 year'
),
stats AS (
SELECT 
	ap.id_species,
	ap.month,
	count(*) AS appts,
	COALESCE(sum(r.amount - COALESCE(r.refund_amount, 0)), 0) AS paid,
	count(DISTINCT ap.id_pet) AS pets,
	count(DISTINCT ap.id_owner) AS clients
FROM appts ap
LEFT JOIN receipt r ON r.id_appointment = ap.id AND r.status IN ('оплачен', 'возврат')
GROUP BY ap.id_species, ap.month
),
pet_visits AS (
SELECT 
	id_species, 
	month, 
	id_pet, 
	count(*) AS visits
FROM appts
GROUP BY id_species, month, id_pet
),
top_pet AS (
SELECT
    id_species,
    month,
    id_pet
FROM (
    SELECT
        id_species,
        month,
        id_pet,
        ROW_NUMBER() OVER (
            PARTITION BY id_species, month
            ORDER BY visits DESC, id_pet
        ) AS rn
    FROM pet_visits
) t
WHERE rn = 1
)



SELECT 
	s.name AS Вид,
	to_char(st.month, 'YYYY-MM') AS Месяц,
	st.appts AS Приемов,
	st.paid AS Сумма_оплат,
	st.pets AS Разных_животных,
	st.clients AS Разных_клиентов,
	p.nickname AS живот_чаще_всего
FROM stats st
JOIN animal_species s ON s.id = st.id_species
JOIN top_pet tp ON tp.id_species = st.id_species AND tp.month = st.month
JOIN pet p ON p.id = tp.id_pet
ORDER BY s.name, st.month;