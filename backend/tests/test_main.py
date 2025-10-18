import pytest
import asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import tempfile
import os
from datetime import datetime, timedelta

from main import app
from database import get_db, Base
from models import User, Patient, Document, PriorAuth
from auth import get_password_hash, create_access_token
from notifications import NotificationManager
from integrations.emr_integrations import EMRIntegrationManager

# Настройка тестовой базы данных
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

# Создание тестовой базы данных
Base.metadata.create_all(bind=engine)

# Тестовые данные
TEST_USER_DATA = {
    "email": "test@example.com",
    "password": "testpassword123",
    "name": "Test User",
    "role": "doctor"
}

TEST_PATIENT_DATA = {
    "first_name": "Иван",
    "last_name": "Петров",
    "date_of_birth": "1990-01-01",
    "gender": "male",
    "phone": "+7-900-123-45-67",
    "email": "ivan.petrov@example.com",
    "address": "Москва, ул. Тестовая, д. 1"
}

TEST_DOCUMENT_DATA = {
    "filename": "test_document.pdf",
    "file_path": "/uploads/test_document.pdf",
    "extracted_text": "Тестовый медицинский документ",
    "structured_data": '{"patient_info": {"name": "Иван Петров"}, "medical_info": {"diagnosis": ["Тестовый диагноз"]}}',
    "status": "processed",
    "confidence_score": 0.95
}

