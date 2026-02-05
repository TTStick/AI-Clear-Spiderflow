import html2text
from playwright.sync_api import sync_playwright
from openai import OpenAI
import json
import time
from models import log_message, DB_NAME, get_setting # 引入 get_setting
import sqlite3
from datetime import datetime

# 注意：移除了全局 client = OpenAI(...) 

def get_ai_client():
    """动态获取配置并初始化客户端"""
    base_url = get_setting('ollama_api_url', 'http://localhost:11434/v1')
    api_key = get_setting('ollama_api_key', 'ollama')
    return OpenAI(base_url=base_url, api_key=api_key)

def fetch_content(url):
    """暴力爬取：渲染JS，获取HTML并转为Markdown"""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, timeout=60000)
            page.wait_for_timeout(3000) 
            content = page.content()
            browser.close()
            
            h = html2text.HTML2Text()
            h.ignore_links = False
            return h.handle(content)
    except Exception as e:
        log_message("ERROR", f"Scraping failed for {url}: {str(e)}")
        return None

def ai_extract(content, user_prompt):
    """模型清洗"""
    # 动态获取当前配置的模型
    model_name = get_setting('ollama_model', 'gemma3:12b')
    
    system_prompt = """
    你是一个数据提取专家。请从以下网页内容中提取用户感兴趣的信息。
    必须严格输出合法的 JSON 格式。如果找不到信息，返回空 JSON {}。
    不要输出任何多余的解释文字，只输出 JSON。
    """
    
    try:
        # 每次调用时初始化 Client
        client = get_ai_client()
        
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"网页内容:\n{content[:20000]} \n\n 用户需求: {user_prompt}"} 
            ],
            temperature=0.1
        )
        return response.choices[0].message.content
    except Exception as e:
        log_message("ERROR", f"AI Extraction failed ({model_name}): {str(e)}")
        return "{}"

def run_task_logic(task_id, url, prompt):
    log_message("INFO", f"Task {task_id} started: {url}")
    
    # 1. 爬取
    raw_md = fetch_content(url)
    if not raw_md:
        return

    # 2. AI 清洗
    extracted_json = ai_extract(raw_md, prompt)
    
    # 3. 存库
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO results (task_id, raw_data, ai_extracted_json, timestamp) VALUES (?, ?, ?, ?)",
              (task_id, raw_md, extracted_json, datetime.now()))
    conn.commit()
    conn.close()
    
    log_message("SUCCESS", f"Task {task_id} completed.")