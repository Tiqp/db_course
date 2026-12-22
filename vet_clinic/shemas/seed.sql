SET client_encoding = 'UTF8';
BEGIN;
INSERT INTO job_position (name) VALUES
    ('администратор'),
    ('врач'),
    ('регистратор');

INSERT INTO specialization (name) VALUES
    ('Терапия'),
    ('Хирургия'),
    ('Вакцинация'),
    ('Дерматология'),
    ('Стоматология'),
    ('Кардиология'),
    ('Офтальмология');

INSERT INTO animal_species (name) VALUES
    ('Кошка'),
    ('Собака'),
    ('Кролик'),
    ('Попугай'),
    ('Хомяк');

INSERT INTO vaccination (name) VALUES
    ('Нобивак Rabies (бешенство)'),
    ('Нобивак Tricat Trio (комплексная, кошки)'),
    ('Нобивак DHPPi (комплексная, собаки)'),
    ('Нобивак Lepto (лептоспироз)'),
    ('Лапимун Гемикс (кролики)');
    
INSERT INTO indicator (name, unit) VALUES
    ('Температура', 'C'),
    ('Пульс', 'уд/мин'),
    ('Частота дыхания', 'вд/мин'),
    ('Вес', 'кг');
COMMIT;