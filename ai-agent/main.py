import openai
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime
import os
from langchain.llms import OpenAI
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройка OpenAI
openai.api_key = os.getenv("OPENAI_API_KEY")

class MedicalAIAgent:
    """ИИ-агент для обработки медицинских документов"""
    
    def __init__(self):
        self.llm = OpenAI(temperature=0.1, max_tokens=2000)
        self.setup_prompts()
    
    def setup_prompts(self):
        """Настройка промптов для различных типов медицинских документов"""
        
        # Промпт для извлечения структурированных данных
        self.extraction_prompt = PromptTemplate(
            input_variables=["text", "document_type"],
            template="""
            Вы - медицинский ИИ-эксперт. Проанализируйте следующий медицинский документ и извлеките структурированные данные.
            
            Тип документа: {document_type}
            
            Текст документа:
            {text}
            
            Извлеките следующую информацию в формате JSON:
            {{
                "patient_info": {{
                    "name": "ФИО пациента",
                    "date_of_birth": "дата рождения",
                    "gender": "пол",
                    "phone": "телефон",
                    "address": "адрес"
                }},
                "medical_info": {{
                    "diagnosis": ["список диагнозов"],
                    "medications": ["список лекарств"],
                    "procedures": ["список процедур"],
                    "lab_results": [
                        {{
                            "test_name": "название теста",
                            "value": "значение",
                            "unit": "единица измерения",
                            "reference_range": "нормальный диапазон",
                            "date": "дата проведения"
                        }}
                    ],
                    "vital_signs": {{
                        "blood_pressure": "артериальное давление",
                        "heart_rate": "пульс",
                        "temperature": "температура",
                        "weight": "вес",
                        "height": "рост"
                    }}
                }},
                "insurance_info": {{
                    "provider": "страховая компания",
                    "policy_number": "номер полиса",
                    "group_number": "групповой номер"
                }},
                "provider_info": {{
                    "doctor_name": "ФИО врача",
                    "specialty": "специальность",
                    "license_number": "номер лицензии"
                }},
                "confidence_score": 0.95,
                "extracted_entities": [
                    {{
                        "entity": "название сущности",
                        "type": "тип сущности",
                        "value": "значение",
                        "confidence": 0.9
                    }}
                ]
            }}
            
            Отвечайте только в формате JSON без дополнительных комментариев.
            """
        )
        
        # Промпт для анализа предварительных разрешений
        self.prior_auth_prompt = PromptTemplate(
            input_variables=["patient_data", "procedure_data"],
            template="""
            Вы - эксперт по предварительным разрешениям в медицине. Проанализируйте данные пациента и процедуры для определения вероятности одобрения.
            
            Данные пациента:
            {patient_data}
            
            Данные процедуры:
            {procedure_data}
            
            Проанализируйте и предоставьте:
            {{
                "approval_probability": 0.85,
                "required_documentation": ["список необходимых документов"],
                "potential_issues": ["потенциальные проблемы"],
                "recommendations": ["рекомендации для повышения вероятности одобрения"],
                "estimated_processing_time": "5-7 рабочих дней",
                "alternative_procedures": ["альтернативные процедуры если есть"]
            }}
            
            Отвечайте только в формате JSON.
            """
        )
    
    def process_document(self, text: str, document_type: str = "general") -> Dict[str, Any]:
        """Обработка медицинского документа с помощью ИИ"""
        
        try:
            # Создание цепочки для извлечения данных
            extraction_chain = LLMChain(
                llm=self.llm,
                prompt=self.extraction_prompt
            )
            
            # Обработка документа
            result = extraction_chain.run(text=text, document_type=document_type)
            
            # Парсинг JSON результата
            structured_data = json.loads(result)
            
            # Валидация и очистка данных
            structured_data = self.validate_and_clean_data(structured_data)
            
            logger.info(f"Successfully processed document of type: {document_type}")
            return structured_data
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error: {e}")
            return self._fallback_processing(text, document_type)
        except Exception as e:
            logger.error(f"Error processing document: {e}")
            return self._fallback_processing(text, document_type)
    
    def validate_and_clean_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Валидация и очистка извлеченных данных"""
        
        # Очистка текстовых полей
        if "patient_info" in data:
            for key, value in data["patient_info"].items():
                if isinstance(value, str):
                    data["patient_info"][key] = value.strip()
        
        # Валидация дат
        if "patient_info" in data and "date_of_birth" in data["patient_info"]:
            dob = data["patient_info"]["date_of_birth"]
            if dob and not self._is_valid_date(dob):
                data["patient_info"]["date_of_birth"] = None
        
        # Валидация медицинских данных
        if "medical_info" in data:
            medical_info = data["medical_info"]
            
            # Очистка списков
            for key in ["diagnosis", "medications", "procedures"]:
                if key in medical_info and isinstance(medical_info[key], list):
                    medical_info[key] = [item.strip() for item in medical_info[key] if item.strip()]
        
        return data
    
    def analyze_prior_auth(self, patient_data: Dict[str, Any], procedure_data: Dict[str, Any]) -> Dict[str, Any]:
        """Анализ предварительного разрешения"""
        
        try:
            prior_auth_chain = LLMChain(
                llm=self.llm,
                prompt=self.prior_auth_prompt
            )
            
            result = prior_auth_chain.run(
                patient_data=json.dumps(patient_data, ensure_ascii=False),
                procedure_data=json.dumps(procedure_data, ensure_ascii=False)
            )
            
            return json.loads(result)
            
        except Exception as e:
            logger.error(f"Error analyzing prior auth: {e}")
            return {
                "approval_probability": 0.5,
                "required_documentation": [],
                "potential_issues": ["Ошибка анализа"],
                "recommendations": ["Обратитесь к специалисту"],
                "estimated_processing_time": "Неизвестно"
            }
    
    def extract_clinical_entities(self, text: str) -> List[Dict[str, Any]]:
        """Извлечение клинических сущностей из текста"""
        
        entities = []
        
        # Регулярные выражения для поиска медицинских сущностей
        patterns = {
            "diagnosis": r"(?:диагноз|заболевание|патология):\s*([^\n\r]+)",
            "medication": r"(?:лекарство|препарат|медикамент):\s*([^\n\r]+)",
            "procedure": r"(?:процедура|операция|манипуляция):\s*([^\n\r]+)",
            "lab_result": r"(?:анализ|тест|исследование):\s*([^\n\r]+)",
            "vital_sign": r"(?:давление|пульс|температура|вес):\s*([^\n\r]+)"
        }
        
        for entity_type, pattern in patterns.items():
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append({
                    "entity": match.group(1).strip(),
                    "type": entity_type,
                    "value": match.group(1).strip(),
                    "confidence": 0.8,
                    "position": match.start()
                })
        
        return entities
    
    def _is_valid_date(self, date_str: str) -> bool:
        """Проверка валидности даты"""
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return True
        except ValueError:
            try:
                datetime.strptime(date_str, "%d.%m.%Y")
                return True
            except ValueError:
                return False
    
    def _fallback_processing(self, text: str, document_type: str) -> Dict[str, Any]:
        """Резервная обработка при ошибках ИИ"""
        
        return {
            "patient_info": {
                "name": None,
                "date_of_birth": None,
                "gender": None,
                "phone": None,
                "address": None
            },
            "medical_info": {
                "diagnosis": [],
                "medications": [],
                "procedures": [],
                "lab_results": [],
                "vital_signs": {}
            },
            "insurance_info": {
                "provider": None,
                "policy_number": None,
                "group_number": None
            },
            "provider_info": {
                "doctor_name": None,
                "specialty": None,
                "license_number": None
            },
            "confidence_score": 0.3,
            "extracted_entities": self.extract_clinical_entities(text),
            "error": "Fallback processing used"
        }

# Глобальный экземпляр агента
ai_agent = MedicalAIAgent()

def process_document_with_ai(text: str, document_type: str = "general") -> Dict[str, Any]:
    """Функция для обработки документа с помощью ИИ"""
    return ai_agent.process_document(text, document_type)

def analyze_prior_auth_with_ai(patient_data: Dict[str, Any], procedure_data: Dict[str, Any]) -> Dict[str, Any]:
    """Функция для анализа предварительного разрешения с помощью ИИ"""
    return ai_agent.analyze_prior_auth(patient_data, procedure_data)
