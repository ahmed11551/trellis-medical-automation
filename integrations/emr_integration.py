from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
import httpx
import json
import logging
from datetime import datetime
import os

app = FastAPI(title="Trellis EMR Integration API", version="1.0.0")

logger = logging.getLogger(__name__)

class EMRIntegrationRequest(BaseModel):
    patient_id: int
    data_type: str  # diagnosis, medication, lab_result, procedure
    data: Dict[str, Any]

class EMRIntegrationResponse(BaseModel):
    success: bool
    emr_id: Optional[str] = None
    error_message: Optional[str] = None

class FHIRPatient(BaseModel):
    resourceType: str = "Patient"
    id: Optional[str] = None
    name: List[Dict[str, Any]]
    birthDate: str
    gender: str
    telecom: List[Dict[str, Any]]
    address: List[Dict[str, Any]]

class FHIRCondition(BaseModel):
    resourceType: str = "Condition"
    id: Optional[str] = None
    subject: Dict[str, str]
    code: Dict[str, Any]
    onsetDateTime: str
    clinicalStatus: Dict[str, str]

class FHIRMedication(BaseModel):
    resourceType: str = "MedicationRequest"
    id: Optional[str] = None
    subject: Dict[str, str]
    medicationCodeableConcept: Dict[str, Any]
    authoredOn: str
    status: str = "active"

