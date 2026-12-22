/* 
Получить отчет о приемах каждого врача на прошлой неделе. 
Отчет вывести в виде: Id приема, имя врача, имя клиента, имя питомца, вид питомца, 
	дата и время приема, сумма приема с услугами, список оказанных услуг одной строкой. 
Отсортировать по врачам, а потом по дате и времени приема.
 */
SELECT
	a.id as id_приема,
	e.fio as врач,
	c.fio as клиент,
	p.nickname as питомец,
	an.name as вид,
	a.start_appt as дата_время,
	SUM(s.price) FILTER (WHERE aps.status = 'оказана') as сумма,
	string_agg(s.name, ', ' ORDER BY s.name) FILTER (WHERE aps.status = 'оказана') as услуги
FROM appointment a
LEFT JOIN employee e ON e.id = a.id_doctor
LEFT JOIN pet p ON p.id = a.id_pet
LEFT JOIN client c ON c.id = p.id_owner
LEFT JOIN animal_species an ON an.id = p.id_species
LEFT JOIN appointment_service aps ON aps.id_appointment = a.id
LEFT JOIN service s ON s.id = aps.id_service
WHERE a.status = 'исполнен' AND a.start_appt >= date_trunc('week', CURRENT_DATE) - INTERVAL '1 week'
  AND a.start_appt <  date_trunc('week', CURRENT_DATE)
GROUP BY a.id, e.id, e.fio, c.fio, p.nickname, an.name, a.start_appt
ORDER BY e.fio, e.id, a.start_appt;
