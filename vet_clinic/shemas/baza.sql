SET client_encoding = 'UTF8';
DROP TABLE IF EXISTS
    measurement, indicator,
    schedule, event_log, receipt, observation_record, observation,
    prescription, diagnosis, appointment_service, pet_vaccination,
    appointment, service, doctor_specialization, employee, pet,
    specialization, job_position, vaccination, animal_species, client
CASCADE;

DROP TYPE IF EXISTS tp_gender;

CREATE TYPE tp_gender AS ENUM ('M', 'F');

CREATE TABLE client (
    id              INTEGER GENERATED ALWAYS AS IDENTITY,
    fio             VARCHAR(60) NOT NULL,
    passport_number CHAR(10)    NOT NULL,
    phone           VARCHAR(12) NOT NULL,
    gender          tp_gender NOT NULL,
    CONSTRAINT pk_client PRIMARY KEY (id),
    CONSTRAINT ak_client_passport UNIQUE (passport_number),
    CONSTRAINT chk_client_passport CHECK (passport_number ~ '^[0-9]{10}$'),
    CONSTRAINT chk_client_phone CHECK (phone ~ '^\+7[0-9]{10}$')
);

CREATE TABLE animal_species (
    id      INTEGER GENERATED ALWAYS AS IDENTITY,
    name    VARCHAR(60) NOT NULL,
    CONSTRAINT pk_species PRIMARY KEY (id),
    CONSTRAINT ak_species_name UNIQUE (name)
);

CREATE TABLE vaccination (
    id      INTEGER GENERATED ALWAYS AS IDENTITY,
    name    VARCHAR(80) NOT NULL,
    CONSTRAINT pk_vacc PRIMARY KEY (id),
    CONSTRAINT ak_vacc_name UNIQUE (name)
);

CREATE TABLE job_position (
    id       INTEGER GENERATED ALWAYS AS IDENTITY,
    name     VARCHAR(60) NOT NULL,
    CONSTRAINT pk_jop_posit PRIMARY KEY (id),
    CONSTRAINT ak_job_posit_name UNIQUE (name),
    CONSTRAINT chk_job_posit_name CHECK (name IN ('администратор', 'врач', 'регистратор'))
);

CREATE TABLE specialization (
    id      INTEGER GENERATED ALWAYS AS IDENTITY,
    name    VARCHAR(80) NOT NULL,
    CONSTRAINT pk_spec PRIMARY KEY (id),
    CONSTRAINT ak_spec UNIQUE (name)
);

