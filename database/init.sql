-- Создание базы данных Trellis
CREATE DATABASE trellis;

-- Подключение к базе данных
\c trellis;

-- Создание расширений
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Создание таблиц
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'staff',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(255) NOT NULL,
    last_name VARCHAR(255) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(10) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(255),
    address TEXT,
    insurance_id VARCHAR(255),
    medical_record_number VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_type VARCHAR(50),
    extracted_text TEXT,
    structured_data JSONB,
    patient_id INTEGER REFERENCES patients(id),
    status VARCHAR(50) DEFAULT 'processing',
    confidence_score DECIMAL(3,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prior_auths (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER REFERENCES patients(id) NOT NULL,
    procedure_code VARCHAR(20) NOT NULL,
    diagnosis_code VARCHAR(20) NOT NULL,
    insurance_provider VARCHAR(255) NOT NULL,
    requested_date DATE NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    approval_number VARCHAR(255),
    approved_at TIMESTAMP,
    denied_at TIMESTAMP,
    denial_reason TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clinical_data (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER REFERENCES patients(id) NOT NULL,
    document_id INTEGER REFERENCES documents(id),
    data_type VARCHAR(50) NOT NULL,
    value TEXT NOT NULL,
    unit VARCHAR(50),
    reference_range VARCHAR(100),
    date_recorded TIMESTAMP NOT NULL,
    confidence_score DECIMAL(3,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS analytics (
    id SERIAL PRIMARY KEY,
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(10,2) NOT NULL,
    date_recorded TIMESTAMP NOT NULL,
    category VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Создание индексов для оптимизации
CREATE INDEX IF NOT EXISTS idx_patients_name ON patients(first_name, last_name);
CREATE INDEX IF NOT EXISTS idx_patients_insurance ON patients(insurance_id);
CREATE INDEX IF NOT EXISTS idx_documents_patient ON documents(patient_id);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_created ON documents(created_at);
CREATE INDEX IF NOT EXISTS idx_prior_auths_patient ON prior_auths(patient_id);
CREATE INDEX IF NOT EXISTS idx_prior_auths_status ON prior_auths(status);
CREATE INDEX IF NOT EXISTS idx_prior_auths_created ON prior_auths(created_at);
CREATE INDEX IF NOT EXISTS idx_clinical_data_patient ON clinical_data(patient_id);
CREATE INDEX IF NOT EXISTS idx_clinical_data_type ON clinical_data(data_type);
CREATE INDEX IF NOT EXISTS idx_analytics_date ON analytics(date_recorded);
CREATE INDEX IF NOT EXISTS idx_analytics_category ON analytics(category);

-- Индексы для полнотекстового поиска
CREATE INDEX IF NOT EXISTS idx_documents_text_search ON documents USING gin(to_tsvector('russian', extracted_text));
CREATE INDEX IF NOT EXISTS idx_structured_data_search ON documents USING gin(structured_data);

-- Создание триггеров для обновления updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_patients_updated_at BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_documents_updated_at BEFORE UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_prior_auths_updated_at BEFORE UPDATE ON prior_auths
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Вставка тестовых данных
INSERT INTO users (email, name, role) VALUES
('admin@trellis.com', 'Администратор', 'admin'),
('doctor@trellis.com', 'Доктор Иванов', 'doctor'),
('nurse@trellis.com', 'Медсестра Петрова', 'nurse');

INSERT INTO patients (first_name, last_name, date_of_birth, gender, phone, email, insurance_id) VALUES
('Иван', 'Петров', '1985-03-15', 'male', '+7-900-123-45-67', 'ivan.petrov@email.com', 'INS001'),
('Мария', 'Сидорова', '1990-07-22', 'female', '+7-900-234-56-78', 'maria.sidorova@email.com', 'INS002'),
('Алексей', 'Козлов', '1978-11-08', 'male', '+7-900-345-67-89', 'alexey.kozlov@email.com', 'INS003');

-- Создание представлений для аналитики
CREATE OR REPLACE VIEW v_document_stats AS
SELECT 
    DATE(created_at) as date,
    COUNT(*) as total_documents,
    COUNT(CASE WHEN status = 'processed' THEN 1 END) as processed_documents,
    AVG(confidence_score) as avg_confidence,
    AVG(EXTRACT(EPOCH FROM (processed_at - created_at))/60) as avg_processing_minutes
FROM documents
GROUP BY DATE(created_at)
ORDER BY date DESC;

CREATE OR REPLACE VIEW v_prior_auth_stats AS
SELECT 
    DATE(created_at) as date,
    COUNT(*) as total_requests,
    COUNT(CASE WHEN status = 'approved' THEN 1 END) as approved_requests,
    COUNT(CASE WHEN status = 'denied' THEN 1 END) as denied_requests,
    COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending_requests,
    ROUND(COUNT(CASE WHEN status = 'approved' THEN 1 END) * 100.0 / COUNT(*), 2) as approval_rate
FROM prior_auths
GROUP BY DATE(created_at)
ORDER BY date DESC;

CREATE OR REPLACE VIEW v_patient_summary AS
SELECT 
    p.id,
    p.first_name,
    p.last_name,
    p.date_of_birth,
    p.gender,
    COUNT(DISTINCT d.id) as document_count,
    COUNT(DISTINCT pa.id) as prior_auth_count,
    COUNT(CASE WHEN pa.status = 'approved' THEN 1 END) as approved_auths
FROM patients p
LEFT JOIN documents d ON p.id = d.patient_id
LEFT JOIN prior_auths pa ON p.id = pa.patient_id
GROUP BY p.id, p.first_name, p.last_name, p.date_of_birth, p.gender;

-- Создание функций для аналитики
CREATE OR REPLACE FUNCTION get_approval_rate_by_insurance()
RETURNS TABLE(insurance_provider VARCHAR, total_requests BIGINT, approved_requests BIGINT, approval_rate NUMERIC) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        pa.insurance_provider,
        COUNT(*) as total_requests,
        COUNT(CASE WHEN pa.status = 'approved' THEN 1 END) as approved_requests,
        ROUND(COUNT(CASE WHEN pa.status = 'approved' THEN 1 END) * 100.0 / COUNT(*), 2) as approval_rate
    FROM prior_auths pa
    GROUP BY pa.insurance_provider
    ORDER BY approval_rate DESC;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION get_processing_trend(days INTEGER DEFAULT 30)
RETURNS TABLE(date DATE, document_count BIGINT, avg_processing_minutes NUMERIC) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        DATE(d.created_at) as date,
        COUNT(*) as document_count,
        ROUND(AVG(EXTRACT(EPOCH FROM (d.processed_at - d.created_at))/60), 2) as avg_processing_minutes
    FROM documents d
    WHERE d.created_at >= CURRENT_DATE - INTERVAL '1 day' * days
    GROUP BY DATE(d.created_at)
    ORDER BY date DESC;
END;
$$ LANGUAGE plpgsql;

-- Создание ролей и прав доступа
CREATE ROLE trellis_readonly;
CREATE ROLE trellis_readwrite;

-- Права для чтения
GRANT SELECT ON ALL TABLES IN SCHEMA public TO trellis_readonly;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO trellis_readonly;

-- Права для чтения и записи
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO trellis_readwrite;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO trellis_readwrite;

-- Создание пользователя для приложения
CREATE USER trellis_app WITH PASSWORD 'trellis_password';
GRANT trellis_readwrite TO trellis_app;

-- Комментарии к таблицам
COMMENT ON TABLE users IS 'Пользователи системы Trellis';
COMMENT ON TABLE patients IS 'Пациенты медицинского учреждения';
COMMENT ON TABLE documents IS 'Медицинские документы и результаты их обработки';
COMMENT ON TABLE prior_auths IS 'Запросы на предварительные разрешения';
COMMENT ON TABLE clinical_data IS 'Клинические данные, извлеченные из документов';
COMMENT ON TABLE analytics IS 'Метрики и аналитика системы';
