from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
import os
from datetime import datetime
import uuid

from database import get_db, engine
from models import Document, Patient, PriorAuth, User
from schemas import (
    DocumentCreate, DocumentResponse, 
    PatientCreate, PatientResponse,
    PriorAuthCreate, PriorAuthResponse,
    UserCreate, UserResponse
)
import requests
import json

app = FastAPI(
    title="Trellis Medical Automation API",
    description="API для автоматизации медицинских процессов",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Создание таблиц
models.Base.metadata.create_all(bind=engine)

@app.get("/")
async def root():
    return {"message": "Trellis Medical Automation API", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow()}

# Документы
@app.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    patient_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Загрузка и обработка медицинского документа"""
    
    # Сохранение файла
    file_id = str(uuid.uuid4())
    file_path = f"uploads/{file_id}_{file.filename}"
    
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)
    
    # Извлечение текста (заглушка)
    extracted_text = f"Извлеченный текст из файла {file.filename}"
    
    # Обработка с ИИ (заглушка)
    structured_data = {
        "patient_info": {
            "name": "Тестовый пациент",
            "date_of_birth": "1990-01-01",
            "gender": "male"
        },
        "medical_info": {
            "diagnosis": ["Тестовый диагноз"],
            "medications": ["Тестовое лекарство"]
        },
        "confidence_score": 0.95
    }
    
    # Сохранение в БД
    document = Document(
        filename=file.filename,
        file_path=file_path,
        extracted_text=extracted_text,
        structured_data=json.dumps(structured_data),
        patient_id=patient_id,
        status="processed",
        confidence_score=structured_data.get("confidence_score", 0.95)
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    return DocumentResponse.from_orm(document)

@app.get("/documents", response_model=List[DocumentResponse])
async def get_documents(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Получение списка документов"""
    documents = db.query(Document).offset(skip).limit(limit).all()
    return [DocumentResponse.from_orm(doc) for doc in documents]

@app.get("/documents/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: int, db: Session = Depends(get_db)):
    """Получение конкретного документа"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentResponse.from_orm(document)

# Пациенты
@app.post("/patients", response_model=PatientResponse)
async def create_patient(patient: PatientCreate, db: Session = Depends(get_db)):
    """Создание нового пациента"""
    db_patient = Patient(**patient.dict())
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return db_patient

@app.get("/patients", response_model=List[PatientResponse])
async def get_patients(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Получение списка пациентов"""
    patients = db.query(Patient).offset(skip).limit(limit).all()
    return patients

@app.get("/patients/{patient_id}", response_model=PatientResponse)
async def get_patient(patient_id: int, db: Session = Depends(get_db)):
    """Получение конкретного пациента"""
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient

# Предварительные разрешения
@app.post("/prior-auths", response_model=PriorAuthResponse)
async def create_prior_auth(prior_auth: PriorAuthCreate, db: Session = Depends(get_db)):
    """Создание запроса на предварительное разрешение"""
    db_prior_auth = PriorAuth(**prior_auth.dict())
    db.add(db_prior_auth)
    db.commit()
    db.refresh(db_prior_auth)
    return db_prior_auth

@app.get("/prior-auths", response_model=List[PriorAuthResponse])
async def get_prior_auths(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Получение списка предварительных разрешений"""
    prior_auths = db.query(PriorAuth).offset(skip).limit(limit).all()
    return prior_auths

@app.put("/prior-auths/{prior_auth_id}/approve")
async def approve_prior_auth(prior_auth_id: int, db: Session = Depends(get_db)):
    """Одобрение предварительного разрешения"""
    prior_auth = db.query(PriorAuth).filter(PriorAuth.id == prior_auth_id).first()
    if not prior_auth:
        raise HTTPException(status_code=404, detail="Prior auth not found")
    
    prior_auth.status = "approved"
    prior_auth.approved_at = datetime.utcnow()
    db.commit()
    
    return {"message": "Prior auth approved successfully"}

@app.put("/prior-auths/{prior_auth_id}/deny")
async def deny_prior_auth(prior_auth_id: int, db: Session = Depends(get_db)):
    """Отклонение предварительного разрешения"""
    prior_auth = db.query(PriorAuth).filter(PriorAuth.id == prior_auth_id).first()
    if not prior_auth:
        raise HTTPException(status_code=404, detail="Prior auth not found")
    
    prior_auth.status = "denied"
    prior_auth.denied_at = datetime.utcnow()
    db.commit()
    
    return {"message": "Prior auth denied"}

# Аналитика
@app.get("/analytics/overview")
async def get_analytics_overview(db: Session = Depends(get_db)):
    """Получение общей аналитики"""
    total_documents = db.query(Document).count()
    total_patients = db.query(Patient).count()
    total_prior_auths = db.query(PriorAuth).count()
    approved_prior_auths = db.query(PriorAuth).filter(PriorAuth.status == "approved").count()
    
    approval_rate = (approved_prior_auths / total_prior_auths * 100) if total_prior_auths > 0 else 0
    
    return {
        "total_documents": total_documents,
        "total_patients": total_patients,
        "total_prior_auths": total_prior_auths,
        "approved_prior_auths": approved_prior_auths,
        "approval_rate": round(approval_rate, 2)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
