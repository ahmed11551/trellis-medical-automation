from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List
import logging

from main import ai_agent, process_document_with_ai, analyze_prior_auth_with_ai

app = FastAPI(title="Trellis AI Agent API", version="1.0.0")

logger = logging.getLogger(__name__)

class DocumentProcessingRequest(BaseModel):
    text: str
    document_type: str = "general"

class DocumentProcessingResponse(BaseModel):
    structured_data: Dict[str, Any]
    confidence_score: float
    extracted_entities: List[Dict[str, Any]]

class PriorAuthAnalysisRequest(BaseModel):
    patient_data: Dict[str, Any]
    procedure_data: Dict[str, Any]

class PriorAuthAnalysisResponse(BaseModel):
    approval_probability: float
    required_documentation: List[str]
    potential_issues: List[str]
    recommendations: List[str]
    estimated_processing_time: str

@app.post("/process-document", response_model=DocumentProcessingResponse)
async def process_document(request: DocumentProcessingRequest):
    """Обработка медицинского документа с помощью ИИ"""
    try:
        result = process_document_with_ai(request.text, request.document_type)
        
        return DocumentProcessingResponse(
            structured_data=result,
            confidence_score=result.get("confidence_score", 0.5),
            extracted_entities=result.get("extracted_entities", [])
        )
    except Exception as e:
        logger.error(f"Error processing document: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/analyze-prior-auth", response_model=PriorAuthAnalysisResponse)
async def analyze_prior_auth(request: PriorAuthAnalysisRequest):
    """Анализ предварительного разрешения"""
    try:
        result = analyze_prior_auth_with_ai(request.patient_data, request.procedure_data)
        
        return PriorAuthAnalysisResponse(
            approval_probability=result.get("approval_probability", 0.5),
            required_documentation=result.get("required_documentation", []),
            potential_issues=result.get("potential_issues", []),
            recommendations=result.get("recommendations", []),
            estimated_processing_time=result.get("estimated_processing_time", "Неизвестно")
        )
    except Exception as e:
        logger.error(f"Error analyzing prior auth: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Проверка состояния сервиса"""
    return {"status": "healthy", "service": "ai-agent"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