CREATE TABLE pet (
    id                      INT GENERATED ALWAYS AS IDENTITY,
    nickname                VARCHAR(60) NOT NULL,
    id_owner                INT NOT NULL,
    id_species              INT NOT NULL,
    birth_date              DATE NOT NULL,
    gender                  tp_gender NOT NULL,
    weight                  NUMERIC(5, 2) NULL,
    vet_passport_number     VARCHAR(20) NOT NULL,
    death_date              DATE NULL,
    CONSTRAINT pk_pet PRIMARY KEY (id),
    CONSTRAINT ak_pet_vetpass UNIQUE (vet_passport_number),
    CONSTRAINT chk_pet_vetpass CHECK (vet_passport_number ~ '[0-9]{20}'),
    CONSTRAINT chk_pet_weight CHECK (weight IS NULL OR weight > 0),
    CONSTRAINT chk_pet_death CHECK (death_date IS NULL OR death_date >= birth_date),
    CONSTRAINT fk_pet_owner FOREIGN KEY (id_owner) REFERENCES client(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pet_species FOREIGN KEY (id_species) REFERENCES animal_species(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE employee (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    fio                 VARCHAR(60) NOT NULL,
    phone               VARCHAR(12) NOT NULL,
    passport_number     CHAR(10) NOT NULL,
    id_position         INT NOT NULL,
    snils               VARCHAR(11)   NOT NULL,
    inn                 VARCHAR(12)     NOT NULL,
    login               VARCHAR(30)   NOT NULL,
    CONSTRAINT pk_employee PRIMARY KEY (id),
    CONSTRAINT ak_employee_passport UNIQUE (passport_number),
    CONSTRAINT ak_employee_snils UNIQUE (snils),
    CONSTRAINT ak_employee_inn UNIQUE (inn),
    CONSTRAINT ak_employee_login UNIQUE (login),
    CONSTRAINT chk_employee_phone CHECK (phone ~ '^\+7[0-9]{10}$'),
    CONSTRAINT chk_employee_passport CHECK (passport_number ~ '^[0-9]{10}$'),
    CONSTRAINT chk_employee_snils CHECK (snils ~ '^[0-9]{11}$'),
    CONSTRAINT chk_employee_inn CHECK (inn ~ '^[0-9]{12}$'),
    CONSTRAINT fk_employee_position FOREIGN KEY (id_position) REFERENCES job_position(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE doctor_specialization (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_employee         INT NOT NULL,
    id_specialization   INT NOT NULL,
    CONSTRAINT pk_doc_spec PRIMARY KEY (id),
    CONSTRAINT ak_doc_spec UNIQUE (id_employee, id_specialization),
    CONSTRAINT fk_doc_spec_emp FOREIGN KEY (id_employee) REFERENCES employee(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_doc_spec_spec FOREIGN KEY (id_specialization) REFERENCES specialization(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE service (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    name                VARCHAR(100) NOT NULL,
    id_specialization   INT NOT NULL,
    id_species          INT NOT NULL,
    price               NUMERIC(10,2) NOT NULL,
    id_vaccination      INT NULL,
    CONSTRAINT pk_service PRIMARY KEY (id),
    CONSTRAINT ak_service_name UNIQUE (name, id_species),
    CONSTRAINT chk_service_price CHECK (price >= 0),
    CONSTRAINT fk_service_spec FOREIGN KEY (id_specialization) REFERENCES specialization(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_service_species FOREIGN KEY (id_species) REFERENCES animal_species(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_service_vacc FOREIGN KEY (id_vaccination) REFERENCES vaccination(id) ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE appointment (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_pet              INT NOT NULL,
    id_doctor           INT NOT NULL,
    id_registrator      INT NOT NULL,
    start_appt          TIMESTAMP NOT NULL,
    end_appt            TIMESTAMP NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'план',
    cancel_reason       VARCHAR(20) NULL,
    CONSTRAINT pk_appt PRIMARY KEY (id),
    CONSTRAINT chk_appt_status CHECK (status IN ('план', 'исполнен', 'отменен')),
    CONSTRAINT ak_appt_slot UNIQUE (id_pet, start_appt),
    CONSTRAINT chk_appt_end CHECK (end_appt > start_appt),
    CONSTRAINT chk_appt_cancel CHECK ((status = 'отменен' AND cancel_reason IS NOT NULL) OR (status <> 'отменен' AND cancel_reason IS NULL)),
    CONSTRAINT chk_appt_cancel_reason CHECK (cancel_reason IN ('вина клиники','вина владельца','смерть питомца','прочее')),
    CONSTRAINT fk_appt_pet FOREIGN KEY (id_pet) REFERENCES pet(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_appt_doctor FOREIGN KEY (id_doctor) REFERENCES employee(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_appt_registrator FOREIGN KEY (id_registrator) REFERENCES employee(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE pet_vaccination (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_pet              INT NOT NULL,
    id_vaccination      INT NOT NULL,
    date                DATE NOT NULL,
    expiration_date     DATE NULL,
    id_appointment      INT NULL,
    CONSTRAINT pk_pet_vacc PRIMARY KEY (id),
    CONSTRAINT ak_pet_vacc UNIQUE (id_pet, id_vaccination, date),
    CONSTRAINT chk_pet_vacc_expiration CHECK (expiration_date IS NULL OR expiration_date > date),
    CONSTRAINT fk_pet_vacc_pet FOREIGN KEY (id_pet) REFERENCES pet(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pet_vacc_vacc FOREIGN KEY (id_vaccination) REFERENCES vaccination(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pet_vacc_appt FOREIGN KEY (id_appointment) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE appointment_service (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_appointment      INT NOT NULL,
    id_service          INT NOT NULL,
    status      VARCHAR(20) NOT NULL DEFAULT 'не оказана',
    CONSTRAINT pk_appt_service PRIMARY KEY (id),
    CONSTRAINT ak_appt_service UNIQUE (id_appointment, id_service),
    CONSTRAINT chk_appt_serv_status CHECK (status IN ('оказана', 'не оказана')),
    CONSTRAINT fk_app_serv_appt FOREIGN KEY (id_appointment) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_app_serv_serv FOREIGN KEY (id_service) REFERENCES service(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE diagnosis (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_appointment      INT NOT NULL,
    description         TEXT NOT NULL,
    CONSTRAINT pk_diagnosis PRIMARY KEY (id),
    CONSTRAINT fk_diag_appt FOREIGN KEY (id_appointment) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE prescription (
    id                  INT GENERATED ALWAYS AS IDENTITY,
    id_appointment      INT NOT NULL,
    prescription_text   TEXT NOT NULL,
    CONSTRAINT pk_prescription PRIMARY KEY (id),
    CONSTRAINT fk_presc_appt FOREIGN KEY (id_appointment) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE observation (
    id                      INT GENERATED ALWAYS AS IDENTITY,
    id_pet                  INT NOT NULL,
    id_appointment_start    INT NOT NULL,
    start_observ            TIMESTAMP NOT NULL,
    end_observ              TIMESTAMP NULL,
    CONSTRAINT pk_observation PRIMARY KEY (id),
    CONSTRAINT ak_obs_pet_start UNIQUE (id_pet, start_observ),
    CONSTRAINT ak_obs_appt UNIQUE (id_appointment_start),
    CONSTRAINT chk_obs_end CHECK (end_observ >= start_observ),
    CONSTRAINT fk_obs_pet FOREIGN KEY (id_pet) REFERENCES pet(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_obs_appt FOREIGN KEY (id_appointment_start) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE observation_record (
    id             INT GENERATED ALWAYS AS IDENTITY,
    id_observation INT NOT NULL,
    id_doctor      INT NOT NULL,
    record_time    TIMESTAMP NOT NULL,
    description    TEXT NOT NULL,
    CONSTRAINT pk_obs_rec PRIMARY KEY (id),
    CONSTRAINT ak_obs_rec UNIQUE (id_observation, record_time),
    CONSTRAINT fk_or_obs FOREIGN KEY (id_observation) REFERENCES observation(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_or_doctor FOREIGN KEY (id_doctor) REFERENCES employee(id)    ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE indicator (
    id      INT GENERATED ALWAYS AS IDENTITY,
    name    VARCHAR(60) NOT NULL,
    unit    VARCHAR(20) NOT NULL,
    CONSTRAINT pk_indicator PRIMARY KEY (id),
    CONSTRAINT ak_indicator_name UNIQUE (name)
);

CREATE TABLE measurement (
    id                      INT GENERATED ALWAYS AS IDENTITY,
    id_observation_record   INT NOT NULL,
    id_indicator            INT NOT NULL,
    value                   NUMERIC(8, 2) NOT NULL,
    CONSTRAINT pk_measurement PRIMARY KEY (id),
    CONSTRAINT ak_measurement UNIQUE (id_observation_record, id_indicator),
    CONSTRAINT fk_meas_record FOREIGN KEY (id_observation_record) REFERENCES observation_record(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_meas_indicator FOREIGN KEY (id_indicator) REFERENCES indicator(id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE receipt (
    id_appointment  INT NOT NULL,
    receipt_number  VARCHAR(20) NOT NULL,
    amount          NUMERIC(10,2) NOT NULL,
    status          VARCHAR(15) NOT NULL DEFAULT 'не оплачен',
    payment_date    DATE NULL,
    refund_amount   NUMERIC(10,2) NULL,
    refund_date     DATE NULL,
    CONSTRAINT pk_receipt PRIMARY KEY (id_appointment),
    CONSTRAINT ak_receipt_num UNIQUE (receipt_number),
    CONSTRAINT chk_receipt_status CHECK (status IN ('не оплачен', 'оплачен', 'возврат')),
    CONSTRAINT chk_receipt_amount CHECK (amount >= 0 AND (refund_amount IS NULL OR refund_amount > 0)),
    CONSTRAINT chk_receipt_status_info CHECK ((status = 'не оплачен' AND payment_date IS NULL AND refund_amount IS NULL AND refund_date IS NULL)
                                    OR (status = 'оплачен' AND payment_date IS NOT NULL AND refund_amount IS NULL AND refund_date IS NULL)
                                    OR (status = 'возврат' AND payment_date IS NOT NULL AND refund_amount IS NOT NULL AND refund_date IS NOT NULL)),
    CONSTRAINT fk_receipt_appt FOREIGN KEY (id_appointment) REFERENCES appointment(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE event_log (
    id              INT GENERATED ALWAYS AS IDENTITY,
    id_employee     INT NOT NULL,
    event_time      TIMESTAMP NOT NULL DEFAULT now(),
    action_type     VARCHAR(30) NOT NULL,
    change_data     TEXT NOT NULL,
    CONSTRAINT pk_event_log PRIMARY KEY (id),
    CONSTRAINT chk_event_log_action CHECK (action_type IN (
        'регистрация клиента',
        'изменение клиента',
        'регистрация питомца',
        'изменение питомца',
        'регистрация приема',
        'изменение приема',
        'изменение услуги в приеме',
        'изменение диагноза',
        'изменение рецепта',
        'изменение наблюдения',
        'изменение замера наблюдения',
        'изменение прививки',
        'изменение счета')),
    CONSTRAINT fk_log_emp FOREIGN KEY (id_employee) REFERENCES employee(id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE schedule (
    id          INT GENERATED ALWAYS AS IDENTITY,
    id_employee INT NOT NULL,
    weekday     INT NOT NULL,
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    CONSTRAINT pk_schedule PRIMARY KEY (id),
    CONSTRAINT ak_schedule UNIQUE (id_employee, weekday, start_time),
    CONSTRAINT chk_sched_day  CHECK (weekday BETWEEN 1 AND 7),
    CONSTRAINT chk_sched_time CHECK (end_time > start_time),
    CONSTRAINT fk_sched_emp FOREIGN KEY (id_employee) REFERENCES employee(id) ON UPDATE CASCADE ON DELETE CASCADE
);