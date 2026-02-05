from flask import Flask, render_template, request, redirect, url_for, jsonify
# 确保这里引入了 get_setting, set_setting
from models import init_db, DB_NAME, get_setting, set_setting
from scheduler_service import start_scheduler, load_tasks_to_scheduler, scheduler, remove_task_from_scheduler
from crawler_engine import run_task_logic
import sqlite3
import psutil
import json
from datetime import datetime

app = Flask(__name__)

# 初始化数据库
init_db()
# 启动定时任务
start_scheduler()

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

# --- 页面路由 ---

@app.route('/')
def dashboard():
    """仪表盘"""
    conn = get_db_connection()
    task_count = conn.execute('SELECT COUNT(*) FROM tasks').fetchone()[0]
    result_count = conn.execute('SELECT COUNT(*) FROM results').fetchone()[0]
    last_run = conn.execute('SELECT timestamp FROM results ORDER BY timestamp DESC LIMIT 1').fetchone()
    last_run_time = last_run['timestamp'] if last_run else "无记录"
    
    recent_logs = conn.execute('SELECT * FROM logs ORDER BY timestamp DESC LIMIT 10').fetchall()
    conn.close()
    return render_template('dashboard.html', 
                           task_count=task_count, 
                           result_count=result_count, 
                           last_run_time=last_run_time,
                           recent_logs=recent_logs)

@app.route('/tasks')
def task_list():
    conn = get_db_connection()
    tasks = conn.execute('SELECT * FROM tasks ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('task_list.html', tasks=tasks)

@app.route('/create', methods=('GET', 'POST'))
def create_task():
    if request.method == 'POST':
        try:
            name = request.form['name']
            url = request.form['url']
            prompt = request.form['prompt']
            interval = int(request.form['interval'])
            
            conn = get_db_connection()
            conn.execute("INSERT INTO tasks (name, url, prompt, interval_minutes, status, created_at) VALUES (?, ?, ?, ?, 'active', ?)",
                         (name, url, prompt, interval, datetime.now()))
            conn.commit()
            conn.close()
            load_tasks_to_scheduler() 
            return redirect(url_for('task_list'))
        except Exception as e:
            return f"创建失败: {e}", 500
    return render_template('create_task.html')

@app.route('/task/<int:task_id>')
def task_detail(task_id):
    conn = get_db_connection()
    task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
    results = conn.execute('''
        SELECT id, timestamp, length(ai_extracted_json) as data_size 
        FROM results 
        WHERE task_id = ? 
        ORDER BY timestamp DESC 
        LIMIT 50
    ''', (task_id,)).fetchall()
    conn.close()
    return render_template('task_detail.html', task=task, results=results)

@app.route('/logs')
def system_logs():
    return render_template('system_logs.html')

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if request.method == 'POST':
        api_url = request.form.get('api_url')
        api_key = request.form.get('api_key')
        model_name = request.form.get('model_name')
        
        set_setting('ollama_api_url', api_url)
        set_setting('ollama_api_key', api_key)
        set_setting('ollama_model', model_name)
        
        return redirect(url_for('settings'))
    
    config = {
        'api_url': get_setting('ollama_api_url'),
        'api_key': get_setting('ollama_api_key'),
        'model_name': get_setting('ollama_model')
    }
    return render_template('settings.html', config=config)

# --- 功能接口 ---

@app.route('/run_now/<int:task_id>', methods=['POST'])
def run_now(task_id):
    conn = get_db_connection()
    task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
    conn.close()
    
    if task:
        scheduler.add_job(
            run_task_logic, 
            'date', 
            run_date=datetime.now(), 
            args=[task['id'], task['url'], task['prompt']],
            id=f"manual_{task['id']}_{datetime.now().timestamp()}" 
        )
        return jsonify({'status': 'success', 'message': '任务已发送至后台队列'})
    return jsonify({'status': 'error', 'message': '任务不存在'}), 404

@app.route('/task/delete/<int:task_id>', methods=['POST'])
def delete_task(task_id):
    try:
        conn = get_db_connection()
        conn.execute('DELETE FROM results WHERE task_id = ?', (task_id,))
        conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        conn.close()
        remove_task_from_scheduler(task_id)
        return jsonify({'status': 'success', 'message': '任务已删除'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/clear_logs', methods=['POST'])
def clear_logs():
    conn = get_db_connection()
    conn.execute('DELETE FROM logs')
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/api/resources')
def api_resources():
    return jsonify({
        'cpu': psutil.cpu_percent(),
        'ram': psutil.virtual_memory().percent
    })

@app.route('/api/logs')
def api_logs():
    conn = get_db_connection()
    logs = conn.execute('SELECT * FROM logs ORDER BY timestamp DESC LIMIT 200').fetchall()
    conn.close()
    return jsonify([dict(row) for row in logs])

@app.route('/api/result_detail/<int:result_id>')
def api_result_detail(result_id):
    conn = get_db_connection()
    row = conn.execute('SELECT raw_data, ai_extracted_json FROM results WHERE id = ?', (result_id,)).fetchone()
    conn.close()
    if row:
        return jsonify({
            'raw_data': row['raw_data'],
            'ai_extracted_json': row['ai_extracted_json']
        })
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/task_chart/<int:task_id>')
def api_task_chart(task_id):
    conn = get_db_connection()
    results = conn.execute('SELECT timestamp, ai_extracted_json FROM results WHERE task_id = ? ORDER BY timestamp ASC', (task_id,)).fetchall()
    conn.close()
    
    labels = []
    item_counts = []
    data_sizes = []

    for row in results:
        try:
            json_str = row['ai_extracted_json']
            if "```" in json_str: 
                json_str = json_str.split("```json")[-1].split("```")[0]
            
            data_sizes.append(round(len(json_str) / 1024, 2))
            data = json.loads(json_str)
            labels.append(row['timestamp'])
            
            if isinstance(data, list):
                item_counts.append(len(data))
            else:
                item_counts.append(1)
        except:
            labels.append(row['timestamp'])
            item_counts.append(0)
            data_sizes.append(0)
            
    return jsonify({
        'labels': labels, 
        'item_counts': item_counts,
        'data_sizes': data_sizes
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)