class EMRIntegrationService:
    """Сервис для интеграции с EMR системами"""
    
    def __init__(self):
        self.fhir_base_url = os.getenv("FHIR_BASE_URL", "http://localhost:8080/fhir")
        self.api_key = os.getenv("EMR_API_KEY")
        self.timeout = 30
    
    async def send_patient_data(self, patient_data: Dict[str, Any]) -> EMRIntegrationResponse:
        """Отправка данных пациента в EMR"""
        
        try:
            # Создание FHIR ресурса пациента
            fhir_patient = self._create_fhir_patient(patient_data)
            
            # Отправка в FHIR сервер
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {
                    "Content-Type": "application/fhir+json",
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
                }
                
                response = await client.post(
                    f"{self.fhir_base_url}/Patient",
                    json=fhir_patient.dict(),
                    headers=headers
                )
                
                if response.status_code in [200, 201]:
                    response_data = response.json()
                    return EMRIntegrationResponse(
                        success=True,
                        emr_id=response_data.get("id")
                    )
                else:
                    return EMRIntegrationResponse(
                        success=False,
                        error_message=f"EMR error: {response.status_code} - {response.text}"
                    )
                    
        except Exception as e:
            logger.error(f"Error sending patient data: {e}")
            return EMRIntegrationResponse(
                success=False,
                error_message=str(e)
            )
    
    async def send_diagnosis(self, patient_id: str, diagnosis_data: Dict[str, Any]) -> EMRIntegrationResponse:
        """Отправка диагноза в EMR"""
        
        try:
            fhir_condition = self._create_fhir_condition(patient_id, diagnosis_data)
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {
                    "Content-Type": "application/fhir+json",
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
                }
                
                response = await client.post(
                    f"{self.fhir_base_url}/Condition",
                    json=fhir_condition.dict(),
                    headers=headers
                )
                
                if response.status_code in [200, 201]:
                    response_data = response.json()
                    return EMRIntegrationResponse(
                        success=True,
                        emr_id=response_data.get("id")
                    )
                else:
                    return EMRIntegrationResponse(
                        success=False,
                        error_message=f"EMR error: {response.status_code} - {response.text}"
                    )
                    
        except Exception as e:
            logger.error(f"Error sending diagnosis: {e}")
            return EMRIntegrationResponse(
                success=False,
                error_message=str(e)
            )
    
    async def send_medication(self, patient_id: str, medication_data: Dict[str, Any]) -> EMRIntegrationResponse:
        """Отправка назначения лекарства в EMR"""
        
        try:
            fhir_medication = self._create_fhir_medication(patient_id, medication_data)
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {
                    "Content-Type": "application/fhir+json",
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
                }
                
                response = await client.post(
                    f"{self.fhir_base_url}/MedicationRequest",
                    json=fhir_medication.dict(),
                    headers=headers
                )
                
                if response.status_code in [200, 201]:
                    response_data = response.json()
                    return EMRIntegrationResponse(
                        success=True,
                        emr_id=response_data.get("id")
                    )
                else:
                    return EMRIntegrationResponse(
                        success=False,
                        error_message=f"EMR error: {response.status_code} - {response.text}"
                    )
                    
        except Exception as e:
            logger.error(f"Error sending medication: {e}")
            return EMRIntegrationResponse(
                success=False,
                error_message=str(e)
            )
    
    async def send_lab_result(self, patient_id: str, lab_data: Dict[str, Any]) -> EMRIntegrationResponse:
        """Отправка результатов лабораторных исследований в EMR"""
        
        try:
            fhir_observation = self._create_fhir_observation(patient_id, lab_data)
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {
                    "Content-Type": "application/fhir+json",
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
                }
                
                response = await client.post(
                    f"{self.fhir_base_url}/Observation",
                    json=fhir_observation.dict(),
                    headers=headers
                )
                
                if response.status_code in [200, 201]:
                    response_data = response.json()
                    return EMRIntegrationResponse(
                        success=True,
                        emr_id=response_data.get("id")
                    )
                else:
                    return EMRIntegrationResponse(
                        success=False,
                        error_message=f"EMR error: {response.status_code} - {response.text}"
                    )
                    
        except Exception as e:
            logger.error(f"Error sending lab result: {e}")
            return EMRIntegrationResponse(
                success=False,
                error_message=str(e)
            )
    
    def _create_fhir_patient(self, patient_data: Dict[str, Any]) -> FHIRPatient:
        """Создание FHIR ресурса пациента"""
        
        return FHIRPatient(
            name=[{
                "use": "official",
                "family": patient_data.get("last_name", ""),
                "given": [patient_data.get("first_name", "")]
            }],
            birthDate=patient_data.get("date_of_birth", ""),
            gender=patient_data.get("gender", "unknown"),
            telecom=[
                {
                    "system": "phone",
                    "value": patient_data.get("phone", "")
                },
                {
                    "system": "email",
                    "value": patient_data.get("email", "")
                }
            ],
            address=[{
                "text": patient_data.get("address", "")
            }]
        )
    
    def _create_fhir_condition(self, patient_id: str, diagnosis_data: Dict[str, Any]) -> FHIRCondition:
        """Создание FHIR ресурса диагноза"""
        
        return FHIRCondition(
            subject={"reference": f"Patient/{patient_id}"},
            code={
                "coding": [{
                    "system": "http://hl7.org/fhir/sid/icd-10",
                    "code": diagnosis_data.get("code", ""),
                    "display": diagnosis_data.get("description", "")
                }]
            },
            onsetDateTime=diagnosis_data.get("onset_date", datetime.utcnow().isoformat()),
            clinicalStatus={
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                    "code": "active",
                    "display": "Active"
                }]
            }
        )
    
    def _create_fhir_medication(self, patient_id: str, medication_data: Dict[str, Any]) -> FHIRMedication:
        """Создание FHIR ресурса назначения лекарства"""
        
        return FHIRMedication(
            subject={"reference": f"Patient/{patient_id}"},
            medicationCodeableConcept={
                "coding": [{
                    "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                    "code": medication_data.get("code", ""),
                    "display": medication_data.get("name", "")
                }]
            },
            authoredOn=medication_data.get("prescribed_date", datetime.utcnow().isoformat()),
            status="active"
        )
    
    def _create_fhir_observation(self, patient_id: str, lab_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание FHIR ресурса лабораторного исследования"""
        
        return {
            "resourceType": "Observation",
            "subject": {"reference": f"Patient/{patient_id}"},
            "code": {
                "coding": [{
                    "system": "http://loinc.org",
                    "code": lab_data.get("loinc_code", ""),
                    "display": lab_data.get("test_name", "")
                }]
            },
            "valueQuantity": {
                "value": lab_data.get("value"),
                "unit": lab_data.get("unit", ""),
                "system": "http://unitsofmeasure.org",
                "code": lab_data.get("unit_code", "")
            },
            "referenceRange": [{
                "low": {"value": lab_data.get("reference_low")},
                "high": {"value": lab_data.get("reference_high")}
            }],
            "effectiveDateTime": lab_data.get("test_date", datetime.utcnow().isoformat()),
            "status": "final"
        }

# Глобальный экземпляр сервиса
emr_service = EMRIntegrationService()

# API эндпоинты
@app.post("/send-patient", response_model=EMRIntegrationResponse)
async def send_patient_data(request: EMRIntegrationRequest):
    """Отправка данных пациента в EMR"""
    return await emr_service.send_patient_data(request.data)

@app.post("/send-diagnosis", response_model=EMRIntegrationResponse)
async def send_diagnosis(patient_id: str, diagnosis_data: Dict[str, Any]):
    """Отправка диагноза в EMR"""
    return await emr_service.send_diagnosis(patient_id, diagnosis_data)

@app.post("/send-medication", response_model=EMRIntegrationResponse)
async def send_medication(patient_id: str, medication_data: Dict[str, Any]):
    """Отправка назначения лекарства в EMR"""
    return await emr_service.send_medication(patient_id, medication_data)

@app.post("/send-lab-result", response_model=EMRIntegrationResponse)
async def send_lab_result(patient_id: str, lab_data: Dict[str, Any]):
    """Отправка результатов лабораторных исследований в EMR"""
    return await emr_service.send_lab_result(patient_id, lab_data)

@app.get("/health")
async def health_check():
    """Проверка состояния сервиса"""
    return {"status": "healthy", "service": "emr-integration"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
