import pytesseract
import cv2
import numpy as np
from PIL import Image
import fitz  # PyMuPDF
import logging
from typing import Optional, Dict, Any
import os
import tempfile

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """Класс для обработки медицинских документов"""
    
    def __init__(self):
        # Настройка Tesseract (путь может отличаться в зависимости от системы)
        if os.name == 'nt':  # Windows
            pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        
        # Настройка языков для OCR
        self.languages = 'rus+eng'  # Русский и английский
    
    def extract_text_from_image(self, image_path: str) -> str:
        """Извлечение текста из изображения с помощью OCR"""
        
        try:
            # Загрузка изображения
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError(f"Не удалось загрузить изображение: {image_path}")
            
            # Предобработка изображения для улучшения OCR
            processed_image = self._preprocess_image(image)
            
            # Извлечение текста
            text = pytesseract.image_to_string(
                processed_image, 
                lang=self.languages,
                config='--psm 6'  # Предполагаем единый блок текста
            )
            
            logger.info(f"Successfully extracted text from image: {image_path}")
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from image {image_path}: {e}")
            return ""
    
    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Извлечение текста из PDF документа"""
        
        try:
            text = ""
            
            # Открытие PDF документа
            doc = fitz.open(pdf_path)
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                
                # Попытка извлечь текст напрямую
                page_text = page.get_text()
                
                if page_text.strip():
                    text += page_text + "\n"
                else:
                    # Если текста нет, конвертируем страницу в изображение и используем OCR
                    pix = page.get_pixmap()
                    img_data = pix.tobytes("png")
                    
                    # Сохранение временного изображения
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_file:
                        tmp_file.write(img_data)
                        tmp_path = tmp_file.name
                    
                    try:
                        ocr_text = self.extract_text_from_image(tmp_path)
                        text += ocr_text + "\n"
                    finally:
                        os.unlink(tmp_path)
            
            doc.close()
            
            logger.info(f"Successfully extracted text from PDF: {pdf_path}")
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF {pdf_path}: {e}")
            return ""
    
    def extract_text_from_document(self, file_path: str) -> str:
        """Извлечение текста из документа (универсальный метод)"""
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        
        file_extension = os.path.splitext(file_path)[1].lower()
        
        if file_extension in ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']:
            return self.extract_text_from_image(file_path)
        elif file_extension == '.pdf':
            return self.extract_text_from_pdf(file_path)
        else:
            logger.warning(f"Неподдерживаемый формат файла: {file_extension}")
            return ""
    
    def _preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Предобработка изображения для улучшения качества OCR"""
        
        # Конвертация в оттенки серого
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Удаление шума
        denoised = cv2.medianBlur(gray, 3)
        
        # Улучшение контраста
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)
        
        # Бинаризация (адаптивная)
        binary = cv2.adaptiveThreshold(
            enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        
        # Морфологические операции для очистки
        kernel = np.ones((1, 1), np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        
        return cleaned
    
    def detect_document_type(self, text: str) -> str:
        """Определение типа медицинского документа по тексту"""
        
        text_lower = text.lower()
        
        # Ключевые слова для определения типа документа
        document_types = {
            "medical_record": ["медицинская карта", "история болезни", "медкарта"],
            "prescription": ["рецепт", "назначение", "лекарство"],
            "lab_result": ["анализ", "лаборатория", "результат", "исследование"],
            "discharge_summary": ["выписка", "эпикриз", "заключение"],
            "insurance_form": ["страховка", "полис", "страховая"],
            "prior_auth": ["предварительное разрешение", "авторизация", "одобрение"]
        }
        
        for doc_type, keywords in document_types.items():
            if any(keyword in text_lower for keyword in keywords):
                return doc_type
        
        return "general"
    
    def extract_structured_data(self, text: str) -> Dict[str, Any]:
        """Извлечение структурированных данных из текста"""
        
        import re
        
        structured_data = {
            "patient_name": None,
            "date_of_birth": None,
            "phone": None,
            "email": None,
            "diagnosis": [],
            "medications": [],
            "procedures": []
        }
        
        # Извлечение имени пациента
        name_patterns = [
            r"пациент[:\s]+([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+)",
            r"ф\.и\.о\.?\s*[:\s]+([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+)",
            r"больной[:\s]+([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+)"
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                structured_data["patient_name"] = match.group(1)
                break
        
        # Извлечение даты рождения
        dob_patterns = [
            r"дата рождения[:\s]+(\d{1,2}[./]\d{1,2}[./]\d{4})",
            r"родился[:\s]+(\d{1,2}[./]\d{1,2}[./]\d{4})",
            r"д\.р\.?\s*[:\s]+(\d{1,2}[./]\d{1,2}[./]\d{4})"
        ]
        
        for pattern in dob_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                structured_data["date_of_birth"] = match.group(1)
                break
        
        # Извлечение телефона
        phone_pattern = r"(\+?7|8)?[\s\-]?\(?(\d{3})\)?[\s\-]?(\d{3})[\s\-]?(\d{2})[\s\-]?(\d{2})"
        phone_match = re.search(phone_pattern, text)
        if phone_match:
            structured_data["phone"] = phone_match.group(0)
        
        # Извлечение email
        email_pattern = r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})"
        email_match = re.search(email_pattern, text)
        if email_match:
            structured_data["email"] = email_match.group(1)
        
        return structured_data

# Глобальный экземпляр процессора
document_processor = DocumentProcessor()

def extract_text_from_document(file_path: str) -> str:
    """Функция для извлечения текста из документа"""
    return document_processor.extract_text_from_document(file_path)

def detect_document_type(text: str) -> str:
    """Функция для определения типа документа"""
    return document_processor.detect_document_type(text)
