from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.base import JobLookupError
from crawler_engine import run_task_logic
from models import DB_NAME
import sqlite3
from datetime import datetime

scheduler = BackgroundScheduler()

def load_tasks_to_scheduler():
    """每次启动或更新时，重新读取数据库任务并加入调度"""
    scheduler.remove_all_jobs()
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, url, prompt, interval_minutes, status FROM tasks WHERE status='active'")
    tasks = c.fetchall()
    conn.close()

    for task in tasks:
        t_id, url, prompt, interval, status = task
        # 添加定时任务
        scheduler.add_job(
            run_task_logic, 
            'interval', 
            minutes=interval, 
            args=[t_id, url, prompt], 
            id=str(t_id),
            replace_existing=True
        )

def start_scheduler():
    if not scheduler.running:
        scheduler.start()
        load_tasks_to_scheduler()

def remove_task_from_scheduler(task_id):
    """从调度器中移除指定任务"""
    try:
        scheduler.remove_job(str(task_id))
    except JobLookupError:
        # 如果任务本来就不在调度器里（比如已经停止或未启动），忽略错误
        pass