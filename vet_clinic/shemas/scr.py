#!/usr/bin/env python3
"""
Скрипт заполняет: service, client, pet, employee, doctor_specialization,
schedule, appointment, appointment_service, diagnosis, prescription,
pet_vaccination, observation, observation_record, measurement, receipt, event_log.

Установка зависимостей:
    pip install psycopg2-binary faker

Примеры запуска:
    python scr.py
    python scr.py --truncate --days-back 1800   # пересоздать данные за ~5 лет
    python scr.py --clients 1000 --fill 0.25 --seed 7
"""

import argparse
import os
import random
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import psycopg2
from psycopg2.extras import execute_values
from faker import Faker


# =====================================================================
# Подключение к базе данных
# =====================================================================

DB_NAME = "vet_clinic"
DB_USER = "postgres"
DB_PASSWORD = "INSERT_PASS"
DB_HOST = "localhost"
DB_PORT = 5432

# =====================================================================
# Настройки, которые могут понадобиться поменять
# =====================================================================

# Значение action_type для рецептов (должно совпадать с CHECK в event_log)
ACTION_PRESCRIPTION = "изменение рецепта"

NOW = datetime.now().replace(second=0, microsecond=0)
TODAY = NOW.date()

# Названия прививок должны совпадать с seed.sql
VAC_RABIES = "Нобивак Rabies (бешенство)"
VAC_CAT = "Нобивак Tricat Trio (комплексная, кошки)"
VAC_DOG = "Нобивак DHPPi (комплексная, собаки)"
VAC_LEPTO = "Нобивак Lepto (лептоспироз)"
VAC_RABBIT = "Лапимун Гемикс (кролики)"

POSITIONS = ("администратор", "врач", "регистратор")

# Показатели для замеров наблюдения (названия должны совпадать с таблицей indicator в seed.sql)
IND_TEMP = "Температура"
IND_PULSE = "Пульс"
IND_RESP = "Частота дыхания"
IND_WEIGHT = "Вес"

# Нормы показателей по видам: (нижняя граница, верхняя граница)
VITALS = {
    "Кошка":   {IND_TEMP: (38.0, 39.2), IND_PULSE: (140, 200), IND_RESP: (20, 30)},
    "Собака":  {IND_TEMP: (37.5, 39.0), IND_PULSE: (70, 140),  IND_RESP: (10, 30)},
    "Кролик":  {IND_TEMP: (38.5, 40.0), IND_PULSE: (180, 250), IND_RESP: (30, 60)},
    "Попугай": {IND_TEMP: (40.0, 42.0), IND_PULSE: (250, 400), IND_RESP: (15, 45)},
    "Хомяк":   {IND_TEMP: (37.0, 38.5), IND_PULSE: (300, 450), IND_RESP: (35, 135)},
}

# ---------------------------------------------------------------------
# Профили видов животных: доля среди питомцев, макс. возраст, вес, клички
# ---------------------------------------------------------------------
SPECIES = {
    "Кошка": dict(
        share=40, max_age=16, weight=(2.5, 7.5),
        names_m=["Барсик", "Васька", "Мурзик", "Рыжик", "Симба", "Тимофей", "Кузя", "Персик", "Феликс", "Оскар"],
        names_f=["Мурка", "Багира", "Соня", "Алиса", "Муся", "Ириска", "Белла", "Нюша", "Масяня", "Люся"],
    ),
    "Собака": dict(
        share=38, max_age=14, weight=(3.0, 45.0),
        names_m=["Рекс", "Тайсон", "Бобик", "Джек", "Шарик", "Граф", "Бакс", "Рокки", "Арчи", "Лорд"],
        names_f=["Луна", "Найда", "Жучка", "Белка", "Альма", "Герда", "Дина", "Лайма", "Фрея", "Куки"],
    ),
    "Кролик": dict(
        share=9, max_age=9, weight=(1.0, 5.0),
        names_m=["Пушок", "Крош", "Ушастик", "Снежок", "Бусик"],
        names_f=["Пуша", "Зефирка", "Ириска", "Плюшка", "Карамелька"],
    ),
    "Попугай": dict(
        share=8, max_age=20, weight=(0.03, 0.5),
        names_m=["Кеша", "Гоша", "Рио", "Петруша", "Яша"],
        names_f=["Чика", "Кира", "Жужа", "Тиша", "Лори"],
    ),
    "Хомяк": dict(
        share=5, max_age=3, weight=(0.03, 0.06),
        names_m=["Хома", "Пончик", "Тоша", "Бублик", "Шустрик"],
        names_f=["Хомка", "Булочка", "Пушинка", "Кнопка", "Плюшка"],
    ),
}

# ---------------------------------------------------------------------
# Каталог услуг.
# (название, специализация, категория, {вид: цена | (цена, прививка)},
#  варианты диагнозов, варианты рецептов)
# Категории: exam — осмотр, vaccine — прививка, procedure — процедура,
#            surgery — операция (после нее может быть наблюдение).
# ---------------------------------------------------------------------
EXAM_DIAGS = [
    "Клинически здоров.", "Острый гастроэнтерит.", "Наружный отит.", "Конъюнктивит.",
    "Ожирение I степени.", "Цистит.", "Гельминтоз.", "Отодектоз (ушной клещ).",
    "Травма мягких тканей конечности.", "Блошиный дерматит.",
]
EXAM_RX = [
    "Диета, повторный осмотр через 7 дней.",
    "Капли в уши 2 раза в день 10 дней.",
    "Антигельминтный препарат однократно, повтор через 14 дней.",
    "Обработка от блох, повторная через месяц.",
    "Глазные капли 3 раза в день 7 дней.",
    "Лечебный корм 4 недели, контроль анализа мочи.",
]

