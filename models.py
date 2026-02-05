import sqlite3
from datetime import datetime

DB_NAME = "spider_platform.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    # 开启 WAL 模式提高并发性能
    conn.execute('PRAGMA journal_mode=WAL;')
    
    c = conn.cursor()
    # 原有表结构
    c.execute('''CREATE TABLE IF NOT EXISTS tasks
                 (id INTEGER PRIMARY KEY, name TEXT, url TEXT, prompt TEXT, 
                  interval_minutes INTEGER, status TEXT, created_at DATETIME)''')
    c.execute('''CREATE TABLE IF NOT EXISTS results
                 (id INTEGER PRIMARY KEY, task_id INTEGER, raw_data TEXT, 
                  ai_extracted_json TEXT, timestamp DATETIME)''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs
                 (id INTEGER PRIMARY KEY, level TEXT, message TEXT, timestamp DATETIME)''')
    
    # --- 新增：配置表 (修复排版前必须确保存储结构存在) ---
    c.execute('''CREATE TABLE IF NOT EXISTS config
                 (key TEXT PRIMARY KEY, value TEXT)''')
    
    # 插入默认配置
    defaults = {
        'ollama_api_url': 'http://100.103.181.108:11434/v1',
        'ollama_api_key': 'ollama',
        'ollama_model': 'gemma3:12b'
    }
    
    for key, val in defaults.items():
        c.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", (key, val))

    conn.commit()
    conn.close()

def log_message(level, message):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT INTO logs (level, message, timestamp) VALUES (?, ?, ?)", 
                  (level, message, datetime.now()))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Logging failed: {e}")

# --- 新增：配置读写辅助函数 ---
def get_setting(key, default=None):
    try:
        conn = sqlite3.connect(DB_NAME)
        row = conn.execute("SELECT value FROM config WHERE key = ?", (key,)).fetchone()
        conn.close()
        return row[0] if row else default
    except:
        return default

def set_setting(key, value):
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.execute("INSERT INTO config (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?", (key, value, value))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Set setting failed: {e}")