class TestAuth:
    """Тесты аутентификации"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        self.db.refresh(test_user)
        self.test_user = test_user
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_user_registration(self):
        """Тест регистрации пользователя"""
        response = self.client.post("/auth/register", json={
            "email": "newuser@example.com",
            "password": "newpassword123",
            "name": "New User",
            "role": "staff"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert data["name"] == "New User"
        assert data["role"] == "staff"
    
    def test_user_login(self):
        """Тест входа пользователя"""
        response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_invalid_login(self):
        """Тест входа с неверными данными"""
        response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": "wrongpassword"
        })
        
        assert response.status_code == 401
    
    def test_get_current_user(self):
        """Тест получения текущего пользователя"""
        # Получение токена
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        token = login_response.json()["access_token"]
        
        # Получение профиля
        headers = {"Authorization": f"Bearer {token}"}
        response = self.client.get("/auth/me", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == TEST_USER_DATA["email"]

class TestPatients:
    """Тесты управления пациентами"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя и получение токена
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        self.db.refresh(test_user)
        
        # Получение токена
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_create_patient(self):
        """Тест создания пациента"""
        response = self.client.post("/patients", json=TEST_PATIENT_DATA, headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["first_name"] == TEST_PATIENT_DATA["first_name"]
        assert data["last_name"] == TEST_PATIENT_DATA["last_name"]
    
    def test_get_patients(self):
        """Тест получения списка пациентов"""
        # Создание пациента
        self.client.post("/patients", json=TEST_PATIENT_DATA, headers=self.headers)
        
        # Получение списка
        response = self.client.get("/patients", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
    
    def test_get_patient_by_id(self):
        """Тест получения пациента по ID"""
        # Создание пациента
        create_response = self.client.post("/patients", json=TEST_PATIENT_DATA, headers=self.headers)
        patient_id = create_response.json()["id"]
        
        # Получение пациента
        response = self.client.get(f"/patients/{patient_id}", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == patient_id

class TestDocuments:
    """Тесты обработки документов"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя и получение токена
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_upload_document(self):
        """Тест загрузки документа"""
        # Создание тестового файла
        test_file_content = b"Test document content"
        
        response = self.client.post(
            "/documents/upload",
            files={"file": ("test_document.pdf", test_file_content, "application/pdf")},
            headers=self.headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "test_document.pdf"
        assert data["status"] == "processed"
    
    def test_get_documents(self):
        """Тест получения списка документов"""
        response = self.client.get("/documents", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

class TestPriorAuths:
    """Тесты предварительных разрешений"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя и получение токена
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        
        # Создание тестового пациента
        test_patient = Patient(**TEST_PATIENT_DATA)
        self.db.add(test_patient)
        self.db.commit()
        self.db.refresh(test_patient)
        self.patient_id = test_patient.id
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_create_prior_auth(self):
        """Тест создания предварительного разрешения"""
        prior_auth_data = {
            "patient_id": self.patient_id,
            "procedure_code": "99213",
            "diagnosis_code": "Z00.00",
            "insurance_provider": "Test Insurance",
            "requested_date": "2024-01-01",
            "notes": "Test prior auth"
        }
        
        response = self.client.post("/prior-auths", json=prior_auth_data, headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["procedure_code"] == "99213"
        assert data["status"] == "pending"
    
    def test_approve_prior_auth(self):
        """Тест одобрения предварительного разрешения"""
        # Создание предварительного разрешения
        prior_auth_data = {
            "patient_id": self.patient_id,
            "procedure_code": "99213",
            "diagnosis_code": "Z00.00",
            "insurance_provider": "Test Insurance",
            "requested_date": "2024-01-01"
        }
        create_response = self.client.post("/prior-auths", json=prior_auth_data, headers=self.headers)
        prior_auth_id = create_response.json()["id"]
        
        # Одобрение
        response = self.client.put(f"/prior-auths/{prior_auth_id}/approve", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Prior auth approved successfully"

class TestNotifications:
    """Тесты системы уведомлений"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        self.db.refresh(test_user)
        self.test_user = test_user
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_send_notification(self):
        """Тест отправки уведомления"""
        notification_data = {
            "user_id": self.test_user.id,
            "notification_type": "email",
            "title": "Test Notification",
            "message": "This is a test notification",
            "priority": "medium"
        }
        
        response = self.client.post("/notifications/send", json=notification_data, headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "notification_id" in data

class TestEMRIntegrations:
    """Тесты EMR интеграций"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        
        # Создание тестового пациента
        test_patient = Patient(**TEST_PATIENT_DATA)
        self.db.add(test_patient)
        self.db.commit()
        self.db.refresh(test_patient)
        self.patient_id = test_patient.id
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_get_emr_configs(self):
        """Тест получения конфигураций EMR"""
        response = self.client.get("/emr/configs", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

# Интеграционные тесты
class TestIntegration:
    """Интеграционные тесты"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        self.db.refresh(test_user)
        self.test_user = test_user
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_complete_workflow(self):
        """Тест полного рабочего процесса"""
        # 1. Создание пациента
        patient_response = self.client.post("/patients", json=TEST_PATIENT_DATA, headers=self.headers)
        assert patient_response.status_code == 200
        patient_id = patient_response.json()["id"]
        
        # 2. Загрузка документа
        test_file_content = b"Test medical document"
        document_response = self.client.post(
            "/documents/upload",
            files={"file": ("test_document.pdf", test_file_content, "application/pdf")},
            data={"patient_id": patient_id},
            headers=self.headers
        )
        assert document_response.status_code == 200
        document_id = document_response.json()["id"]
        
        # 3. Создание предварительного разрешения
        prior_auth_data = {
            "patient_id": patient_id,
            "procedure_code": "99213",
            "diagnosis_code": "Z00.00",
            "insurance_provider": "Test Insurance",
            "requested_date": "2024-01-01"
        }
        prior_auth_response = self.client.post("/prior-auths", json=prior_auth_data, headers=self.headers)
        assert prior_auth_response.status_code == 200
        prior_auth_id = prior_auth_response.json()["id"]
        
        # 4. Одобрение предварительного разрешения
        approve_response = self.client.put(f"/prior-auths/{prior_auth_id}/approve", headers=self.headers)
        assert approve_response.status_code == 200
        
        # 5. Получение аналитики
        analytics_response = self.client.get("/analytics/overview", headers=self.headers)
        assert analytics_response.status_code == 200
        analytics_data = analytics_response.json()
        assert analytics_data["total_patients"] >= 1
        assert analytics_data["total_documents"] >= 1
        assert analytics_data["total_prior_auths"] >= 1

# Нагрузочные тесты
class TestPerformance:
    """Тесты производительности"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.client = TestClient(app)
        self.db = TestingSessionLocal()
        
        # Создание тестового пользователя
        hashed_password = get_password_hash(TEST_USER_DATA["password"])
        test_user = User(
            email=TEST_USER_DATA["email"],
            name=TEST_USER_DATA["name"],
            role=TEST_USER_DATA["role"],
            password_hash=hashed_password,
            is_active=True
        )
        self.db.add(test_user)
        self.db.commit()
        
        login_response = self.client.post("/auth/login", json={
            "email": TEST_USER_DATA["email"],
            "password": TEST_USER_DATA["password"]
        })
        self.token = login_response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.db.close()
    
    def test_concurrent_requests(self):
        """Тест одновременных запросов"""
        import threading
        import time
        
        results = []
        
        def make_request():
            response = self.client.get("/patients", headers=self.headers)
            results.append(response.status_code)
        
        # Создание 10 одновременных запросов
        threads = []
        for _ in range(10):
            thread = threading.Thread(target=make_request)
            threads.append(thread)
            thread.start()
        
        # Ожидание завершения всех потоков
        for thread in threads:
            thread.join()
        
        # Проверка результатов
        assert len(results) == 10
        assert all(status == 200 for status in results)

# Запуск тестов
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