SERVICE_CATALOG = [
    ("Первичный осмотр", "Терапия", "exam",
     {"Кошка": 1200, "Собака": 1300, "Кролик": 1000, "Попугай": 1000, "Хомяк": 800},
     EXAM_DIAGS, EXAM_RX),
    ("Повторный осмотр", "Терапия", "exam",
     {"Кошка": 800, "Собака": 900, "Кролик": 700, "Попугай": 700, "Хомяк": 600},
     ["Положительная динамика, лечение продолжить.", "Выздоровление.",
      "Без динамики, схема лечения скорректирована."],
     ["Продолжить лечение по ранее назначенной схеме.", "Контрольный осмотр через 14 дней."]),
    ("Подрезка когтей", "Терапия", "procedure",
     {"Кошка": 400, "Собака": 500, "Кролик": 400, "Попугай": 600},
     ["Перерост когтей."], []),
    ("Вакцинация от бешенства", "Вакцинация", "vaccine",
     {"Кошка": (1500, VAC_RABIES), "Собака": (1600, VAC_RABIES)},
     ["Клинически здоров. Допущен к вакцинации."],
     ["Ограничить прогулки и купание 10 дней после вакцинации."]),
    ("Комплексная вакцинация", "Вакцинация", "vaccine",
     {"Кошка": (2200, VAC_CAT), "Собака": (2400, VAC_DOG), "Кролик": (1300, VAC_RABBIT)},
     ["Клинически здоров. Допущен к вакцинации."],
     ["Ограничить прогулки и купание 10 дней после вакцинации."]),
    ("Вакцинация от лептоспироза", "Вакцинация", "vaccine",
     {"Собака": (1400, VAC_LEPTO)},
     ["Клинически здоров. Допущен к вакцинации."], []),
    ("Кастрация", "Хирургия", "surgery",
     {"Кошка": 4500, "Собака": 6000, "Кролик": 3500},
     ["Плановая кастрация. Операция прошла без осложнений."],
     ["Защитный воротник 10 дней, обработка шва антисептиком 2 раза в день."]),
    ("Стерилизация", "Хирургия", "surgery",
     {"Кошка": 7500, "Собака": 9500, "Кролик": 5000},
     ["Плановая стерилизация. Операция прошла без осложнений."],
     ["Послеоперационная попона 10 дней, снятие швов через 10-12 дней."]),
    ("Удаление новообразования", "Хирургия", "surgery",
     {"Кошка": 7000, "Собака": 9000},
     ["Липома подкожной клетчатки.", "Папиллома кожи.",
      "Новообразование молочной железы, материал направлен на гистологию."],
     ["Обработка шва 2 раза в день, контроль через 10 дней, ожидать результат гистологии."]),
    ("Дерматологический осмотр с соскобом", "Дерматология", "procedure",
     {"Кошка": 1600, "Собака": 1800, "Кролик": 1300},
     ["Атопический дерматит.", "Демодекоз.", "Дерматофитоз (лишай).", "Пищевая аллергия."],
     ["Гипоаллергенный корм 8 недель.", "Лечебный шампунь 2 раза в неделю.",
      "Противогрибковая терапия 4 недели, повторный соскоб."]),
    ("Чистка зубов ультразвуком", "Стоматология", "procedure",
     {"Кошка": 3000, "Собака": 3500},
     ["Зубной камень, гингивит легкой степени.", "Зубной камень, пародонтит."],
     ["Чистка зубов пастой для животных 3 раза в неделю.", "Стоматологический корм."]),
    ("Стачивание зубов", "Стоматология", "procedure",
     {"Кролик": 1500, "Хомяк": 900},
     ["Перерост резцов.", "Неправильный прикус, перерост зубов."],
     ["Сено и твердый корм в свободном доступе, контроль через 2 месяца."]),
    ("ЭКГ", "Кардиология", "procedure",
     {"Кошка": 1800, "Собака": 2000},
     ["Синусовый ритм, патологий не выявлено.",
      "Хроническая сердечная недостаточность, начальная стадия.",
      "Гипертрофическая кардиомиопатия."],
     ["Ограничение интенсивных нагрузок, контроль ЭКГ через 6 месяцев.",
      "Кардиологическая терапия по схеме, контроль через месяц."]),
    ("Осмотр глаз", "Офтальмология", "procedure",
     {"Кошка": 1400, "Собака": 1500, "Кролик": 1200},
     ["Конъюнктивит.", "Возрастная катаракта.", "Кератит.", "Патологий не выявлено."],
     ["Глазные капли 3 раза в день 10 дней.", "Контрольный осмотр через месяц."]),
]

SPEC_ORDER = []  # специализации из каталога в порядке появления
for _row in SERVICE_CATALOG:
    if _row[1] not in SPEC_ORDER:
        SPEC_ORDER.append(_row[1])

CAT_WEIGHT = {"exam": 6, "vaccine": 3, "procedure": 2, "surgery": 1}
CAT_MINUTES = {"exam": 30, "vaccine": 20, "procedure": 30, "surgery": 90}

OBS_TEXTS = [
    "Состояние стабильное, температура в норме.",
    "Вышел из наркоза, реакции в норме.",
    "Аппетит сохранен, пьет воду.",
    "Шов чистый, без признаков воспаления.",
    "Небольшой отек в области шва, назначена обработка.",
    "Двигается активно, болевой синдром не выражен.",
    "Температура слегка повышена, наблюдение продолжено.",
]

