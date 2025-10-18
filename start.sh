#!/bin/bash

# Trellis Medical Automation Platform - Quick Start Script
# Этот скрипт поможет быстро запустить систему Trellis

set -e

echo "🏥 Trellis Medical Automation Platform - Quick Start"
echo "=================================================="

# Проверка наличия Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен. Пожалуйста, установите Docker и попробуйте снова."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен. Пожалуйста, установите Docker Compose и попробуйте снова."
    exit 1
fi

# Создание директорий
echo "📁 Создание необходимых директорий..."
mkdir -p uploads logs

# Копирование файла конфигурации
if [ ! -f .env ]; then
    echo "📋 Создание файла конфигурации..."
    cp env.example .env
    echo "⚠️  Пожалуйста, отредактируйте файл .env и добавьте ваши API ключи"
    echo "   Особенно важно добавить OPENAI_API_KEY для работы ИИ-агента"
fi

# Сборка образов
echo "🔨 Сборка Docker образов..."
docker-compose build

# Запуск базы данных
echo "🗄️  Запуск базы данных..."
docker-compose up -d postgres redis

# Ожидание готовности базы данных
echo "⏳ Ожидание готовности базы данных..."
sleep 10

# Запуск всех сервисов
echo "🚀 Запуск всех сервисов..."
docker-compose up -d

# Проверка статуса сервисов
echo "🔍 Проверка статуса сервисов..."
sleep 5

echo ""
echo "✅ Trellis успешно запущен!"
echo ""
echo "🌐 Доступные сервисы:"
echo "   Frontend:     http://localhost:3000"
echo "   Backend API:  http://localhost:8000"
echo "   AI Agent:    http://localhost:8001"
echo "   Analytics:    http://localhost:8003"
echo ""
echo "📊 API документация:"
echo "   Swagger UI:  http://localhost:8000/docs"
echo "   ReDoc:       http://localhost:8000/redoc"
echo ""
echo "🔧 Полезные команды:"
echo "   Просмотр логов:     docker-compose logs -f"
echo "   Остановка сервисов: docker-compose down"
echo "   Перезапуск:         docker-compose restart"
echo ""
echo "📝 Следующие шаги:"
echo "   1. Откройте http://localhost:3000 в браузере"
echo "   2. Загрузите медицинский документ для тестирования"
echo "   3. Проверьте аналитику в разделе Dashboard"
echo ""
echo "🎉 Добро пожаловать в Trellis!"
