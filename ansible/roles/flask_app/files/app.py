# ========================================
# ФАЙЛ: roles/flask_app/files/app.py
# (Новая версия с формой и записью в БД)
# ========================================
# Flask приложение с:
# - Веб-формой для ввода данных
# - Подключением к PostgreSQL
# - Записью IP и User-Agent
# - Встроенными Prometheus метриками (/metrics)
# - Health check endpoint (/health)
# ========================================

import os
import logging
from datetime import datetime
import psycopg2
import psycopg2.extras
from flask import Flask, request, jsonify, render_template_string, redirect, url_for
from prometheus_flask_exporter import PrometheusMetrics

# ========================================
# КОНФИГУРАЦИЯ
# ========================================

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Создаём Flask приложение
app = Flask(__name__)

# Добавляем Prometheus метрики
# Автоматически создаёт endpoint /metrics
metrics = PrometheusMetrics(app)

# Информация о приложении (доступна в метриках)
metrics.info('app_info', 'Flask Guestbook App', version='2.0.0')

# ========================================
# HTML ШАБЛОН (встроен в код)
# ========================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Гостевая книга</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; background-color: #f4f7f6; color: #333; }
        .container { max-width: 900px; margin: 20px auto; padding: 20px; background-color: #ffffff; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.05); }
        h1, h2 { color: #2c3e50; border-bottom: 2px solid #ecf0f1; padding-bottom: 10px; }
        form { display: grid; grid-template-columns: 1fr; gap: 15px; margin-bottom: 30px; }
        .form-group { display: flex; flex-direction: column; }
        label { margin-bottom: 5px; font-weight: 600; }
        input[type="text"], textarea {
            padding: 10px; border: 1px solid #bdc3c7; border-radius: 4px; font-size: 1rem;
            transition: border-color 0.2s;
        }
        input[type="text"]:focus, textarea:focus { border-color: #3498db; outline: none; }
        textarea { resize: vertical; min-height: 80px; }
        button {
            padding: 12px 20px; background-color: #3498db; color: white; border: none; border-radius: 4px;
            font-size: 1rem; font-weight: 600; cursor: pointer; transition: background-color 0.2s;
        }
        button:hover { background-color: #2980b9; }
        table { width: 100%; border-collapse: collapse; margin-top: 20px; }
        th, td { padding: 12px; border: 1px solid #ecf0f1; text-align: left; word-break: break-word; }
        th { background-color: #ecf0f1; font-weight: 600; }
        tr:nth-child(even) { background-color: #f9f9f9; }
        .metadata { font-size: 0.85em; color: #7f8c8d; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Демо-приложение "Гостевая книга"</h1>
        
        <h2>Оставить запись</h2>
        <form action="/" method="POST">
            <div class="form-group">
                <label for="field_name">Ваше имя:</label>
                <input type="text" id="field_name" name="field_name" required>
            </div>
            <div class="form-group">
                <label for="field_email">Email:</label>
                <input type="text" id="field_email" name="field_email">
            </div>
            <div class="form-group">
                <label for="field_subject">Тема:</label>
                <input type="text" id="field_subject" name="field_subject">
            </div>
            <div class="form-group">
                <label for="field_message">Сообщение (Text):</label>
                <textarea id="field_message" name="field_message"></textarea>
            </div>
            <div class="form-group">
                <label for="field_other">Доп. информация (Text):</label>
                <textarea id="field_other" name="field_other"></textarea>
            </div>
            <button type="submit">Отправить</button>
        </form>
        
        <h2>Все записи</h2>
        <table>
            <thead>
                <tr>
                    <th>Имя</th>
                    <th>Тема</th>
                    <th>Сообщение</th>
                    <th>Метаданные (IP, Дата)</th>
                </tr>
            </thead>
            <tbody>
                {% for entry in entries %}
                <tr>
                    <td>{{ entry.field_name }}</td>
                    <td>{{ entry.field_subject }}</td>
                    <td>{{ entry.field_message }}</td>
                    <td class="metadata">
                        <b>IP:</b> {{ entry.submitter_ip }}<br>
                        <b>Дата:</b> {{ entry.created_at.strftime('%Y-%m-%d %H:%M:%S') }}
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</body>
</html>
"""

# ========================================
# DATABASE CONNECTION
# ========================================

def get_db_connection():
    """
    Создаёт подключение к PostgreSQL.
    Параметры берутся из переменных окружения.
    """
    try:
        conn = psycopg2.connect(
            host=os.getenv('DATABASE_HOST', 'localhost'),
            port=os.getenv('DATABASE_PORT', '5432'),
            dbname=os.getenv('DATABASE_NAME', 'appdb'),
            user=os.getenv('DATABASE_USER', 'appuser'),
            password=os.getenv('DATABASE_PASSWORD', 'password')
        )
        return conn
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise


def init_database():
    """
    Инициализирует таблицы при первом запуске.
    Создаёт НОВУЮ таблицу 'submissions'.
    Старые таблицы 'users' и 'posts' оставлены для совместимости,
    на случай если они уже есть.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        # --- НОВАЯ ТАБЛИЦА ДЛЯ ГОСТЕВОЙ КНИГИ ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS submissions (
                id SERIAL PRIMARY KEY,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                field_name VARCHAR(255) NOT NULL,
                field_email VARCHAR(255),
                field_subject VARCHAR(255),
                field_message TEXT,
                field_other TEXT,
                submitter_ip VARCHAR(100),
                user_agent VARCHAR(500)
            )
        """)
        
        # --- Старые таблицы (на всякий случай) ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                title VARCHAR(200) NOT NULL,
                content TEXT,
                views INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()
        cur.close()
        conn.close()
        logger.info("Database tables initialized successfully (submissions table added/checked)")
        return True
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        return False


# ========================================
# ROUTES - API ENDPOINTS
# ========================================

@app.route('/', methods=['GET', 'POST'])
def index():
    """
    Главная страница:
    GET - Показывает форму и все предыдущие записи.
    POST - Принимает данные из формы и сохраняет в БД.
    """
    
    # --- ОБРАБОТКА POST ЗАПРОСА (Отправка формы) ---
    if request.method == 'POST':
        try:
            data = request.form
            
            # Сбор метаданных
            submitter_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
            user_agent = request.headers.get('User-Agent')
            
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO submissions (field_name, field_email, field_subject, field_message, field_other, submitter_ip, user_agent)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    data.get('field_name'), data.get('field_email'), data.get('field_subject'),
                    data.get('field_message'), data.get('field_other'),
                    submitter_ip, user_agent
                )
            )
            conn.commit()
            cur.close()
            conn.close()
            
            logger.info(f"New submission from {submitter_ip} (Name: {data.get('field_name')})")
            
            # Перенаправляем обратно на главную, чтобы очистить форму
            return redirect(url_for('index'))
            
        except Exception as e:
            logger.error(f"Failed to insert submission: {e}")
            return jsonify({'error': str(e)}), 500

    # --- ОБРАБОТКА GET ЗАПРОСА (Отображение страницы) ---
    try:
        conn = get_db_connection()
        # RealDictCursor позволяет обращаться к колонкам по имени
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Получаем все записи, сортируем по дате (сначала новые)
        cur.execute("SELECT * FROM submissions ORDER BY created_at DESC")
        entries = cur.fetchall()
        
        cur.close()
        conn.close()
        
        # Отправляем HTML-шаблон, передавая в него список записей
        return render_template_string(HTML_TEMPLATE, entries=entries)
        
    except Exception as e:
        logger.error(f"Failed to fetch submissions: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/health')
def health_check():
    """
    Health check endpoint. (НЕ УДАЛЯТЬ!)
    Проверяет подключение к базе данных.
    Используется Docker healthcheck.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        conn.close()
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({
            'status': 'unhealthy',
            'database': 'disconnected',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500

# ========================================
# STARTUP
# ========================================

if __name__ == '__main__':
    logger.info("Starting Flask application (Guestbook v2.0)...")
    
    # Инициализируем базу данных (создаём таблицу, если нет)
    init_database()
    
    # Запускаем сервер
    app.run(
        host='0.0.0.0',  # Слушаем на всех интерфейсах
        port=5000,       # Порт
        debug=False      # Отключить debug в продакшене
    )