from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging

from database import get_db
from models import User, Document, PriorAuth
from auth import get_current_active_user

logger = logging.getLogger(__name__)

class NotificationType(str, Enum):
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    SLACK = "slack"
    TEAMS = "teams"

class NotificationPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class NotificationStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    DELIVERED = "delivered"

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    type = Column(String)  # email, sms, push, slack, teams
    priority = Column(String)  # low, medium, high, critical
    title = Column(String)
    message = Column(Text)
    data = Column(JSON)  # Дополнительные данные
    status = Column(String)  # pending, sent, failed, delivered
    sent_at = Column(DateTime)
    delivered_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

class NotificationTemplate(Base):
    __tablename__ = "notification_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True)
    type = Column(String)
    subject = Column(String)
    template = Column(Text)
    variables = Column(JSON)  # Переменные для шаблона
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class NotificationService:
    """Сервис для отправки уведомлений"""
    
    def __init__(self):
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
        self.teams_webhook = os.getenv("TEAMS_WEBHOOK_URL")
    
    async def send_email(self, to_email: str, subject: str, message: str, html_message: Optional[str] = None):
        """Отправка email уведомления"""
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.smtp_username
            msg['To'] = to_email
            
            # Текстовая версия
            text_part = MIMEText(message, 'plain', 'utf-8')
            msg.attach(text_part)
            
            # HTML версия (если есть)
            if html_message:
                html_part = MIMEText(html_message, 'html', 'utf-8')
                msg.attach(html_part)
            
            # Отправка
            server = smtplib.SMTP(self.smtp_host, self.smtp_port)
            server.starttls()
            server.login(self.smtp_username, self.smtp_password)
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")
            return False
    
    async def send_sms(self, phone_number: str, message: str):
        """Отправка SMS уведомления (заглушка)"""
        # В реальной системе здесь будет интеграция с SMS провайдером
        logger.info(f"SMS sent to {phone_number}: {message}")
        return True
    
    async def send_push_notification(self, user_id: int, title: str, message: str, data: Optional[Dict] = None):
        """Отправка push уведомления"""
        # В реальной системе здесь будет интеграция с FCM или аналогичным сервисом
        logger.info(f"Push notification sent to user {user_id}: {title}")
        return True
    
    async def send_slack_message(self, channel: str, message: str, attachments: Optional[List] = None):
        """Отправка сообщения в Slack"""
        if not self.slack_webhook:
            logger.warning("Slack webhook not configured")
            return False
        
        try:
            payload = {
                "channel": channel,
                "text": message,
                "attachments": attachments or []
            }
            
            response = requests.post(self.slack_webhook, json=payload)
            response.raise_for_status()
            
            logger.info(f"Slack message sent to {channel}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send Slack message: {e}")
            return False
    
    async def send_teams_message(self, message: str, title: Optional[str] = None):
        """Отправка сообщения в Microsoft Teams"""
        if not self.teams_webhook:
            logger.warning("Teams webhook not configured")
            return False
        
        try:
            payload = {
                "text": message,
                "title": title or "Trellis Notification"
            }
            
            response = requests.post(self.teams_webhook, json=payload)
            response.raise_for_status()
            
            logger.info("Teams message sent successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send Teams message: {e}")
            return False

class NotificationManager:
    """Менеджер уведомлений"""
    
    def __init__(self, db: Session):
        self.db = db
        self.service = NotificationService()
    
    async def create_notification(
        self,
        user_id: int,
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        data: Optional[Dict] = None
    ) -> Notification:
        """Создание уведомления"""
        
        notification = Notification(
            user_id=user_id,
            type=notification_type.value,
            priority=priority.value,
            title=title,
            message=message,
            data=data or {},
            status=NotificationStatus.PENDING.value
        )
        
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)
        
        return notification
    
    async def send_notification(self, notification: Notification, background_tasks: BackgroundTasks):
        """Отправка уведомления"""
        
        try:
            success = False
            
            if notification.type == NotificationType.EMAIL.value:
                user = self.db.query(User).filter(User.id == notification.user_id).first()
                if user and user.email:
                    success = await self.service.send_email(
                        user.email,
                        notification.title,
                        notification.message
                    )
            
            elif notification.type == NotificationType.SMS.value:
                user = self.db.query(User).filter(User.id == notification.user_id).first()
                if user and user.phone:
                    success = await self.service.send_sms(
                        user.phone,
                        notification.message
                    )
            
            elif notification.type == NotificationType.PUSH.value:
                success = await self.service.send_push_notification(
                    notification.user_id,
                    notification.title,
                    notification.message,
                    notification.data
                )
            
            elif notification.type == NotificationType.SLACK.value:
                success = await self.service.send_slack_message(
                    notification.data.get("channel", "#general"),
                    notification.message
                )
            
            elif notification.type == NotificationType.TEAMS.value:
                success = await self.service.send_teams_message(
                    notification.message,
                    notification.title
                )
            
            # Обновление статуса
            if success:
                notification.status = NotificationStatus.SENT.value
                notification.sent_at = datetime.utcnow()
            else:
                notification.status = NotificationStatus.FAILED.value
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to send notification {notification.id}: {e}")
            notification.status = NotificationStatus.FAILED.value
            self.db.commit()
    
    async def send_bulk_notification(
        self,
        user_ids: List[int],
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        data: Optional[Dict] = None,
        background_tasks: BackgroundTasks = None
    ):
        """Массовая отправка уведомлений"""
        
        notifications = []
        for user_id in user_ids:
            notification = await self.create_notification(
                user_id, notification_type, title, message, priority, data
            )
            notifications.append(notification)
        
        # Отправка в фоновом режиме
        if background_tasks:
            for notification in notifications:
                background_tasks.add_task(self.send_notification, notification, background_tasks)
        
        return notifications