DOCTOR_SHIFTS = [(time(9), time(18)), (time(10), time(19)), (time(12), time(20))]
SATURDAY_SHIFT = (time(10), time(16))
REG_SHIFT = (time(8, 30), time(20, 30))
REG_SATURDAY = (time(9), time(17))
ADMIN_SHIFT = (time(9), time(18))
SLOT = timedelta(minutes=30)

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
    "я": "ya",
}


# =====================================================================
# Модель данных в памяти
# =====================================================================

@dataclass(eq=False)
class Client:
    fio: str
    passport: str
    phone: str
    gender: str
    pets: list = field(default_factory=list)
    id: int = None


@dataclass(eq=False)
class Pet:
    nickname: str
    owner: Client
    species: str
    birth: date
    gender: str
    weight: Decimal
    vetpass: str
    death: date = None
    id: int = None


@dataclass(eq=False)
class Employee:
    fio: str
    phone: str
    passport: str
    position: str
    snils: str
    inn: str
    login: str
    specs: set = field(default_factory=set)
    schedule: dict = field(default_factory=dict)   # weekday -> (start, end)
    avail: dict = field(default_factory=dict)      # вид -> [Service]
    candidates: list = field(default_factory=list) # питомцы, которых врач может принять
    id: int = None


@dataclass(eq=False)
class Service:
    name: str
    spec: str
    species: str
    price: Decimal
    vacc: str
    cat: str
    diags: list
    rxs: list
    id: int = None


@dataclass(eq=False)
class Appt:
    pet: Pet
    doctor: Employee
    registrator: Employee
    start: datetime
    end: datetime
    status: str
    reason: str
    services: list
    svc_status: list
    reg_time: datetime
    cancel_time: datetime = None
    id: int = None


class EventLog:
    """Собирает записи журнала. Уникальность (сотрудник, время) схема уже не требует,
    но так журнал читается аккуратнее: у одного сотрудника нет двух событий в одну секунду."""

    def __init__(self):
        self.rows = []
        self.used = set()

    def add(self, emp, ts, action, text):
        ts = min(ts, NOW).replace(microsecond=0)
        while (emp.login, ts) in self.used:
            ts += timedelta(seconds=1)
        self.used.add((emp.login, ts))
        self.rows.append((emp.id, ts, action, text))


# =====================================================================
# Вспомогательные функции
# =====================================================================

def uniq_digits(used, n, prefix=""):
    while True:
        first = "" if prefix else random.choice("123456789")
        rest = "".join(random.choices("0123456789", k=n - len(prefix) - len(first)))
        value = prefix + first + rest
        if value not in used:
            used.add(value)
            return value


def phone():
    return "+79" + "".join(random.choices("0123456789", k=9))


def person_name(fake, gender):
    if gender == "M":
        parts = (fake.last_name_male(), fake.first_name_male(), fake.middle_name_male())
    else:
        parts = (fake.last_name_female(), fake.first_name_female(), fake.middle_name_female())
    return " ".join(parts)[:60], parts


def translit(text):
    return "".join(TRANSLIT.get(ch, ch) for ch in text.lower())


def make_login(parts, used):
    base = f"{translit(parts[0])}.{translit(parts[1])[:1]}{translit(parts[2])[:1]}"[:27]
    login, i = base, 2
    while login in used:
        login = f"{base}{i}"
        i += 1
    used.add(login)
    return login


def rand_date(lo, hi):
    return lo + timedelta(days=random.randint(0, (hi - lo).days))


def rand_dt(lo, hi):
    seconds = int((hi - lo).total_seconds())
    return lo + timedelta(seconds=random.randint(0, max(seconds, 0)))


def short_name(fio):
    parts = fio.split()
    return f"{parts[0]} {parts[1][0]}.{parts[2][0]}." if len(parts) == 3 else fio


def pick_registrar(registrars, ts):
    working = [r for r in registrars if ts.isoweekday() in r.schedule]
    return random.choice(working or registrars)


def insert(cur, sql, rows, fetch=False):
    if not rows:
        return []
    return execute_values(cur, sql, rows, page_size=1000, fetch=fetch)


# =====================================================================
# Генерация
# =====================================================================

def gen_services():
    services = []
    for base, spec, cat, prices, diags, rxs in SERVICE_CATALOG:
        for species, value in prices.items():
            price, vacc = value if isinstance(value, tuple) else (value, None)
            services.append(Service(
                name=base, spec=spec, species=species,
                price=Decimal(price), vacc=vacc, cat=cat, diags=diags, rxs=rxs,
            ))
    return services


def gen_clients_and_pets(fake, n_clients, start_day):
    used_passports, used_vetpass = set(), set()
    species_names = list(SPECIES)
    species_weights = [SPECIES[s]["share"] for s in species_names]
    clients, pets = [], []

    for _ in range(n_clients):
        gender = random.choice("MF")
        fio, _parts = person_name(fake, gender)
        client = Client(fio=fio, passport=uniq_digits(used_passports, 10), phone=phone(), gender=gender)
        clients.append(client)

        for _ in range(random.choices([1, 2, 3], [65, 25, 10])[0]):
            sp = random.choices(species_names, species_weights)[0]
            prof = SPECIES[sp]
            pet_gender = random.choice("MF")
            birth = rand_date(TODAY - timedelta(days=int(365 * prof["max_age"])),
                              TODAY - timedelta(days=30))

            weight = None
            if random.random() > 0.03:
                lo, hi = prof["weight"]
                w = random.uniform(lo, hi)
                age_days = (TODAY - birth).days
                if sp in ("Кошка", "Собака") and age_days < 365:
                    w *= max(0.15, age_days / 365)
                weight = Decimal(str(max(round(w, 2), 0.01)))

            death = None
            if random.random() < 0.04:
                d_lo = max(birth + timedelta(days=60), start_day)
                d_hi = TODAY - timedelta(days=1)
                if d_lo <= d_hi:
                    death = rand_date(d_lo, d_hi)

            names = prof["names_m"] if pet_gender == "M" else prof["names_f"]
            pet = Pet(
                nickname=random.choice(names), owner=client, species=sp, birth=birth,
                gender=pet_gender, weight=weight,
                vetpass=uniq_digits(used_vetpass, 20, prefix="643"), death=death,
            )
            client.pets.append(pet)
            pets.append(pet)
    return clients, pets


