from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Boolean, ForeignKey, Float, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

# Настройка базы данных
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://trellis:trellis_password@localhost:5432/trellis")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Модели данных
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    name = Column(String)
    password_hash = Column(String)  # Хешированный пароль
    role = Column(String)  # admin, doctor, nurse, staff
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

class Patient(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String)
    last_name = Column(String)
    date_of_birth = Column(DateTime)
    gender = Column(String)
    phone = Column(String)
    email = Column(String)
    address = Column(Text)
    insurance_id = Column(String)
    medical_record_number = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    documents = relationship("Document", back_populates="patient")
    prior_auths = relationship("PriorAuth", back_populates="patient")

class Document(Base):
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String)
    file_path = Column(String)
    file_type = Column(String)  # pdf, jpg, png, etc.
    extracted_text = Column(Text)
    structured_data = Column(JSON)  # JSON строка с структурированными данными
    patient_id = Column(Integer, ForeignKey("patients.id"))
    status = Column(String)  # processing, processed, error
    confidence_score = Column(Float)  # Уверенность ИИ в обработке
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)
    
    # Связи
    patient = relationship("Patient", back_populates="documents")

class PriorAuth(Base):
    __tablename__ = "prior_auths"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    procedure_code = Column(String)  # CPT код
    diagnosis_code = Column(String)  # ICD-10 код
    insurance_provider = Column(String)
    requested_date = Column(DateTime)
    status = Column(String)  # pending, approved, denied, expired
    approval_number = Column(String)
    approved_at = Column(DateTime)
    denied_at = Column(DateTime)
    denial_reason = Column(Text)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    patient = relationship("Patient", back_populates="prior_auths")

class ClinicalData(Base):
    __tablename__ = "clinical_data"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    document_id = Column(Integer, ForeignKey("documents.id"))
    data_type = Column(String)  # diagnosis, medication, lab_result, etc.
    value = Column(Text)
    unit = Column(String)
    reference_range = Column(String)
    date_recorded = Column(DateTime)
    confidence_score = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

class Analytics(Base):
    __tablename__ = "analytics"
    
    id = Column(Integer, primary_key=True, index=True)
    metric_name = Column(String)
    metric_value = Column(Float)
    date_recorded = Column(DateTime)
    category = Column(String)  # efficiency, quality, cost, etc.
    created_at = Column(DateTime, default=datetime.utcnow)

# Функция для получения сессии БД
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
