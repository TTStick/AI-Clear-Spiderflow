# AI-Clear-Spiderflow

一个基于 AI 的可视化自动化爬虫平台，能够定时抓取网页并通过大模型智能提取数据。使用OllamaAPI,可自定义模型

![image-20260205080323318](./readme.assets/image-20260205080323318.png)

![image-20260205085620292](./readme.assets/image-20260205085620292.png)

![image-20260205085641960](./readme.assets/image-20260205085641960.png)

## 如何运行

1.安装依赖

```
pip install flask playwright openai html2text apscheduler psutil && playwright install
```

2.运行app.py

```
在目录下 python app.py
```

3.**启动成功**,平台默认在5000端口. 如果需要修改,在app.py的app.run函数中

```
app.run(debug=True, port=5000)
```

## 项目结构

```
Project Root/
│
├── templates/                  # [视图层] 前端 HTML 模板 (Jinja2)
│   ├── base.html               # 基础布局模板 (定义导航栏、页脚、通用 CSS/JS)
│   ├── dashboard.html          # 仪表盘主页 (展示 CPU/内存监控、整体统计)
│   ├── task_list.html          # 任务列表页 (卡片式展示、管理运行中的任务)
│   ├── create_task.html        # 新建任务页 (表单输入 URL、Prompt、频率)
│   ├── task_detail.html        # 任务详情页 (展示历史抓取记录、JSON 代码高亮预览)
│   ├── settings.html           # 系统设置页 (配置 LLM API 地址、Key、模型名称)
│   └── system_logs.html        # 系统日志页 (实时查看后台运行日志)
│
├── app.py                      # [控制层] Flask 应用入口
│                                - 定义 Web 路由与 API 接口
│                                - 启动应用时初始化数据库与调度器
│
├── crawler_engine.py           # [业务层] 核心爬虫与 AI 引擎
│                                - fetch_content: 调用 Playwright 获取动态网页源码
│                                - ai_extract: 调用 LLM (Ollama/OpenAI) 进行数据清洗
│                                - run_task_logic: 执行“爬取 -> 清洗 -> 入库”完整流程
│
├── models.py                   # [数据层] 数据库模型
│                                - 定义表结构 (Tasks, Results, Logs, Config)
│                                - 封装 SQLite 连接与配置读写 (get/set_setting)
│
├── scheduler_service.py        # [服务层] 定时任务调度
│                                - 基于 APScheduler 管理后台任务
│                                - 负责任务的加载、动态添加与移除
│
└── readme.md                   # 项目说明文档
```