def gen_employees(fake, n_admins, n_registrars, n_doctors):
    used = {k: set() for k in ("passport", "snils", "inn", "login")}
    employees = []
    for position, count in (("администратор", n_admins), ("регистратор", n_registrars), ("врач", n_doctors)):
        for _ in range(count):
            gender = random.choice("MF")
            fio, parts = person_name(fake, gender)
            employees.append(Employee(
                fio=fio, phone=phone(), position=position,
                passport=uniq_digits(used["passport"], 10),
                snils=uniq_digits(used["snils"], 11),
                inn=uniq_digits(used["inn"], 12),
                login=make_login(parts, used["login"]),
            ))
    return employees


def assign_specs_and_schedules(employees):
    doctors = [e for e in employees if e.position == "врач"]
    registrars = [e for e in employees if e.position == "регистратор"]
    admins = [e for e in employees if e.position == "администратор"]

    # каждая специализация из каталога закрыта хотя бы одним врачом
    for i, d in enumerate(doctors):
        d.specs.add(SPEC_ORDER[i % len(SPEC_ORDER)])
    for d in doctors:
        if random.random() < 0.6:
            d.specs.add("Терапия")
        if random.random() < 0.5:
            d.specs.add(random.choice(SPEC_ORDER))

    for d in doctors:
        shift = random.choice(DOCTOR_SHIFTS)
        days = random.sample(range(1, 7), k=random.choice([3, 4, 4, 5]))
        d.schedule = {wd: (SATURDAY_SHIFT if wd == 6 else shift) for wd in days}

    # регистраторы покрывают все дни с понедельника по субботу
    for wd in range(1, 7):
        registrars[(wd - 1) % len(registrars)].schedule[wd] = REG_SATURDAY if wd == 6 else REG_SHIFT
    for r in registrars:
        while len(r.schedule) < 4:
            wd = random.randint(1, 6)
            r.schedule[wd] = REG_SATURDAY if wd == 6 else REG_SHIFT

    for a in admins:
        a.schedule = {wd: ADMIN_SHIFT for wd in range(1, 6)}

    return doctors, registrars, admins


def pick_services(avail):
    first = random.choices(avail, [CAT_WEIGHT[s.cat] for s in avail])[0]
    chosen = [first]
    extra = [s for s in avail if s is not first and s.cat != "surgery"]
    for probability in (0.35, 0.1):
        if extra and random.random() < probability:
            s = random.choices(extra, [CAT_WEIGHT[x.cat] for x in extra])[0]
            chosen.append(s)
            extra.remove(s)
    return chosen


