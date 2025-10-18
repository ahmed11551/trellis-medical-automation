from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import joblib
import logging
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, mean_squared_error, r2_score
import warnings
warnings.filterwarnings('ignore')

from database import get_db
from models import Document, Patient, PriorAuth, User
from auth import get_current_active_user

logger = logging.getLogger(__name__)

class MLModelManager:
    """Менеджер моделей машинного обучения"""
    
    def __init__(self, db: Session):
        self.db = db
        self.models = {}
        self.scalers = {}
        self.encoders = {}
        self.model_metrics = {}
    
    def prepare_prior_auth_data(self) -> Tuple[pd.DataFrame, pd.Series]:
        """Подготовка данных для модели предварительных разрешений"""
        
        # Получение данных из базы
        query = """
        SELECT 
            pa.procedure_code,
            pa.diagnosis_code,
            pa.insurance_provider,
            pa.requested_date,
            pa.status,
            p.gender,
            p.date_of_birth,
            EXTRACT(YEAR FROM AGE(p.date_of_birth)) as age,
            pa.created_at
        FROM prior_auths pa
        JOIN patients p ON pa.patient_id = p.id
        WHERE pa.status IN ('approved', 'denied')
        """
        
        df = pd.read_sql(query, self.db.bind)
        
        if df.empty:
            return pd.DataFrame(), pd.Series()
        
        # Обработка данных
        df['requested_date'] = pd.to_datetime(df['requested_date'])
        df['created_at'] = pd.to_datetime(df['created_at'])
        
        # Извлечение признаков
        df['day_of_week'] = df['requested_date'].dt.dayofweek
        df['month'] = df['requested_date'].dt.month
        df['quarter'] = df['requested_date'].dt.quarter
        df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        
        # Кодирование категориальных переменных
        categorical_features = ['procedure_code', 'diagnosis_code', 'insurance_provider', 'gender']
        
        for feature in categorical_features:
            if feature not in self.encoders:
                self.encoders[feature] = LabelEncoder()
                df[feature + '_encoded'] = self.encoders[feature].fit_transform(df[feature].astype(str))
            else:
                df[feature + '_encoded'] = self.encoders[feature].transform(df[feature].astype(str))
        
        # Выбор признаков
        feature_columns = [
            'age', 'day_of_week', 'month', 'quarter', 'is_weekend',
            'procedure_code_encoded', 'diagnosis_code_encoded', 
            'insurance_provider_encoded', 'gender_encoded'
        ]
        
        X = df[feature_columns]
        y = (df['status'] == 'approved').astype(int)
        
        return X, y
    
    def prepare_document_processing_data(self) -> Tuple[pd.DataFrame, pd.Series]:
        """Подготовка данных для модели времени обработки документов"""
        
        query = """
        SELECT 
            d.file_type,
            d.confidence_score,
            EXTRACT(HOUR FROM d.created_at) as hour,
            EXTRACT(DOW FROM d.created_at) as day_of_week,
            EXTRACT(MONTH FROM d.created_at) as month,
            EXTRACT(EPOCH FROM (d.processed_at - d.created_at))/60 as processing_time_minutes,
            LENGTH(d.extracted_text) as text_length
        FROM documents d
        WHERE d.processed_at IS NOT NULL 
        AND d.confidence_score IS NOT NULL
        AND d.processing_time_minutes > 0
        """
        
        df = pd.read_sql(query, self.db.bind)
        
        if df.empty:
            return pd.DataFrame(), pd.Series()
        
        # Обработка данных
        df = df.dropna()
        
        # Кодирование категориальных переменных
        if 'file_type' not in self.encoders:
            self.encoders['file_type'] = LabelEncoder()
            df['file_type_encoded'] = self.encoders['file_type'].fit_transform(df['file_type'].astype(str))
        else:
            df['file_type_encoded'] = self.encoders['file_type'].transform(df['file_type'].astype(str))
        
        # Выбор признаков
        feature_columns = [
            'file_type_encoded', 'confidence_score', 'hour', 
            'day_of_week', 'month', 'text_length'
        ]
        
        X = df[feature_columns]
        y = df['processing_time_minutes']
        
        return X, y
    
    def train_prior_auth_model(self) -> Dict[str, Any]:
        """Обучение модели предсказания одобрения предварительных разрешений"""
        
        X, y = self.prepare_prior_auth_data()
        
        if X.empty or len(y) < 10:
            return {"error": "Недостаточно данных для обучения модели"}
        
        # Разделение на обучающую и тестовую выборки
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Масштабирование признаков
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        # Обучение модели
        model = RandomForestClassifier(
            n_estimators=100,
            random_state=42,
            max_depth=10,
            min_samples_split=5,
            min_samples_leaf=2
        )
        
        model.fit(X_train_scaled, y_train)
        
        # Предсказания
        y_pred = model.predict(X_test_scaled)
        y_pred_proba = model.predict_proba(X_test_scaled)[:, 1]
        
        # Метрики
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred)
        recall = recall_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred)
        
        # Кросс-валидация
        cv_scores = cross_val_score(model, X_train_scaled, y_train, cv=5, scoring='accuracy')
        
        # Сохранение модели
        self.models['prior_auth_approval'] = model
        self.scalers['prior_auth_approval'] = scaler
        
        # Важность признаков
        feature_importance = dict(zip(X.columns, model.feature_importances_))
        
        metrics = {
            "accuracy": round(accuracy, 3),
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1_score": round(f1, 3),
            "cv_mean": round(cv_scores.mean(), 3),
            "cv_std": round(cv_scores.std(), 3),
            "feature_importance": feature_importance,
            "training_samples": len(X_train),
            "test_samples": len(X_test)
        }
        
        self.model_metrics['prior_auth_approval'] = metrics
        
        return metrics
    
    def train_document_processing_model(self) -> Dict[str, Any]:
        """Обучение модели предсказания времени обработки документов"""
        
        X, y = self.prepare_document_processing_data()
        
        if X.empty or len(y) < 10:
            return {"error": "Недостаточно данных для обучения модели"}
        
        # Разделение на обучающую и тестовую выборки
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Масштабирование признаков
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        # Обучение модели
        model = RandomForestRegressor(
            n_estimators=100,
            random_state=42,
            max_depth=10,
            min_samples_split=5,
            min_samples_leaf=2
        )
        
        model.fit(X_train_scaled, y_train)
        
        # Предсказания
        y_pred = model.predict(X_test_scaled)
        
        # Метрики
        mse = mean_squared_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        r2 = r2_score(y_test, y_pred)
        
        # Кросс-валидация
        cv_scores = cross_val_score(model, X_train_scaled, y_train, cv=5, scoring='r2')
        
        # Сохранение модели
        self.models['document_processing_time'] = model
        self.scalers['document_processing_time'] = scaler
        
        # Важность признаков
        feature_importance = dict(zip(X.columns, model.feature_importances_))
        
        metrics = {
            "mse": round(mse, 3),
            "rmse": round(rmse, 3),
            "r2_score": round(r2, 3),
            "cv_mean": round(cv_scores.mean(), 3),
            "cv_std": round(cv_scores.std(), 3),
            "feature_importance": feature_importance,
            "training_samples": len(X_train),
            "test_samples": len(X_test)
        }
        
        self.model_metrics['document_processing_time'] = metrics
        
        return metrics
    
    def predict_prior_auth_approval(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Предсказание одобрения предварительного разрешения"""
        
        if 'prior_auth_approval' not in self.models:
            return {"error": "Модель не обучена"}
        
        model = self.models['prior_auth_approval']
        scaler = self.scalers['prior_auth_approval']
        
        # Подготовка данных
        features = {
            'age': data.get('age', 50),
            'day_of_week': data.get('day_of_week', 1),
            'month': data.get('month', 1),
            'quarter': data.get('quarter', 1),
            'is_weekend': data.get('is_weekend', 0),
            'procedure_code_encoded': self._encode_feature('procedure_code', data.get('procedure_code', '')),
            'diagnosis_code_encoded': self._encode_feature('diagnosis_code', data.get('diagnosis_code', '')),
            'insurance_provider_encoded': self._encode_feature('insurance_provider', data.get('insurance_provider', '')),
            'gender_encoded': self._encode_feature('gender', data.get('gender', 'male'))
        }
        
        # Преобразование в DataFrame
        X = pd.DataFrame([features])
        
        # Масштабирование
        X_scaled = scaler.transform(X)
        
        # Предсказание
        prediction = model.predict(X_scaled)[0]
        probability = model.predict_proba(X_scaled)[0]
        
        return {
            "prediction": bool(prediction),
            "probability": {
                "approved": float(probability[1]),
                "denied": float(probability[0])
            },
            "confidence": float(max(probability))
        }
    
    def predict_document_processing_time(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Предсказание времени обработки документа"""
        
        if 'document_processing_time' not in self.models:
            return {"error": "Модель не обучена"}
        
        model = self.models['document_processing_time']
        scaler = self.scalers['document_processing_time']
        
        # Подготовка данных
        features = {
            'file_type_encoded': self._encode_feature('file_type', data.get('file_type', 'pdf')),
            'confidence_score': data.get('confidence_score', 0.8),
            'hour': data.get('hour', 12),
            'day_of_week': data.get('day_of_week', 1),
            'month': data.get('month', 1),
            'text_length': data.get('text_length', 1000)
        }
        
        # Преобразование в DataFrame
        X = pd.DataFrame([features])
        
        # Масштабирование
        X_scaled = scaler.transform(X)
        
        # Предсказание
        prediction = model.predict(X_scaled)[0]
        
        return {
            "predicted_time_minutes": float(prediction),
            "predicted_time_hours": float(prediction / 60)
        }
    
    def _encode_feature(self, feature_name: str, value: str) -> int:
        """Кодирование признака"""
        if feature_name in self.encoders:
            try:
                return self.encoders[feature_name].transform([str(value)])[0]
            except ValueError:
                # Если значение не найдено в энкодере, возвращаем 0
                return 0
        return 0
    
    def get_model_performance(self) -> Dict[str, Any]:
        """Получение производительности моделей"""
        return self.model_metrics
    
    def save_models(self, filepath: str):
        """Сохранение моделей"""
        model_data = {
            'models': self.models,
            'scalers': self.scalers,
            'encoders': self.encoders,
            'metrics': self.model_metrics
        }
        joblib.dump(model_data, filepath)
        logger.info(f"Models saved to {filepath}")
    
    def load_models(self, filepath: str):
        """Загрузка моделей"""
        try:
            model_data = joblib.load(filepath)
            self.models = model_data['models']
            self.scalers = model_data['scalers']
            self.encoders = model_data['encoders']
            self.model_metrics = model_data['metrics']
            logger.info(f"Models loaded from {filepath}")
        except Exception as e:
            logger.error(f"Error loading models: {e}")

class MLService:
    """Сервис машинного обучения"""
    
    def __init__(self, db: Session):
        self.db = db
        self.model_manager = MLModelManager(db)
    
    def train_all_models(self) -> Dict[str, Any]:
        """Обучение всех моделей"""
        results = {}
        
        # Обучение модели предварительных разрешений
        try:
            results['prior_auth_approval'] = self.model_manager.train_prior_auth_model()
        except Exception as e:
            results['prior_auth_approval'] = {"error": str(e)}
        
        # Обучение модели времени обработки документов
        try:
            results['document_processing_time'] = self.model_manager.train_document_processing_model()
        except Exception as e:
            results['document_processing_time'] = {"error": str(e)}
        
        return results
    
    def get_recommendations(self, patient_id: int) -> Dict[str, Any]:
        """Получение рекомендаций для пациента"""
        
        # Получение данных пациента
        patient = self.db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            return {"error": "Patient not found"}
        
        # Получение истории предварительных разрешений
        prior_auths = self.db.query(PriorAuth).filter(PriorAuth.patient_id == patient_id).all()
        
        recommendations = {
            "patient_id": patient_id,
            "recommendations": [],
            "risk_factors": [],
            "success_probability": 0.5
        }
        
        if prior_auths:
            # Анализ истории
            approved_count = sum(1 for pa in prior_auths if pa.status == 'approved')
            total_count = len(prior_auths)
            approval_rate = approved_count / total_count if total_count > 0 else 0
            
            recommendations["success_probability"] = approval_rate
            
            # Рекомендации на основе истории
            if approval_rate < 0.5:
                recommendations["recommendations"].append("Рассмотрите альтернативные процедуры")
                recommendations["risk_factors"].append("Низкий процент одобрения в прошлом")
            
            if approval_rate > 0.8:
                recommendations["recommendations"].append("Высокая вероятность одобрения")
        
        # Рекомендации на основе возраста
        age = (datetime.utcnow() - patient.date_of_birth).days / 365.25
        if age > 65:
            recommendations["recommendations"].append("Учитывайте возрастные особенности при подаче заявки")
        
        return recommendations

# Эндпоинты машинного обучения
def create_ml_endpoints(app: FastAPI):
    """Создание эндпоинтов машинного обучения"""
    
    @app.post("/ml/train-models")
    async def train_models(
        background_tasks: BackgroundTasks,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Обучение моделей машинного обучения"""
        service = MLService(db)
        
        def train_models_task():
            results = service.train_all_models()
            logger.info(f"Model training completed: {results}")
        
        background_tasks.add_task(train_models_task)
        
        return {"message": "Model training started in background"}
    
    @app.get("/ml/model-performance")
    async def get_model_performance(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение производительности моделей"""
        service = MLService(db)
        performance = service.model_manager.get_model_performance()
        return performance
    
    @app.post("/ml/predict-prior-auth")
    async def predict_prior_auth_approval(
        data: Dict[str, Any],
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Предсказание одобрения предварительного разрешения"""
        service = MLService(db)
        prediction = service.model_manager.predict_prior_auth_approval(data)
        return prediction
    
    @app.post("/ml/predict-processing-time")
    async def predict_document_processing_time(
        data: Dict[str, Any],
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Предсказание времени обработки документа"""
        service = MLService(db)
        prediction = service.model_manager.predict_document_processing_time(data)
        return prediction
    
    @app.get("/ml/recommendations/{patient_id}")
    async def get_patient_recommendations(
        patient_id: int,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение рекомендаций для пациента"""
        service = MLService(db)
        recommendations = service.get_recommendations(patient_id)
        return recommendations
    
    @app.get("/ml/insights")
    async def get_ml_insights(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение инсайтов машинного обучения"""
        service = MLService(db)
        
        # Анализ паттернов в данных
        insights = {
            "data_quality": {
                "total_documents": db.query(Document).count(),
                "documents_with_confidence": db.query(Document).filter(Document.confidence_score.isnot(None)).count(),
                "total_prior_auths": db.query(PriorAuth).count(),
                "completed_prior_auths": db.query(PriorAuth).filter(PriorAuth.status.in_(['approved', 'denied'])).count()
            },
            "recommendations": [
                "Регулярно переобучайте модели на новых данных",
                "Мониторьте производительность моделей",
                "Добавляйте новые признаки для улучшения точности"
            ]
        }
        
        return insights
