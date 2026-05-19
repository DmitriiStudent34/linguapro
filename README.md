# ЛингваПро — Бюро переводов

Веб-сайт бюро переводов, разработанный в рамках производственной практики.
Стек: **Python / Flask + SQLite**, деплой на **Render.com**.

## Учётные записи

| Логин   | Пароль       | Роль    |
|---------|--------------|---------|
| admin   | Admin2026!   | admin   |
| editor  | Editor2026!  | editor  |
| client1 | Client2026!  | visitor |

## Запуск локально

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Сайт откроется на http://127.0.0.1:5000

## Деплой на Render.com

1. Создать репозиторий на GitHub/GitFlic и загрузить проект.
2. Зарегистрироваться на https://render.com.
3. «New → Web Service» → подключить репозиторий.
4. Render автоматически определит `render.yaml`.
5. Нажать **Deploy** — через 2–3 минуты сайт будет доступен по адресу
   вида `https://linguapro.onrender.com`.

## Структура проекта

```
bureau_translations/
├── app.py                  # Основной модуль Flask
├── requirements.txt        # Зависимости
├── render.yaml             # Конфигурация Render.com
├── instance/
│   └── bureau.db           # База данных SQLite (создаётся автоматически)
├── static/
│   ├── css/
│   │   ├── style.css       # Стандартный стиль
│   │   └── accessibility.css  # Стиль для слабовидящих
│   └── js/
│       └── main.js         # Переключатель стилей
└── templates/
    ├── base.html           # Базовый шаблон
    ├── index.html          # Главная страница
    ├── services.html       # Услуги
    ├── news.html           # Новости
    ├── article_detail.html # Полная статья
    ├── about.html          # О нас
    ├── contacts.html       # Контакты
    ├── search.html         # Поиск
    ├── sitemap.html        # Карта сайта
    ├── 404.html            # Страница ошибки 404
    ├── 403.html            # Страница ошибки 403
    ├── login.html          # Вход
    ├── register.html       # Регистрация
    └── admin/
        ├── panel.html      # Панель управления
        ├── articles.html   # Список статей
        ├── article_form.html
        ├── services.html   # Список услуг
        └── service_form.html
```