def appt_duration(services):
    minutes = max(CAT_MINUTES[s.cat] for s in services) + 15 * (len(services) - 1)
    return timedelta(minutes=-(-minutes // 10) * 10)


def make_reg_time(start, pet, death_cancel):
    days_before = random.choice([0, 1, 1, 2, 3, 5, 7, 10, 14, 21])
    reg = datetime.combine(start.date() - timedelta(days=days_before),
                           time(random.randint(8, 19), random.randint(0, 59)))
    reg = max(reg, datetime.combine(pet.birth, time(8)))
    if death_cancel:
        reg = min(reg, datetime.combine(pet.death, time(9)))
    if reg >= start:
        reg = start - timedelta(minutes=random.randint(5, 60))
    if reg > NOW:
        reg = NOW - timedelta(minutes=random.randint(1, 120))
    return reg


def make_cancel_time(reg, start, death=None):
    lo = reg + timedelta(minutes=5)
    if death:
        lo = max(lo, datetime.combine(death + timedelta(days=1), time(10)))
    hi = min(start - timedelta(minutes=1), NOW)
    if hi <= lo:
        return min(lo, NOW)
    return rand_dt(lo, hi)


def choose_status(start, end, death_cancel):
    if death_cancel:
        return "отменен", "смерть питомца"
    if end <= NOW:
        if random.random() < 0.88:
            return "исполнен", None
        return "отменен", random.choices(["вина владельца", "вина клиники", "прочее"], [50, 20, 30])[0]
    if start > NOW and random.random() < 0.07:
        return "отменен", random.choices(["вина владельца", "прочее", "вина клиники"], [60, 30, 10])[0]
    return "план", None


def gen_appointments(doctors, registrars, pets, start_day, end_day, fill):
    for doc in doctors:
        doc.avail = defaultdict(list)
    services_by_key = defaultdict(list)
    for s in ALL_SERVICES:
        services_by_key[(s.spec, s.species)].append(s)
    for doc in doctors:
        for spec in doc.specs:
            for species in SPECIES:
                doc.avail[species].extend(services_by_key[(spec, species)])
        doc.candidates = [p for p in pets if doc.avail.get(p.species)]

    appts = []
    busy = defaultdict(list)
    death_cancelled = set()

    day = start_day
    while day <= end_day:
        wd = day.isoweekday()
        for doc in doctors:
            if wd not in doc.schedule or not doc.candidates:
                continue
            t0, t1 = doc.schedule[wd]
            cursor = datetime.combine(day, t0)
            day_end = datetime.combine(day, t1)
            while cursor < day_end:
                appt = None
                if random.random() < fill:
                    appt = try_make_appt(doc, registrars, cursor, day_end, busy, death_cancelled)
                if appt is None:
                    cursor += SLOT
                    continue
                appts.append(appt)
                busy[appt.pet].append((appt.start, appt.end))
                cursor = appt.end + random.choice([timedelta(0), timedelta(0), timedelta(minutes=10)])
        day += timedelta(days=1)

    appts.sort(key=lambda a: a.start)
    return appts


def try_make_appt(doc, registrars, start, day_end, busy, death_cancelled):
    for _ in range(5):
        pet = random.choice(doc.candidates)
        if pet.birth > start.date():
            continue
        death_cancel = False
        if pet.death and start.date() > pet.death:
            if pet in death_cancelled or (start.date() - pet.death).days > 14:
                continue
            death_cancel = True

        services = pick_services(doc.avail[pet.species])
        end = start + appt_duration(services)
        if end > day_end:
            return None
        if any(start < e and s < end for s, e in busy[pet]):
            continue

        status, reason = choose_status(start, end, death_cancel)
        reg = make_reg_time(start, pet, death_cancel)
        appt = Appt(
            pet=pet, doctor=doc, registrator=pick_registrar(registrars, reg),
            start=start, end=end, status=status, reason=reason,
            services=services, svc_status=["не оказана"] * len(services), reg_time=reg,
        )
        if status == "исполнен":
            appt.svc_status = ["оказана"] * len(services)
            if len(services) > 1 and random.random() < 0.1:
                appt.svc_status[-1] = "не оказана"
        if status == "отменен":
            appt.cancel_time = make_cancel_time(reg, start, pet.death if death_cancel else None)
        if death_cancel:
            death_cancelled.add(pet)
        return appt
    return None


def gen_receipt(appt, seq):
    """Возвращает (строка receipt, время оплаты, время возврата) или None."""
    number = f"СЧ-{appt.start.year}-{seq:06d}"
    done_sum = sum((s.price for s, st in zip(appt.services, appt.svc_status) if st == "оказана"), Decimal(0))
    plan_sum = sum((s.price for s in appt.services), Decimal(0))

    if appt.status == "исполнен":
        recent = (TODAY - appt.start.date()).days < 14
        if random.random() < (0.25 if recent else 0.04):
            return (appt.id, number, done_sum, "не оплачен", None, None, None), None, None
        pay = min(appt.start.date() + timedelta(days=random.choice([0, 0, 0, 0, 1, 2, 3])), TODAY)
        pay_ts = appt.end + timedelta(minutes=random.randint(1, 20)) if pay == appt.start.date() \
            else datetime.combine(pay, time(random.randint(9, 19), random.randint(0, 59)))
        if random.random() < 0.03:
            partial = Decimal(int(done_sum) * random.randint(20, 60) // 100 // 100 * 100)
            refund = random.choice([done_sum, partial]) or done_sum
            refund_day = min(pay + timedelta(days=random.randint(1, 14)), TODAY)
            refund_ts = datetime.combine(refund_day, time(random.randint(9, 19), random.randint(0, 59)))
            return (appt.id, number, done_sum, "возврат", pay, refund, refund_day), pay_ts, refund_ts
        return (appt.id, number, done_sum, "оплачен", pay, None, None), pay_ts, None

    if appt.status == "отменен" and appt.reason == "вина клиники" and random.random() < 0.4:
        pay_ts = appt.reg_time + timedelta(minutes=2)
        refund_ts = max(appt.cancel_time, pay_ts)
        return (appt.id, number, plan_sum, "возврат", pay_ts.date(), plan_sum, refund_ts.date()), pay_ts, refund_ts

    if appt.status == "план" and random.random() < 0.2:
        pay_ts = appt.reg_time + timedelta(minutes=2)
        return (appt.id, number, plan_sum, "оплачен", pay_ts.date(), None, None), pay_ts, None

    return None


# =====================================================================
# Основной сценарий
# =====================================================================

ALL_SERVICES = []

GENERATED_TABLES = (
    "event_log, receipt, measurement, observation_record, observation, prescription, diagnosis, "
    "appointment_service, pet_vaccination, appointment, schedule, doctor_specialization, "
    "service, employee, pet, client"
)


def load_refs(cur):
    refs = {}
    for table in ("job_position", "specialization", "animal_species", "vaccination", "indicator"):
        cur.execute(f"SELECT id, name FROM {table}")
        refs[table] = {name: id_ for id_, name in cur.fetchall()}

    required = {
        "job_position": set(POSITIONS),
        "specialization": set(SPEC_ORDER),
        "animal_species": set(SPECIES),
        "vaccination": {s.vacc for s in ALL_SERVICES if s.vacc},
        "indicator": {IND_TEMP, IND_PULSE, IND_RESP, IND_WEIGHT},
    }
    for table, names in required.items():
        missing = names - refs[table].keys()
        if missing:
            sys.exit(f"В таблице {table} нет записей: {', '.join(sorted(missing))}. "
                     f"Сначала выполните seed.sql или поправьте названия в скрипте.")
    return refs


def run(cur, args, fake):
    global ALL_SERVICES
    ALL_SERVICES = gen_services()
    refs = load_refs(cur)

    if args.truncate:
        cur.execute(f"TRUNCATE {GENERATED_TABLES} RESTART IDENTITY")
    else:
        cur.execute("SELECT EXISTS (SELECT 1 FROM client) OR EXISTS (SELECT 1 FROM employee) "
                    "OR EXISTS (SELECT 1 FROM service)")
        if cur.fetchone()[0]:
            sys.exit("В базе уже есть сгенерированные данные. Запустите с --truncate, чтобы пересоздать их.")

    start_day = TODAY - timedelta(days=args.days_back)
    end_day = TODAY + timedelta(days=args.days_forward)
    log = EventLog()

    # --- услуги -------------------------------------------------------
    rows = [(s.name, refs["specialization"][s.spec], refs["animal_species"][s.species],
             s.price, refs["vaccination"][s.vacc] if s.vacc else None) for s in ALL_SERVICES]
    # service.name уникально в паре с видом животного, поэтому ключ — (название, id вида)
    ids = {(name, sp): id_ for id_, name, sp in insert(cur,
        "INSERT INTO service (name, id_specialization, id_species, price, id_vaccination) "
        "VALUES %s RETURNING id, name, id_species", rows, fetch=True)}
    for s in ALL_SERVICES:
        s.id = ids[(s.name, refs["animal_species"][s.species])]

    # --- клиенты и питомцы ---------------------------------------------
    clients, pets = gen_clients_and_pets(fake, args.clients, start_day)
    ids = dict((p, id_) for id_, p in insert(cur,
        "INSERT INTO client (fio, passport_number, phone, gender) VALUES %s RETURNING id, passport_number",
        [(c.fio, c.passport, c.phone, c.gender) for c in clients], fetch=True))
    for c in clients:
        c.id = ids[c.passport]

    ids = dict((vp, id_) for id_, vp in insert(cur,
        "INSERT INTO pet (nickname, id_owner, id_species, birth_date, gender, weight, "
        "vet_passport_number, death_date) VALUES %s RETURNING id, vet_passport_number",
        [(p.nickname, p.owner.id, refs["animal_species"][p.species], p.birth, p.gender,
          p.weight, p.vetpass, p.death) for p in pets], fetch=True))
    for p in pets:
        p.id = ids[p.vetpass]

    # --- сотрудники, специализации, расписание ---------------------------
    employees = gen_employees(fake, args.admins, args.registrars, args.doctors)
    doctors, registrars, admins = assign_specs_and_schedules(employees)
    ids = dict((login, id_) for id_, login in insert(cur,
        "INSERT INTO employee (fio, phone, passport_number, id_position, snils, inn, login) "
        "VALUES %s RETURNING id, login",
        [(e.fio, e.phone, e.passport, refs["job_position"][e.position], e.snils, e.inn, e.login)
         for e in employees], fetch=True))
    for e in employees:
        e.id = ids[e.login]

    insert(cur, "INSERT INTO doctor_specialization (id_employee, id_specialization) VALUES %s",
           [(d.id, refs["specialization"][s]) for d in doctors for s in sorted(d.specs)])
    insert(cur, "INSERT INTO schedule (id_employee, weekday, start_time, end_time) VALUES %s",
           [(e.id, wd, t0, t1) for e in employees for wd, (t0, t1) in sorted(e.schedule.items())])

    # --- приемы ----------------------------------------------------------
    appts = gen_appointments(doctors, registrars, pets, start_day, end_day, args.fill)
    ids = {(pid, st): id_ for id_, pid, st in insert(cur,
        "INSERT INTO appointment (id_pet, id_doctor, id_registrator, start_appt, end_appt, status, "
        "cancel_reason) VALUES %s RETURNING id, id_pet, start_appt",
        [(a.pet.id, a.doctor.id, a.registrator.id, a.start, a.end, a.status, a.reason) for a in appts],
        fetch=True)}
    for a in appts:
        a.id = ids[(a.pet.id, a.start)]

    insert(cur, "INSERT INTO appointment_service (id_appointment, id_service, status) VALUES %s",
           [(a.id, s.id, st) for a in appts for s, st in zip(a.services, a.svc_status)])

    # --- диагнозы, рецепты, прививки, наблюдения, события по приемам ---------
    diag_rows, rx_rows, vac_rows, obs_plans = [], [], [], []
    vac_keys = set()
    cashiers = admins + registrars

    for a in appts:
        pet_label = f"{a.pet.nickname} ({a.pet.species.lower()}, ветпаспорт {a.pet.vetpass})"
        log.add(a.registrator, a.reg_time, "регистрация приема",
                f"Прием #{a.id}: {pet_label} -> {short_name(a.doctor.fio)}, {a.start:%Y-%m-%d %H:%M}")

        if a.status == "отменен":
            who = a.registrator if a.reason != "вина клиники" else random.choice([a.registrator, a.doctor])
            log.add(who, a.cancel_time, "изменение приема", f"Прием #{a.id}: план -> отменен ({a.reason})")
            continue
        if a.status != "исполнен":
            continue

        done = [s for s, st in zip(a.services, a.svc_status) if st == "оказана"]
        ts = a.end - timedelta(minutes=5)
        for s in done:
            log.add(a.doctor, ts, "изменение услуги в приеме", f"Прием #{a.id}: «{s.name} ({s.species.lower()})» -> оказана")

        primary = done[0]
        diag = random.choice(primary.diags)
        diag_rows.append((a.id, diag))
        log.add(a.doctor, ts, "изменение диагноза", f"Прием #{a.id}: {diag}")
        others = [s for s in done[1:] if s.diags is not primary.diags]
        if others and random.random() < 0.3:
            extra = random.choice(others[0].diags)
            if extra != diag:
                diag_rows.append((a.id, extra))
                log.add(a.doctor, ts, "изменение диагноза", f"Прием #{a.id}: {extra}")

        if primary.rxs and (primary.cat == "surgery" or random.random() < 0.6):
            rx = random.choice(primary.rxs)
            rx_rows.append((a.id, rx))
            log.add(a.doctor, ts, ACTION_PRESCRIPTION, f"Прием #{a.id}: {rx}")

        for s in done:
            if s.vacc:
                key = (a.pet.id, s.vacc, a.start.date())
                if key not in vac_keys:
                    vac_keys.add(key)
                    exp = a.start.date() + timedelta(days=365)
                    vac_rows.append((a.pet.id, refs["vaccination"][s.vacc], a.start.date(), exp, a.id))
                    log.add(a.doctor, ts, "изменение прививки",
                            f"{a.pet.nickname}: {s.vacc}, действует до {exp}")

        log.add(a.doctor, a.end, "изменение приема", f"Прием #{a.id}: план -> исполнен")

        if any(s.cat == "surgery" for s in done) and random.random() < 0.7:
            o_start = a.end
            o_end = o_start + timedelta(hours=random.randint(4, 60))
            # наблюдение, которое еще не закончилось, хранится с end_observ = NULL
            obs_plans.append((a, o_start, o_end if o_end <= NOW else None))

    # исторические прививки (сделаны до начала периода, без приема)
    vacc_by_species = defaultdict(set)
    for s in ALL_SERVICES:
        if s.vacc:
            vacc_by_species[s.species].add(s.vacc)
    for p in pets:
        options = sorted(vacc_by_species.get(p.species, ()))
        lo = p.birth + timedelta(days=90)
        hi = min(start_day - timedelta(days=1), TODAY)
        if not options or lo > hi or random.random() > 0.5:
            continue
        d = rand_date(lo, hi)
        for v in random.sample(options, k=random.randint(1, min(2, len(options)))):
            key = (p.id, v, d)
            if key not in vac_keys:
                vac_keys.add(key)
                vac_rows.append((p.id, refs["vaccination"][v], d, d + timedelta(days=365), None))

    insert(cur, "INSERT INTO diagnosis (id_appointment, description) VALUES %s", diag_rows)
    insert(cur, "INSERT INTO prescription (id_appointment, prescription_text) VALUES %s", rx_rows)
    insert(cur, "INSERT INTO pet_vaccination (id_pet, id_vaccination, date, expiration_date, "
                "id_appointment) VALUES %s", vac_rows)

    # --- наблюдения --------------------------------------------------------
    ids = dict((aid, id_) for id_, aid in insert(cur,
        "INSERT INTO observation (id_pet, id_appointment_start, start_observ, end_observ) "
        "VALUES %s RETURNING id, id_appointment_start",
        [(a.pet.id, a.id, s, e) for a, s, e in obs_plans], fetch=True))

    rec_rows, meas_plans = [], []   # meas_plans: (id_observation, record_time, показатель, значение)
    for a, o_start, o_end in obs_plans:
        obs_id = ids[a.id]
        log.add(a.doctor, o_start, "изменение наблюдения",
                f"Наблюдение #{obs_id}: {a.pet.nickname}, начато {o_start:%Y-%m-%d %H:%M}")
        total = int((min(o_end or NOW, NOW) - o_start).total_seconds() // 60)
        offsets = sorted(random.sample(range(10, total + 1, 10), k=min(random.randint(3, 8), total // 10)))

        # после операции показатели повышены и постепенно возвращаются к норме
        norm = VITALS[a.pet.species]
        current, target = {}, {}
        for ind, (lo, hi) in norm.items():
            span = hi - lo
            current[ind] = random.uniform(hi - 0.1 * span, hi + 0.4 * span)
            target[ind] = random.uniform(lo + 0.2 * span, hi - 0.2 * span)
        base_weight = float(a.pet.weight) if a.pet.weight else None

        for m in offsets:
            ts = o_start + timedelta(minutes=m)
            doc = a.doctor if random.random() < 0.6 else random.choice(doctors)
            text = random.choice(OBS_TEXTS)
            rec_rows.append((obs_id, doc.id, ts, text))
            log.add(doc, ts, "изменение замера наблюдения", f"Наблюдение #{obs_id}: {text}")

            for ind, (lo, hi) in norm.items():
                span = hi - lo
                current[ind] += (target[ind] - current[ind]) * 0.35 + random.gauss(0, 0.05 * span)
                if ind == IND_TEMP or random.random() < 0.7:
                    digits = 1 if ind == IND_TEMP else 0
                    meas_plans.append((obs_id, ts, ind, Decimal(str(round(current[ind], digits)))))
            if base_weight and random.random() < 0.4:
                w = max(round(base_weight * (1 + random.gauss(0, 0.01)), 2), 0.01)
                meas_plans.append((obs_id, ts, IND_WEIGHT, Decimal(str(w))))

        if o_end:
            log.add(a.doctor, o_end, "изменение наблюдения",
                    f"Наблюдение #{obs_id}: завершено {o_end:%Y-%m-%d %H:%M}")

    rec_ids = {(oid, rt): id_ for id_, oid, rt in insert(cur,
        "INSERT INTO observation_record (id_observation, id_doctor, record_time, description) "
        "VALUES %s RETURNING id, id_observation, record_time", rec_rows, fetch=True)}
    insert(cur, "INSERT INTO measurement (id_observation_record, id_indicator, value) VALUES %s",
           [(rec_ids[(oid, ts)], refs["indicator"][ind], val) for oid, ts, ind, val in meas_plans])

    # --- счета ----------------------------------------------------------
    receipt_rows, seq = [], 0
    for a in appts:
        result = gen_receipt(a, seq + 1)
        if result is None:
            continue
        seq += 1
        row, pay_ts, refund_ts = result
        receipt_rows.append(row)
        if pay_ts:
            log.add(random.choice(cashiers), pay_ts, "изменение счета",
                    f"Счет {row[1]}: не оплачен -> оплачен, {row[2]} руб.")
        if refund_ts:
            log.add(random.choice(cashiers), refund_ts, "изменение счета",
                    f"Счет {row[1]}: возврат {row[5]} руб.")
    insert(cur, "INSERT INTO receipt (id_appointment, receipt_number, amount, status, payment_date, "
                "refund_amount, refund_date) VALUES %s", receipt_rows)

    # --- события по клиентам и питомцам ------------------------------------
    first_reg = {}
    for a in appts:
        if a.pet not in first_reg or a.reg_time < first_reg[a.pet]:
            first_reg[a.pet] = a.reg_time

    for c in clients:
        firsts = [first_reg[p] for p in c.pets if p in first_reg]
        if firsts:
            c_reg = min(firsts) - timedelta(days=random.randint(0, 30), minutes=random.randint(5, 300))
        else:
            c_reg = rand_dt(datetime.combine(start_day, time(9)), NOW)
        c_reg = min(c_reg, NOW)
        reg_emp = pick_registrar(registrars, c_reg)
        log.add(reg_emp, c_reg, "регистрация клиента", f"Клиент: {c.fio}, паспорт {c.passport}")

        for i, p in enumerate(c.pets):
            p_reg = max(c_reg + timedelta(minutes=3 * (i + 1)), datetime.combine(p.birth, time(9)))
            if p in first_reg and p_reg >= first_reg[p]:
                p_reg = first_reg[p] - timedelta(minutes=2)
            log.add(reg_emp, p_reg, "регистрация питомца",
                    f"Питомец: {p.nickname} ({p.species.lower()}), ветпаспорт {p.vetpass}, владелец {short_name(c.fio)}")
            if p.death:
                d_ts = datetime.combine(p.death + timedelta(days=1), time(random.randint(9, 18), random.randint(0, 59)))
                log.add(pick_registrar(registrars, d_ts), d_ts, "изменение питомца",
                        f"{p.nickname}: указана дата смерти {p.death}")

        if random.random() < 0.1 and c_reg < NOW:
            ch_ts = rand_dt(c_reg + timedelta(minutes=10), NOW)
            log.add(pick_registrar(registrars, ch_ts), ch_ts, "изменение клиента",
                    f"Клиент {short_name(c.fio)}: обновлены контактные данные")

    insert(cur, "INSERT INTO event_log (id_employee, event_time, action_type, change_data) VALUES %s",
           log.rows)

    # --- итог -----------------------------------------------------------
    print(f"Период: {start_day} — {end_day}")
    print(f"Повторить эти же данные: --seed {args.seed} --now \"{NOW:%Y-%m-%d %H:%M}\"")
    for table in ("service", "client", "pet", "employee", "doctor_specialization", "schedule",
                  "appointment", "appointment_service", "diagnosis", "prescription",
                  "pet_vaccination", "observation", "observation_record", "measurement", "receipt", "event_log"):
        cur.execute(f"SELECT count(*) FROM {table}")
        print(f"  {table:<22} {cur.fetchone()[0]:>7}")


def parse_args():
    ap = argparse.ArgumentParser(description="Генерация тестовых данных для БД ветклиники")
    ap.add_argument("--dsn", default=None,
                    help="строка подключения psycopg2; если не указана, берутся DB_* из начала файла")
    ap.add_argument("--seed", type=int, default=42, help="зерно генератора случайных чисел")
    ap.add_argument("--clients", type=int, default=500, help="количество клиентов")
    ap.add_argument("--doctors", type=int, default=8)
    ap.add_argument("--registrars", type=int, default=3)
    ap.add_argument("--admins", type=int, default=1)
    ap.add_argument("--days-back", type=int, default=365, help="на сколько дней назад генерировать приемы")
    ap.add_argument("--days-forward", type=int, default=30, help="на сколько дней вперед (план)")
    ap.add_argument("--fill", type=float, default=0.15,
                    help="доля занятых получасовых слотов в расписании врача (0..1)")
    ap.add_argument("--now", default=None,
                    help="«текущий момент» генерации, например \"2026-10-28 12:00\". "
                         "С тем же --seed и --now данные получаются одинаковыми в любой день")
    ap.add_argument("--truncate", action="store_true",
                    help="очистить сгенерированные таблицы перед генерацией (справочники не трогаются)")
    args = ap.parse_args()
    if args.now:
        try:
            args.now = datetime.strptime(args.now, "%Y-%m-%d %H:%M")
        except ValueError:
            ap.error("--now нужно указывать в формате \"ГГГГ-ММ-ДД ЧЧ:ММ\"")
    if args.doctors < 1 or args.registrars < 1:
        ap.error("нужен хотя бы один врач и один регистратор")
    return args


def main():
    global NOW, TODAY
    args = parse_args()
    if args.now:
        NOW = args.now
        TODAY = NOW.date()
    random.seed(args.seed)
    Faker.seed(args.seed)
    fake = Faker("ru_RU")

    if args.dsn:
        conn = psycopg2.connect(args.dsn)
    else:
        conn = psycopg2.connect(dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
                                host=DB_HOST, port=DB_PORT)
    try:
        with conn:                      # commit при успехе, rollback при ошибке
            with conn.cursor() as cur:
                run(cur, args, fake)
        print("Готово.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()