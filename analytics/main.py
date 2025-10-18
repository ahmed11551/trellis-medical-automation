from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

from sqlalchemy import func, case
from database import get_db
from models import Document, Patient, PriorAuth, Analytics

app = FastAPI(title="Trellis Analytics API", version="1.0.0")

logger = logging.getLogger(__name__)

class AnalyticsService:
    """Сервис для аналитики медицинских процессов"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_overview_metrics(self) -> Dict[str, Any]:
        """Получение общих метрик"""
        
        # Базовые метрики
        total_documents = self.db.query(Document).count()
        total_patients = self.db.query(Patient).count()
        total_prior_auths = self.db.query(PriorAuth).count()
        
        # Метрики по статусам
        approved_prior_auths = self.db.query(PriorAuth).filter(
            PriorAuth.status == "approved"
        ).count()
        
        denied_prior_auths = self.db.query(PriorAuth).filter(
            PriorAuth.status == "denied"
        ).count()
        
        pending_prior_auths = self.db.query(PriorAuth).filter(
            PriorAuth.status == "pending"
        ).count()
        
        # Расчет процента одобрения
        approval_rate = (approved_prior_auths / total_prior_auths * 100) if total_prior_auths > 0 else 0
        
        # Средняя уверенность ИИ
        avg_confidence = self.db.query(Document.confidence_score).filter(
            Document.confidence_score.isnot(None)
        ).all()
        
        avg_confidence_score = np.mean([c[0] for c in avg_confidence]) if avg_confidence else 0
        
        # Время обработки документов
        processing_times = self.db.query(
            Document.created_at,
            Document.processed_at
        ).filter(
            Document.processed_at.isnot(None)
        ).all()
        
        avg_processing_time = 0
        if processing_times:
            times = [(p[1] - p[0]).total_seconds() / 60 for p in processing_times]  # в минутах
            avg_processing_time = np.mean(times)
        
        return {
            "total_documents": total_documents,
            "total_patients": total_patients,
            "total_prior_auths": total_prior_auths,
            "approved_prior_auths": approved_prior_auths,
            "denied_prior_auths": denied_prior_auths,
            "pending_prior_auths": pending_prior_auths,
            "approval_rate": round(approval_rate, 2),
            "avg_confidence_score": round(avg_confidence_score, 3),
            "avg_processing_time_minutes": round(avg_processing_time, 2)
        }
    
    def get_trend_analysis(self, days: int = 30) -> Dict[str, Any]:
        """Анализ трендов за указанный период"""
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Документы по дням
        documents_by_day = self.db.query(
            Document.created_at.label('date'),
            func.count(Document.id).label('count')
        ).filter(
            Document.created_at >= start_date
        ).group_by(
            func.date(Document.created_at)
        ).all()
        
        # Предварительные разрешения по дням
        prior_auths_by_day = self.db.query(
            PriorAuth.created_at.label('date'),
            PriorAuth.status,
            func.count(PriorAuth.id).label('count')
        ).filter(
            PriorAuth.created_at >= start_date
        ).group_by(
            func.date(PriorAuth.created_at),
            PriorAuth.status
        ).all()
        
        # Конвертация в DataFrame для анализа
        docs_df = pd.DataFrame(documents_by_day, columns=['date', 'count'])
        docs_df['date'] = pd.to_datetime(docs_df['date'])
        
        # Расчет трендов
        docs_trend = self._calculate_trend(docs_df['count'])
        
        return {
            "period_days": days,
            "documents_trend": {
                "slope": docs_trend['slope'],
                "direction": docs_trend['direction'],
                "change_percent": docs_trend['change_percent']
            },
            "daily_documents": [
                {"date": str(d.date()), "count": d.count} 
                for d in documents_by_day
            ],
            "daily_prior_auths": [
                {
                    "date": str(pa.date()), 
                    "status": pa.status, 
                    "count": pa.count
                } 
                for pa in prior_auths_by_day
            ]
        }
    
    def get_efficiency_metrics(self) -> Dict[str, Any]:
        """Метрики эффективности"""
        
        # Время обработки по типам документов
        processing_by_type = self.db.query(
            Document.file_type,
            func.avg(
                func.extract('epoch', Document.processed_at) - 
                func.extract('epoch', Document.created_at)
            ).label('avg_seconds')
        ).filter(
            Document.processed_at.isnot(None)
        ).group_by(Document.file_type).all()
        
        # Точность ИИ по типам документов
        accuracy_by_type = self.db.query(
            Document.file_type,
            func.avg(Document.confidence_score).label('avg_confidence')
        ).filter(
            Document.confidence_score.isnot(None)
        ).group_by(Document.file_type).all()
        
        # Статистика по страховым компаниям
        insurance_stats = self.db.query(
            PriorAuth.insurance_provider,
            func.count(PriorAuth.id).label('total'),
            func.sum(case([(PriorAuth.status == 'approved', 1)], else_=0)).label('approved'),
            func.sum(case([(PriorAuth.status == 'denied', 1)], else_=0)).label('denied')
        ).group_by(PriorAuth.insurance_provider).all()
        
        return {
            "processing_by_type": [
                {
                    "type": p.file_type or "unknown",
                    "avg_seconds": float(p.avg_seconds) if p.avg_seconds else 0
                }
                for p in processing_by_type
            ],
            "accuracy_by_type": [
                {
                    "type": a.file_type or "unknown",
                    "avg_confidence": float(a.avg_confidence) if a.avg_confidence else 0
                }
                for a in accuracy_by_type
            ],
            "insurance_stats": [
                {
                    "provider": i.insurance_provider,
                    "total": i.total,
                    "approved": i.approved,
                    "denied": i.denied,
                    "approval_rate": (i.approved / i.total * 100) if i.total > 0 else 0
                }
                for i in insurance_stats
            ]
        }
    
    def get_patient_analytics(self) -> Dict[str, Any]:
        """Аналитика по пациентам"""
        
        # Возрастные группы
        age_groups = self.db.query(
            func.date_part('year', func.age(Patient.date_of_birth)).label('age'),
            func.count(Patient.id).label('count')
        ).group_by(
            func.date_part('year', func.age(Patient.date_of_birth))
        ).all()
        
        # Гендерное распределение
        gender_dist = self.db.query(
            Patient.gender,
            func.count(Patient.id).label('count')
        ).group_by(Patient.gender).all()
        
        # Топ диагнозов
        top_diagnoses = self.db.query(
            func.json_extract_path_text(Document.structured_data, 'medical_info', 'diagnosis').label('diagnosis'),
            func.count(Document.id).label('count')
        ).filter(
            Document.structured_data.isnot(None)
        ).group_by('diagnosis').order_by(
            func.count(Document.id).desc()
        ).limit(10).all()
        
        return {
            "age_groups": [
                {"age_group": f"{int(a.age//10)*10}-{int(a.age//10)*10+9}", "count": a.count}
                for a in age_groups
            ],
            "gender_distribution": [
                {"gender": g.gender, "count": g.count}
                for g in gender_dist
            ],
            "top_diagnoses": [
                {"diagnosis": d.diagnosis, "count": d.count}
                for d in top_diagnoses if d.diagnosis
            ]
        }
    
    def _calculate_trend(self, values: pd.Series) -> Dict[str, Any]:
        """Расчет тренда для временного ряда"""
        
        if len(values) < 2:
            return {"slope": 0, "direction": "stable", "change_percent": 0}
        
        # Простая линейная регрессия
        x = np.arange(len(values))
        slope = np.polyfit(x, values, 1)[0]
        
        # Определение направления
        if slope > 0.1:
            direction = "increasing"
        elif slope < -0.1:
            direction = "decreasing"
        else:
            direction = "stable"
        
        # Процент изменения
        if len(values) > 0:
            change_percent = ((values.iloc[-1] - values.iloc[0]) / values.iloc[0] * 100) if values.iloc[0] != 0 else 0
        else:
            change_percent = 0
        
        return {
            "slope": float(slope),
            "direction": direction,
            "change_percent": round(change_percent, 2)
        }

# API эндпоинты
@app.get("/overview")
async def get_overview_metrics(db: Session = Depends(get_db)):
    """Получение общих метрик"""
    service = AnalyticsService(db)
    return service.get_overview_metrics()

@app.get("/trends")
async def get_trend_analysis(days: int = 30, db: Session = Depends(get_db)):
    """Анализ трендов"""
    service = AnalyticsService(db)
    return service.get_trend_analysis(days)

@app.get("/efficiency")
async def get_efficiency_metrics(db: Session = Depends(get_db)):
    """Метрики эффективности"""
    service = AnalyticsService(db)
    return service.get_efficiency_metrics()

@app.get("/patients")
async def get_patient_analytics(db: Session = Depends(get_db)):
    """Аналитика по пациентам"""
    service = AnalyticsService(db)
    return service.get_patient_analytics()

@app.get("/health")
async def health_check():
    """Проверка состояния сервиса"""
    return {"status": "healthy", "service": "analytics"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