# Предустановленные шаблоны уведомлений
def create_default_templates(db: Session):
    """Создание стандартных шаблонов уведомлений"""
    
    templates = [
        {
            "name": "document_processed",
            "type": "email",
            "subject": "Документ обработан - Trellis",
            "template": """
            Здравствуйте, {{user_name}}!
            
            Ваш документ "{{document_name}}" был успешно обработан системой Trellis.
            
            Статус: {{status}}
            Уверенность ИИ: {{confidence_score}}%
            
            С уважением,
            Команда Trellis
            """,
            "variables": ["user_name", "document_name", "status", "confidence_score"]
        },
        {
            "name": "prior_auth_approved",
            "type": "email",
            "subject": "Предварительное разрешение одобрено - Trellis",
            "template": """
            Здравствуйте, {{user_name}}!
            
            Ваше предварительное разрешение было одобрено.
            
            Процедура: {{procedure_code}}
            Пациент: {{patient_name}}
            Номер разрешения: {{approval_number}}
            
            С уважением,
            Команда Trellis
            """,
            "variables": ["user_name", "procedure_code", "patient_name", "approval_number"]
        },
        {
            "name": "system_alert",
            "type": "slack",
            "subject": "Системное уведомление",
            "template": "🚨 {{alert_type}}: {{message}}",
            "variables": ["alert_type", "message"]
        }
    ]
    
    for template_data in templates:
        existing = db.query(NotificationTemplate).filter(
            NotificationTemplate.name == template_data["name"]
        ).first()
        
        if not existing:
            template = NotificationTemplate(**template_data)
            db.add(template)
    
    db.commit()

# Эндпоинты для уведомлений
def create_notification_endpoints(app: FastAPI):
    """Создание эндпоинтов для уведомлений"""
    
    @app.post("/notifications/send")
    async def send_notification(
        user_id: int,
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        data: Optional[Dict] = None,
        background_tasks: BackgroundTasks = BackgroundTasks(),
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Отправка уведомления"""
        manager = NotificationManager(db)
        
        notification = await manager.create_notification(
            user_id, notification_type, title, message, priority, data
        )
        
        await manager.send_notification(notification, background_tasks)
        
        return {"message": "Notification sent successfully", "notification_id": notification.id}
    
    @app.post("/notifications/bulk-send")
    async def send_bulk_notification(
        user_ids: List[int],
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        data: Optional[Dict] = None,
        background_tasks: BackgroundTasks = BackgroundTasks(),
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Массовая отправка уведомлений"""
        manager = NotificationManager(db)
        
        notifications = await manager.send_bulk_notification(
            user_ids, notification_type, title, message, priority, data, background_tasks
        )
        
        return {
            "message": f"Bulk notification sent to {len(notifications)} users",
            "notification_ids": [n.id for n in notifications]
        }
    
    @app.get("/notifications/history")
    async def get_notification_history(
        skip: int = 0,
        limit: int = 100,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение истории уведомлений"""
        notifications = db.query(Notification).filter(
            Notification.user_id == current_user.id
        ).offset(skip).limit(limit).all()
        
        return notifications
    
    @app.get("/notifications/templates")
    async def get_notification_templates(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ):
        """Получение шаблонов уведомлений"""
        templates = db.query(NotificationTemplate).filter(
            NotificationTemplate.is_active == True
        ).all()
        
        return templates
