from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime

# Базовые схемы
class UserBase(BaseModel):
    email: EmailStr
    name: str
    role: str

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для пациентов
class PatientBase(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: datetime
    gender: str
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    insurance_id: Optional[str] = None
    medical_record_number: Optional[str] = None

class PatientCreate(PatientBase):
    pass

class PatientResponse(PatientBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для документов
class DocumentBase(BaseModel):
    filename: str
    file_type: Optional[str] = None
    patient_id: Optional[int] = None

class DocumentCreate(DocumentBase):
    pass

class DocumentResponse(DocumentBase):
    id: int
    file_path: str
    extracted_text: Optional[str] = None
    structured_data: Optional[Dict[str, Any]] = None
    status: str
    confidence_score: Optional[float] = None
    created_at: datetime
    processed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

# Схемы для предварительных разрешений
class PriorAuthBase(BaseModel):
    patient_id: int
    procedure_code: str
    diagnosis_code: str
    insurance_provider: str
    requested_date: datetime
    notes: Optional[str] = None

class PriorAuthCreate(PriorAuthBase):
    pass

class PriorAuthResponse(PriorAuthBase):
    id: int
    status: str
    approval_number: Optional[str] = None
    approved_at: Optional[datetime] = None
    denied_at: Optional[datetime] = None
    denial_reason: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для клинических данных
class ClinicalDataBase(BaseModel):
    patient_id: int
    document_id: Optional[int] = None
    data_type: str
    value: str
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    date_recorded: datetime
    confidence_score: Optional[float] = None

class ClinicalDataCreate(ClinicalDataBase):
    pass

class ClinicalDataResponse(ClinicalDataBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для аналитики
class AnalyticsResponse(BaseModel):
    total_documents: int
    total_patients: int
    total_prior_auths: int
    approved_prior_auths: int
    approval_rate: float
    processing_time_avg: Optional[float] = None
    error_rate: Optional[float] = None

# Схемы для ИИ обработки
class AIProcessingRequest(BaseModel):
    text: str
    document_type: str
    patient_id: Optional[int] = None

class AIProcessingResponse(BaseModel):
    structured_data: Dict[str, Any]
    confidence_score: float
    extracted_entities: List[Dict[str, Any]]
    recommendations: List[str]

# Схемы для интеграций
class EMRIntegrationRequest(BaseModel):
    patient_id: int
    data_type: str
    data: Dict[str, Any]

class EMRIntegrationResponse(BaseModel):
    success: bool
    emr_id: Optional[str] = None
    error_message: Optional[str] = None
