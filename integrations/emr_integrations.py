from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import httpx
import json
import logging
from datetime import datetime
import os
from enum import Enum

from database import get_db
from models import Patient, Document, PriorAuth
from auth import get_current_active_user

logger = logging.getLogger(__name__)

class EMRSystem(str, Enum):
    EPIC = "epic"
    CERNER = "cerner"
    ALLSCRIPTS = "allscripts"
    NEXTGEN = "nextgen"
    ATHENA = "athena"
    CUSTOM = "custom"

class EMRIntegrationConfig(Base):
    __tablename__ = "emr_integration_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    system_name = Column(String)  # epic, cerner, allscripts, etc.
    base_url = Column(String)
    api_key = Column(String)
    client_id = Column(String)
    client_secret = Column(String)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

class EMRSyncLog(Base):
    __tablename__ = "emr_sync_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    emr_system = Column(String)
    operation = Column(String)  # create, update, delete, sync
    status = Column(String)  # success, failed, pending
    emr_id = Column(String)  # ID в EMR системе
    error_message = Column(Text)
    synced_at = Column(DateTime, default=datetime.utcnow)

class EpicIntegration:
    """Интеграция с Epic EMR"""
    
    def __init__(self, config: EMRIntegrationConfig):
        self.base_url = config.base_url
        self.client_id = config.client_id
        self.client_secret = config.client_secret
        self.access_token = None
    
    async def authenticate(self):
        """Аутентификация в Epic"""
        try:
            auth_url = f"{self.base_url}/oauth2/token"
            data = {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(auth_url, data=data)
                response.raise_for_status()
                
                token_data = response.json()
                self.access_token = token_data["access_token"]
                
                logger.info("Epic authentication successful")
                return True
                
        except Exception as e:
            logger.error(f"Epic authentication failed: {e}")
            return False
    
    async def create_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание пациента в Epic"""
        if not self.access_token:
            await self.authenticate()
        
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/fhir+json"
            }
            
            # Создание FHIR ресурса пациента
            fhir_patient = self._create_fhir_patient(patient_data)
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/fhir/Patient",
                    json=fhir_patient,
                    headers=headers
                )
                response.raise_for_status()
                
                result = response.json()
                logger.info(f"Patient created in Epic: {result.get('id')}")
                return result
                
        except Exception as e:
            logger.error(f"Failed to create patient in Epic: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    async def create_condition(self, patient_id: str, diagnosis_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание диагноза в Epic"""
        if not self.access_token:
            await self.authenticate()
        
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/fhir+json"
            }
            
            fhir_condition = {
                "resourceType": "Condition",
                "subject": {"reference": f"Patient/{patient_id}"},
                "code": {
                    "coding": [{
                        "system": "http://hl7.org/fhir/sid/icd-10",
                        "code": diagnosis_data.get("code"),
                        "display": diagnosis_data.get("description")
                    }]
                },
                "clinicalStatus": {
                    "coding": [{
                        "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                        "code": "active"
                    }]
                },
                "onsetDateTime": diagnosis_data.get("onset_date", datetime.utcnow().isoformat())
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/fhir/Condition",
                    json=fhir_condition,
                    headers=headers
                )
                response.raise_for_status()
                
                result = response.json()
                logger.info(f"Condition created in Epic: {result.get('id')}")
                return result
                
        except Exception as e:
            logger.error(f"Failed to create condition in Epic: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    def _create_fhir_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание FHIR ресурса пациента"""
        return {
            "resourceType": "Patient",
            "name": [{
                "use": "official",
                "family": patient_data.get("last_name"),
                "given": [patient_data.get("first_name")]
            }],
            "birthDate": patient_data.get("date_of_birth"),
            "gender": patient_data.get("gender"),
            "telecom": [
                {
                    "system": "phone",
                    "value": patient_data.get("phone")
                },
                {
                    "system": "email",
                    "value": patient_data.get("email")
                }
            ],
            "address": [{
                "text": patient_data.get("address")
            }]
        }

class CernerIntegration:
    """Интеграция с Cerner EMR"""
    
    def __init__(self, config: EMRIntegrationConfig):
        self.base_url = config.base_url
        self.api_key = config.api_key
        self.access_token = None
    
    async def authenticate(self):
        """Аутентификация в Cerner"""
        try:
            auth_url = f"{self.base_url}/oauth2/token"
            data = {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(auth_url, data=data)
                response.raise_for_status()
                
                token_data = response.json()
                self.access_token = token_data["access_token"]
                
                logger.info("Cerner authentication successful")
                return True
                
        except Exception as e:
            logger.error(f"Cerner authentication failed: {e}")
            return False
    
    async def create_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание пациента в Cerner"""
        if not self.access_token:
            await self.authenticate()
        
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/fhir+json"
            }
            
            fhir_patient = self._create_fhir_patient(patient_data)
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/fhir/Patient",
                    json=fhir_patient,
                    headers=headers
                )
                response.raise_for_status()
                
                result = response.json()
                logger.info(f"Patient created in Cerner: {result.get('id')}")
                return result
                
        except Exception as e:
            logger.error(f"Failed to create patient in Cerner: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    def _create_fhir_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание FHIR ресурса пациента для Cerner"""
        return {
            "resourceType": "Patient",
            "name": [{
                "use": "official",
                "family": patient_data.get("last_name"),
                "given": [patient_data.get("first_name")]
            }],
            "birthDate": patient_data.get("date_of_birth"),
            "gender": patient_data.get("gender"),
            "telecom": [
                {
                    "system": "phone",
                    "value": patient_data.get("phone")
                },
                {
                    "system": "email",
                    "value": patient_data.get("email")
                }
            ],
            "address": [{
                "text": patient_data.get("address")
            }]
        }

class EMRIntegrationManager:
    """Менеджер интеграций с EMR системами"""
    
    def __init__(self, db: Session):
        self.db = db
        self.integrations = {}
        self._load_integrations()
    
    def _load_integrations(self):
        """Загрузка конфигураций интеграций"""
        configs = self.db.query(EMRIntegrationConfig).filter(
            EMRIntegrationConfig.is_active == True
        ).all()
        
        for config in configs:
            if config.system_name == EMRSystem.EPIC.value:
                self.integrations[config.system_name] = EpicIntegration(config)
            elif config.system_name == EMRSystem.CERNER.value:
                self.integrations[config.system_name] = CernerIntegration(config)
    
    async def sync_patient(self, patient_id: int, emr_system: EMRSystem) -> Dict[str, Any]:
        """Синхронизация пациента с EMR системой"""
        patient = self.db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")
        
        if emr_system.value not in self.integrations:
            raise HTTPException(status_code=400, detail=f"EMR system {emr_system.value} not configured")
        
        integration = self.integrations[emr_system.value]
        
        try:
            # Подготовка данных пациента
            patient_data = {
                "first_name": patient.first_name,
                "last_name": patient.last_name,
                "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
                "gender": patient.gender,
                "phone": patient.phone,
                "email": patient.email,
                "address": patient.address
            }
            
            # Создание пациента в EMR
            result = await integration.create_patient(patient_data)
            
            # Логирование синхронизации
            sync_log = EMRSyncLog(
                patient_id=patient_id,
                emr_system=emr_system.value,
                operation="create",
                status="success",
                emr_id=result.get("id")
            )
            self.db.add(sync_log)
            self.db.commit()
            
            return result
            
        except Exception as e:
            # Логирование ошибки
            sync_log = EMRSyncLog(
                patient_id=patient_id,
                emr_system=emr_system.value,
                operation="create",
                status="failed",
                error_message=str(e)
            )
            self.db.add(sync_log)
            self.db.commit()
            
            raise HTTPException(status_code=500, detail=str(e))
    
    async def sync_document_data(self, document_id: int, emr_system: EMRSystem) -> Dict[str, Any]:
        """Синхронизация данных документа с EMR"""
        document = self.db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        if emr_system.value not in self.integrations:
            raise HTTPException(status_code=400, detail=f"EMR system {emr_system.value} not configured")
        
        integration = self.integrations[emr_system.value]
        
        try:
            structured_data = json.loads(document.structured_data) if document.structured_data else {}
            
            # Синхронизация диагнозов
            if "medical_info" in structured_data and "diagnosis" in structured_data["medical_info"]:
                for diagnosis in structured_data["medical_info"]["diagnosis"]:
                    diagnosis_data = {
                        "code": diagnosis.get("code"),
                        "description": diagnosis.get("description"),
                        "onset_date": diagnosis.get("onset_date")
                    }
                    
                    await integration.create_condition(
                        document.patient_id,
                        diagnosis_data
                    )
            
            return {"message": "Document data synced successfully"}
            
        except Exception as e:
            logger.error(f"Failed to sync document data: {e}")
            raise HTTPException(status_code=500, detail=str(e))

# Эндпоинты для EMR интеграций
def create_emr_endpoints(app: FastAPI):
    """Создание эндпоинтов для EMR интеграций"""
    
    @app.post("/emr/sync-patient/{patient_id}")
    async def sync_patient_with_emr(
        patient_id: int,
        emr_system: EMRSystem,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Синхронизация пациента с EMR системой"""
        manager = EMRIntegrationManager(db)
        result = await manager.sync_patient(patient_id, emr_system)
        return result
    
    @app.post("/emr/sync-document/{document_id}")
    async def sync_document_with_emr(
        document_id: int,
        emr_system: EMRSystem,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Синхронизация данных документа с EMR"""
        manager = EMRIntegrationManager(db)
        result = await manager.sync_document_data(document_id, emr_system)
        return result
    
    @app.get("/emr/sync-logs")
    async def get_sync_logs(
        skip: int = 0,
        limit: int = 100,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение логов синхронизации"""
        logs = db.query(EMRSyncLog).offset(skip).limit(limit).all()
        return logs
    
    @app.get("/emr/configs")
    async def get_emr_configs(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение конфигураций EMR систем"""
        configs = db.query(EMRIntegrationConfig).filter(
            EMRIntegrationConfig.is_active == True
        ).all()
        return configs
    
    @app.post("/emr/configs")
    async def create_emr_config(
        config_data: Dict[str, Any],
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Создание конфигурации EMR системы"""
        config = EMRIntegrationConfig(**config_data)
        db.add(config)
        db.commit()
        db.refresh(config)
        return config
