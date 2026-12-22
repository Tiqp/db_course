/* 
Вывести информацию по врачам, которые провели больше всех приемов за прошлый месяц. 
Отчет представить в виде: Имя врача; число приемов; число услуг в приемах; среднее число услуг на прием; список специализаций врача; 
	дата последнего приема в прошлом месяце у этого врача; имя животного, которое было принято на последнем приема месяца; сумма последнего приема; 
	общая сумма всех приемов; средняя сумма всех приемов.
 */
WITH interv AS (
SElECT * 
FROM appointment a
WHERE DATE_TRUNC('month', a.start_appt) = DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND a.status = 'исполнен'
ORDER BY start_appt DESC
),

add_service_price as (
SELECT
	i.id,
	i.id_doctor,
	i.id_pet,
	i.start_appt,
	COUNT(aps.id_service) FILTER(WHERE aps.status = 'оказана') as cnt_service,
	COALESCE(SUM(s.price) FILTER(WHERE aps.status = 'оказана'), 0) as sum_price
FROM interv i
LEFT JOIN appointment_service aps ON i.id = aps.id_appointment
LEFT JOIN service s ON aps.id_service = s.id
GROUP BY i.id, i.id_doctor, i.id_pet, i.start_appt
),

for_doctor as (
SELECT
	asp.id_doctor,
	COUNT(DISTINCT asp.id) as cnt_appt,
	SUM(asp.cnt_service) as cnt_service,
	SUM(asp.sum_price) as sum_price,
	MAX(asp.start_appt) as latest_start,
	DENSE_RANK() OVER (ORDER BY COUNT(DISTINCT asp.id) DESC) as numb
FROM add_service_price asp
GROUP BY asp.id_doctor
)

SELECT
	e.fio,
	fd.cnt_appt,
	fd.cnt_service,
	ROUND(fd.cnt_service::numeric / fd.cnt_appt, 1) as avg_cnt_ser,
	STRING_AGG(s.name, ', ') as specializations,
	fd.latest_start::date as latest_date,
	p.nickname,
	la.sum_price as latest_sum,
	fd.sum_price,
	ROUND(fd.sum_price::numeric / fd.cnt_appt, 1) as avg_sum_price
FROM for_doctor fd
JOIN add_service_price la ON la.id_doctor  = fd.id_doctor AND la.start_appt = fd.latest_start
JOIN employee e ON fd.id_doctor = e.id
JOIN doctor_specialization ds ON fd.id_doctor = ds.id_employee
JOIN specialization s ON ds.id_specialization = s.id
JOIN pet p ON p.id = la.id_pet
WHERE fd.numb = 1
GROUP BY e.fio, fd.cnt_appt, fd.cnt_service, latest_start, nickname, la.sum_price, fd.sum_price, fd.id_doctor