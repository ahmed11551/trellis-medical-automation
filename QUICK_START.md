# 🚀 Trellis - Быстрый запуск

## Предварительные требования

- Docker и Docker Compose
- Минимум 8GB RAM
- 20GB свободного места

## Установка и запуск

1. **Клонируйте репозиторий**
```bash
git clone <repository-url>
cd trellis
```

2. **Настройте переменные окружения**
```bash
cp env.example .env
# Отредактируйте .env и добавьте ваши API ключи
```

3. **Запустите систему**
```bash
chmod +x start.sh
./start.sh
```

## Доступные сервисы

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **AI Agent**: http://localhost:8001
- **Analytics**: http://localhost:8003
- **API Docs**: http://localhost:8000/docs

## Первые шаги

1. Откройте http://localhost:3000
2. Загрузите медицинский документ
3. Проверьте аналитику в Dashboard
4. Создайте предварительное разрешение

## Полезные команды

```bash
# Просмотр логов
docker-compose logs -f

# Остановка сервисов
docker-compose down

# Перезапуск
docker-compose restart

# Обновление образов
docker-compose pull
docker-compose up -d
```

## Устранение неполадок

### Проблема с базой данных
```bash
docker-compose restart postgres
```

### Проблема с ИИ-агентом
- Проверьте OPENAI_API_KEY в .env
- Убедитесь в наличии интернет-соединения

### Проблема с OCR
- Проверьте качество загружаемого изображения
- Убедитесь в правильности языковых настроек

## Поддержка

- Документация: [INSTALLATION.md](INSTALLATION.md)
- Issues: [GitHub Issues](https://github.com/trellis/issues)
- Email: support@trellis.com

---

**Trellis** - автоматизируем медицинские процессы с помощью ИИ 🏥✨
