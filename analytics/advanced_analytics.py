from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
from plotly.utils import PlotlyJSONEncoder
import json
import logging

from database import get_db
from models import Document, Patient, PriorAuth, Analytics, User
from auth import get_current_active_user

logger = logging.getLogger(__name__)

class AdvancedAnalyticsService:
    """Расширенный сервис аналитики"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_dashboard_metrics(self) -> Dict[str, Any]:
        """Получение метрик для дашборда"""
        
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
        avg_confidence = self.db.query(func.avg(Document.confidence_score)).filter(
            Document.confidence_score.isnot(None)
        ).scalar() or 0
        
        # Время обработки документов
        processing_times = self.db.query(
            func.extract('epoch', Document.processed_at - Document.created_at).label('processing_seconds')
        ).filter(
            Document.processed_at.isnot(None)
        ).all()
        
        avg_processing_time = np.mean([p.processing_seconds for p in processing_times]) if processing_times else 0
        
        # Тренды за последние 30 дней
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        
        documents_trend = self.db.query(
            func.date(Document.created_at).label('date'),
            func.count(Document.id).label('count')
        ).filter(
            Document.created_at >= thirty_days_ago
        ).group_by(func.date(Document.created_at)).all()
        
        prior_auths_trend = self.db.query(
            func.date(PriorAuth.created_at).label('date'),
            func.count(PriorAuth.id).label('count')
        ).filter(
            PriorAuth.created_at >= thirty_days_ago
        ).group_by(func.date(PriorAuth.created_at)).all()
        
        return {
            "overview": {
                "total_documents": total_documents,
                "total_patients": total_patients,
                "total_prior_auths": total_prior_auths,
                "approved_prior_auths": approved_prior_auths,
                "denied_prior_auths": denied_prior_auths,
                "pending_prior_auths": pending_prior_auths,
                "approval_rate": round(approval_rate, 2),
                "avg_confidence_score": round(avg_confidence, 3),
                "avg_processing_time_minutes": round(avg_processing_time / 60, 2)
            },
            "trends": {
                "documents": [{"date": str(d.date), "count": d.count} for d in documents_trend],
                "prior_auths": [{"date": str(p.date), "count": p.count} for d in prior_auths_trend]
            }
        }
    
    def get_efficiency_analysis(self) -> Dict[str, Any]:
        """Анализ эффективности"""
        
        # Время обработки по типам документов
        processing_by_type = self.db.query(
            Document.file_type,
            func.avg(func.extract('epoch', Document.processed_at - Document.created_at)).label('avg_seconds'),
            func.count(Document.id).label('count')
        ).filter(
            Document.processed_at.isnot(None)
        ).group_by(Document.file_type).all()
        
        # Точность ИИ по типам документов
        accuracy_by_type = self.db.query(
            Document.file_type,
            func.avg(Document.confidence_score).label('avg_confidence'),
            func.count(Document.id).label('count')
        ).filter(
            Document.confidence_score.isnot(None)
        ).group_by(Document.file_type).all()
        
        # Статистика по страховым компаниям
        insurance_stats = self.db.query(
            PriorAuth.insurance_provider,
            func.count(PriorAuth.id).label('total'),
            func.sum(func.case([(PriorAuth.status == 'approved', 1)], else_=0)).label('approved'),
            func.sum(func.case([(PriorAuth.status == 'denied', 1)], else_=0)).label('denied'),
            func.avg(func.extract('epoch', PriorAuth.approved_at - PriorAuth.created_at)).label('avg_approval_time')
        ).group_by(PriorAuth.insurance_provider).all()
        
        # Анализ по времени суток
        hourly_stats = self.db.query(
            func.extract('hour', Document.created_at).label('hour'),
            func.count(Document.id).label('count'),
            func.avg(Document.confidence_score).label('avg_confidence')
        ).group_by(func.extract('hour', Document.created_at)).all()
        
        return {
            "processing_by_type": [
                {
                    "type": p.file_type or "unknown",
                    "avg_seconds": float(p.avg_seconds) if p.avg_seconds else 0,
                    "count": p.count
                }
                for p in processing_by_type
            ],
            "accuracy_by_type": [
                {
                    "type": a.file_type or "unknown",
                    "avg_confidence": float(a.avg_confidence) if a.avg_confidence else 0,
                    "count": a.count
                }
                for a in accuracy_by_type
            ],
            "insurance_stats": [
                {
                    "provider": i.insurance_provider,
                    "total": i.total,
                    "approved": i.approved,
                    "denied": i.denied,
                    "approval_rate": round((i.approved / i.total * 100) if i.total > 0 else 0, 2),
                    "avg_approval_time_hours": round((i.avg_approval_time / 3600) if i.avg_approval_time else 0, 2)
                }
                for i in insurance_stats
            ],
            "hourly_stats": [
                {
                    "hour": int(h.hour),
                    "count": h.count,
                    "avg_confidence": float(h.avg_confidence) if h.avg_confidence else 0
                }
                for h in hourly_stats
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
        
        # Географическое распределение (по первым символам адреса)
        geo_dist = self.db.query(
            func.substring(Patient.address, 1, 10).label('region'),
            func.count(Patient.id).label('count')
        ).filter(
            Patient.address.isnot(None)
        ).group_by(func.substring(Patient.address, 1, 10)).all()
        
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
            ],
            "geographic_distribution": [
                {"region": g.region, "count": g.count}
                for g in geo_dist
            ]
        }
    
    def get_ai_performance_metrics(self) -> Dict[str, Any]:
        """Метрики производительности ИИ"""
        
        # Точность по типам документов
        accuracy_by_document_type = self.db.query(
            Document.file_type,
            func.avg(Document.confidence_score).label('avg_confidence'),
            func.min(Document.confidence_score).label('min_confidence'),
            func.max(Document.confidence_score).label('max_confidence'),
            func.count(Document.id).label('count')
        ).filter(
            Document.confidence_score.isnot(None)
        ).group_by(Document.file_type).all()
        
        # Распределение уверенности
        confidence_distribution = self.db.query(
            func.case([
                (Document.confidence_score >= 0.9, 'high'),
                (Document.confidence_score >= 0.7, 'medium'),
                (Document.confidence_score >= 0.5, 'low'),
            ], else_='very_low').label('confidence_level'),
            func.count(Document.id).label('count')
        ).filter(
            Document.confidence_score.isnot(None)
        ).group_by('confidence_level').all()
        
        # Тренд точности во времени
        accuracy_trend = self.db.query(
            func.date(Document.created_at).label('date'),
            func.avg(Document.confidence_score).label('avg_confidence'),
            func.count(Document.id).label('count')
        ).filter(
            Document.confidence_score.isnot(None),
            Document.created_at >= datetime.utcnow() - timedelta(days=30)
        ).group_by(func.date(Document.created_at)).all()
        
        return {
            "accuracy_by_document_type": [
                {
                    "type": a.file_type or "unknown",
                    "avg_confidence": float(a.avg_confidence) if a.avg_confidence else 0,
                    "min_confidence": float(a.min_confidence) if a.min_confidence else 0,
                    "max_confidence": float(a.max_confidence) if a.max_confidence else 0,
                    "count": a.count
                }
                for a in accuracy_by_document_type
            ],
            "confidence_distribution": [
                {"level": c.confidence_level, "count": c.count}
                for c in confidence_distribution
            ],
            "accuracy_trend": [
                {"date": str(a.date), "avg_confidence": float(a.avg_confidence) if a.avg_confidence else 0, "count": a.count}
                for a in accuracy_trend
            ]
        }
    
    def generate_charts(self, data: Dict[str, Any]) -> Dict[str, str]:
        """Генерация графиков для дашборда"""
        
        charts = {}
        
        # График трендов документов
        if "trends" in data and "documents" in data["trends"]:
            df_docs = pd.DataFrame(data["trends"]["documents"])
            if not df_docs.empty:
                fig_docs = px.line(df_docs, x='date', y='count', title='Тренд документов')
                charts["documents_trend"] = json.dumps(fig_docs, cls=PlotlyJSONEncoder)
        
        # График трендов разрешений
        if "trends" in data and "prior_auths" in data["trends"]:
            df_auths = pd.DataFrame(data["trends"]["prior_auths"])
            if not df_auths.empty:
                fig_auths = px.line(df_auths, x='date', y='count', title='Тренд разрешений')
                charts["prior_auths_trend"] = json.dumps(fig_auths, cls=PlotlyJSONEncoder)
        
        # График эффективности по типам документов
        if "processing_by_type" in data:
            df_processing = pd.DataFrame(data["processing_by_type"])
            if not df_processing.empty:
                fig_processing = px.bar(df_processing, x='type', y='avg_seconds', title='Время обработки по типам')
                charts["processing_by_type"] = json.dumps(fig_processing, cls=PlotlyJSONEncoder)
        
        # График точности ИИ
        if "accuracy_by_type" in data:
            df_accuracy = pd.DataFrame(data["accuracy_by_type"])
            if not df_accuracy.empty:
                fig_accuracy = px.bar(df_accuracy, x='type', y='avg_confidence', title='Точность ИИ по типам')
                charts["accuracy_by_type"] = json.dumps(fig_accuracy, cls=PlotlyJSONEncoder)
        
        # График страховых компаний
        if "insurance_stats" in data:
            df_insurance = pd.DataFrame(data["insurance_stats"])
            if not df_insurance.empty:
                fig_insurance = px.bar(df_insurance, x='provider', y='approval_rate', title='Процент одобрения по страховым')
                charts["insurance_stats"] = json.dumps(fig_insurance, cls=PlotlyJSONEncoder)
        
        # График возрастных групп
        if "age_groups" in data:
            df_age = pd.DataFrame(data["age_groups"])
            if not df_age.empty:
                fig_age = px.pie(df_age, values='count', names='age_group', title='Распределение по возрастам')
                charts["age_groups"] = json.dumps(fig_age, cls=PlotlyJSONEncoder)
        
        # График гендерного распределения
        if "gender_distribution" in data:
            df_gender = pd.DataFrame(data["gender_distribution"])
            if not df_gender.empty:
                fig_gender = px.pie(df_gender, values='count', names='gender', title='Гендерное распределение')
                charts["gender_distribution"] = json.dumps(fig_gender, cls=PlotlyJSONEncoder)
        
        return charts
    
    def get_predictive_analytics(self) -> Dict[str, Any]:
        """Предиктивная аналитика"""
        
        # Прогноз количества документов на следующий месяц
        monthly_docs = self.db.query(
            func.date_trunc('month', Document.created_at).label('month'),
            func.count(Document.id).label('count')
        ).group_by(func.date_trunc('month', Document.created_at)).all()
        
        if len(monthly_docs) >= 3:
            # Простая линейная регрессия для прогноза
            months = [d.month for d in monthly_docs]
            counts = [d.count for d in monthly_docs]
            
            # Прогноз на следующий месяц
            if len(counts) > 1:
                trend = (counts[-1] - counts[0]) / len(counts)
                next_month_prediction = counts[-1] + trend
            else:
                next_month_prediction = counts[-1] if counts else 0
        else:
            next_month_prediction = 0
        
        # Прогноз процента одобрения
        monthly_approvals = self.db.query(
            func.date_trunc('month', PriorAuth.created_at).label('month'),
            func.count(PriorAuth.id).label('total'),
            func.sum(func.case([(PriorAuth.status == 'approved', 1)], else_=0)).label('approved')
        ).group_by(func.date_trunc('month', PriorAuth.created_at)).all()
        
        if len(monthly_approvals) >= 3:
            approval_rates = [(a.approved / a.total * 100) if a.total > 0 else 0 for a in monthly_approvals]
            if len(approval_rates) > 1:
                approval_trend = (approval_rates[-1] - approval_rates[0]) / len(approval_rates)
                next_month_approval_prediction = approval_rates[-1] + approval_trend
            else:
                next_month_approval_prediction = approval_rates[-1] if approval_rates else 0
        else:
            next_month_approval_prediction = 0
        
        return {
            "next_month_documents_prediction": max(0, int(next_month_prediction)),
            "next_month_approval_rate_prediction": max(0, min(100, round(next_month_approval_prediction, 2))),
            "trend_analysis": {
                "documents_trend": "increasing" if next_month_prediction > 0 else "decreasing",
                "approval_trend": "increasing" if next_month_approval_prediction > 0 else "decreasing"
            }
        }

# Эндпоинты расширенной аналитики
def create_advanced_analytics_endpoints(app: FastAPI):
    """Создание эндпоинтов расширенной аналитики"""
    
    @app.get("/analytics/dashboard")
    async def get_dashboard_analytics(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение данных для дашборда"""
        service = AdvancedAnalyticsService(db)
        data = service.get_dashboard_metrics()
        charts = service.generate_charts(data)
        
        return {
            "metrics": data,
            "charts": charts
        }
    
    @app.get("/analytics/efficiency")
    async def get_efficiency_analysis(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Анализ эффективности"""
        service = AdvancedAnalyticsService(db)
        data = service.get_efficiency_analysis()
        charts = service.generate_charts(data)
        
        return {
            "data": data,
            "charts": charts
        }
    
    @app.get("/analytics/patients")
    async def get_patient_analytics(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Аналитика по пациентам"""
        service = AdvancedAnalyticsService(db)
        data = service.get_patient_analytics()
        charts = service.generate_charts(data)
        
        return {
            "data": data,
            "charts": charts
        }
    
    @app.get("/analytics/ai-performance")
    async def get_ai_performance_metrics(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Метрики производительности ИИ"""
        service = AdvancedAnalyticsService(db)
        data = service.get_ai_performance_metrics()
        charts = service.generate_charts(data)
        
        return {
            "data": data,
            "charts": charts
        }
    
    @app.get("/analytics/predictive")
    async def get_predictive_analytics(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Предиктивная аналитика"""
        service = AdvancedAnalyticsService(db)
        data = service.get_predictive_analytics()
        
        return data
    
    @app.get("/analytics/export")
    async def export_analytics_data(
        format: str = "json",
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Экспорт данных аналитики"""
        service = AdvancedAnalyticsService(db)
        
        dashboard_data = service.get_dashboard_metrics()
        efficiency_data = service.get_efficiency_analysis()
        patient_data = service.get_patient_analytics()
        ai_data = service.get_ai_performance_metrics()
        predictive_data = service.get_predictive_analytics()
        
        export_data = {
            "dashboard": dashboard_data,
            "efficiency": efficiency_data,
            "patients": patient_data,
            "ai_performance": ai_data,
            "predictive": predictive_data,
            "exported_at": datetime.utcnow().isoformat(),
            "exported_by": current_user.email
        }
        
        if format == "json":
            return export_data
        elif format == "csv":
            # Конвертация в CSV (упрощенная версия)
            import io
            output = io.StringIO()
            # Здесь можно добавить логику конвертации в CSV
            return {"message": "CSV export not implemented yet"}
        else:
            raise HTTPException(status_code=400, detail="Unsupported format")
