# 花卷智批 - AI 智能作业批改系统

> 基于 **RAG + LangGraph** 多智能体协同的智能作业批改与教学辅助平台
> 涵盖教师端、学生端 12 个功能页面、18 个 AI Agent、完整 LangGraph 批改流水线、可插拔 LLM 后端与本地 FAISS 知识库。

## 目录

- [项目简介](#项目简介)
- [功能特点](#功能特点)
- [技术架构](#技术架构)
- [项目结构](#项目结构)
- [安装步骤](#安装步骤)
- [配置说明](#配置说明)
- [启动服务](#启动服务)
- [演示账号](#演示账号)
- [API 接口一览](#api-接口一览)
- [多智能体（Agent）体系](#多智能体agent体系)
- [LangGraph 批改工作流](#langgraph-批改工作流)
- [RAG 知识库](#rag-知识库)
- [技术栈](#技术栈)
- [使用场景](#使用场景)
- [注意事项](#注意事项)
- [许可证](#许可证)

---

## 项目简介

**花卷智批** 是一个面向 K12 / 高校教师的智能作业批改与教学辅助系统。系统采用 **Supervisor（中央调度）+ 18 个专项 Agent** 的多智能体架构，底层使用 **LangGraph** 编排批改流水线，通过 **RAG（FAISS + 嵌入模型）** 检索学科知识库，最终由 LLM 完成高质量、可解释的自动批改、错题分析、学习画像、个性化辅导和题目生成等任务。

前端采用经典多页面 Web 应用（HTML5 / CSS3 / 原生 JavaScript + Glassmorphism 毛玻璃视觉风格），覆盖教师端 5 个功能页 + 学生端 7 个功能页 + 3 个通用页面；后端使用 **FastAPI** 提供 130+ REST 接口，支持 JWT 鉴权、JWT 任务队列、文件上传下载、AI 智能问答等能力。

---

## 功能特点

### 教师端

| 页面 | 路径 | 主要能力 |
| ---- | ---- | -------- |
| 仪表盘 | `teacher_dashboard` | 实时教学数据概览、待批改统计、批改趋势 |
| 作业管理 | `teacher_homework` | 创建 / 编辑 / 删除作业、设置截止日期 / 满分 / 班级 |
| 批改中心 | `teacher_grading` | AI 自动批改、人工复核、上传标准答案、批量批改、抄袭检测 |
| 数据分析 | `teacher_analysis` | 成绩分布、知识点掌握、错题分析、班级学情预警 |
| 知识库 | `teacher_knowledge` | 学科知识点管理、标准答案管理、文档向量化、知识检索 |

### 学生端

| 页面 | 路径 | 主要能力 |
| ---- | ---- | -------- |
| 学习概览 | `student_overview` | 作业统计、最近成绩、待办提醒 |
| 我的作业 | `student_homework` | 在线作答、文档/图片上传、下载题目、文件提交 |
| 批改结果 | `student_result` | 作业得分、逐题分析、AI 反馈、标准答案 |
| 学习分析 | `student_analysis` | 成绩趋势、知识点掌握雷达图、薄弱环节诊断 |
| 错题本 | `student_wrongbook` | 按错误原因/知识点分类、错题再练、导出错题集 |
| 知识库 | `student_knowledge` | 浏览课件、教材资料、参考书目 |
| 收藏 | `student_collections` | 收藏薄弱知识点、AI 智能问答 |

### 通用页面

- `index.html` - 系统入口
- `ai_chat` - AI 智能问答
- `ai_analysis` - AI 综合分析
- `dashboard` - 角色感知仪表盘
- `upload` - 文件上传
- `about` - 关于页

### AI 与多智能体能力

- **18 个 AI Agent**：覆盖解析 / OCR / 检索 / 批改 / 校验 / 报告 / 分析 / 推荐 / 调度 + 向量化 / 出题 / 辅导 / 自动批改 / 抄袭检测 / 学生画像 / 预警 / 错题再练 / 难度评估
- **LangGraph 工作流**：ingest → parse → retrieve → evaluate → plagiarism → analyze → recommend → validate → early_warning → student_profile → retry_plan → question_gen → tutor_advice → generate
- **完整批改流程**：解析 → 检索 → 评分 → 抄袭检测 → 错误分析 → 推荐 → 校验 → 预警 → 画像 → 错题再练 → 智能出题 → 辅导 → 报告生成
- **RAG 检索增强**：基于本地 FAISS 知识库 + 学科语料
- **可插拔 LLM 后端**：支持 vLLM（学院内网本地部署）与 Qwen 阿里云百炼两种模式，可逐 Agent 切换模型
- **PaddleOCR-VL-1.6**：真实云端 OCR 引擎，支持图片 / PDF / Word 识别
- **多种 AI 工具**：智能出题、错题再练、自适应测试、抄袭检测、学习预警、个性化辅导、学习画像、难度评估加权评分

---

## 技术架构

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          前端层（多页面 Web 应用）                       │
│  ┌──────────────────────────────┐    ┌──────────────────────────────┐    │
│  │   教师端（static/teacher/）    │    │   学生端（static/student/）   │    │
│  │  dashboard / homework /       │    │  overview / homework / result│   │
│  │  grading / knowledge /        │    │  analysis / knowledge /      │   │
│  │  analysis                    │    │  wrongbook / collections     │   │
│  └──────────────────────────────┘    └──────────────────────────────┘    │
│   HTML5 + CSS3 + 原生 JS + Glassmorphism（毛玻璃）+ responsive.css       │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │ REST API（FastAPI，130+ 接口）
┌─────────────────────────────────▼────────────────────────────────────────┐
│                         API 网关层（FastAPI）                            │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌─────────────────────┐    │
│  │ 用户认证   │ │ 作业管理   │ │ 批改中心   │ │ 智能体 API          │    │
│  │ /api/login │ │ /api/hw    │ │ /api/grade │ │ /api/agent          │    │
│  ├────────────┤ ├────────────┤ ├────────────┤ ├─────────────────────┤    │
│  │ 学生端 API │ │ 教师端 API │ │ RAG 检索   │ │ 文件解析 / 下载     │    │
│  │/api/student│ │/api/teacher│ │/api/rag    │ │/api/parse, /api/dl  │    │
│  ├────────────┤ ├────────────┤ ├────────────┤ ├─────────────────────┤    │
│  │ 任务队列   │ │ 数据分析   │ │ 知识库互通 │ │ 千问大模型代理      │    │
│  │/api/task   │ │/api/analys │ │ 收藏/标准  │ │/api/llm            │    │
│  └────────────┘ └────────────┘ └────────────┘ └─────────────────────┘    │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                          路由层（routes/）                              │
│   grading / agent / health / file_parser / student_list                  │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                       工作流层（workflow/）                              │
│      LangGraph 批改工作流（grading_workflow.py）                          │
│      14 个节点 + Supervisor 中央调度                                      │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                     多智能体层（agents/ 18 个 Agent）                     │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  核心 9 个：OCR / Parser / Retrieval / Grading / Validation /    │   │
│  │  Output / Analysis / Recommendation / Supervisor                │   │
│  ├──────────────────────────────────────────────────────────────────┤   │
│  │  扩展 9 个：Vectorization / QuestionGeneration / AutoGrading /  │   │
│  │  Tutor / Plagiarism / StudentProfile / EarlyWarning /            │   │
│  │  Retry / Difficulty                                              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                          工具层（utils/）                                │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐    │
│  │ LLMClient    │ │ RAGRetriever │ │ PaddleOCR-VL │ │ DataStore    │    │
│  │ 单例 LLM     │ │ FAISS 检索   │ │ 云端 OCR     │ │ JSON+MySQL   │    │
│  ├──────────────┤ ├──────────────┤ ├──────────────┤ ├──────────────┤    │
│  │ TaskQueue    │ │ Paths        │ │ 路径工具     │ │ 异步任务管理 │    │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘    │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                          LLM / OCR / Embedding 后端                       │
│  ┌────────────────┐  ┌────────────────┐  ┌──────────────────────┐         │
│  │  vLLM 本地部署 │  │  Qwen 云服务   │  │ SiliconFlow Embedding │         │
│  │  Qwen3-8B 等   │  │  qwen3.7-max等 │  │  BAAI/bge-large-zh   │         │
│  └────────────────┘  └────────────────┘  └──────────────────────┘         │
│                       PaddleOCR-VL-1.6（OCR 云端 API）                    │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────────────────┐
│                          数据存储层                                       │
│  ┌────────────────┐  ┌────────────────┐  ┌──────────────────────┐         │
│  │ JSON 文件存储  │  │ MySQL（可选）  │  │ science_datebase/    │         │
│  │ 11 个数据文件  │  │ PyMySQL 支持   │  │ 学科知识库 + FAISS   │         │
│  └────────────────┘  └────────────────┘  └──────────────────────┘         │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 项目结构

```
huajuan_homework v5.42/
├── main.py                         # FastAPI 主入口（注册路由、中间件、JWT 鉴权、API 接口）
├── requirements.txt                # 项目依赖
├── .env                            # 环境变量配置（LLM、OCR、Embedding、MySQL）
├── README.md                       # 项目说明
├── PRD_花卷智批系统.md              # 详细产品需求文档
├── studentlist.txt                 # 班级-学生名单（CSV 格式）
│
├── agents/                         # 18 个 AI 智能体
│   ├── __init__.py                 # 统一导出
│   ├── supervisor.py               # 流程调度 Agent（中央路由器）
│   ├── ocr_agent.py                # PaddleOCR-VL 文本识别
│   ├── parser_agent.py             # 作业解析（题目结构化）
│   ├── retrieval_agent.py          # 知识检索（RAG）
│   ├── grading_agent.py            # 作业批改
│   ├── validation_agent.py         # 批改校验
│   ├── output_agent.py             # 报告输出
│   ├── analysis_agent.py           # 错误分析
│   ├── recommendation_agent.py     # 学习推荐
│   ├── vectorization_agent.py      # 文档向量化
│   ├── question_generation_agent.py# 智能出题
│   ├── auto_grading_agent.py       # 自动批改（批量）
│   ├── tutor_agent.py              # 智能辅导
│   ├── plagiarism_agent.py         # 抄袭检测
│   ├── student_profile_agent.py    # 学生画像
│   ├── early_warning_agent.py      # 学习预警
│   ├── retry_agent.py              # 错题再练
│   ├── difficulty_agent.py         # 难度评估
│   └── test_part/                  # 工作流测试 / 图表
│
├── routes/                         # FastAPI 路由模块
│   ├── __init__.py
│   ├── grading.py                  # /api/grading 批改相关
│   ├── agent.py                    # /api/agent AI 对话
│   ├── health.py                   # /api/health 健康检查
│   ├── file_parser.py              # /api/parse 文件解析
│   └── student_list.py             # /api/students 班级学生
│
├── workflow/                       # LangGraph 工作流
│   └── grading_workflow.py         # 批改流水线（14 节点）
│
├── utils/                          # 工具模块
│   ├── llm_client.py               # LLM 客户端（vLLM / Qwen 切换）
│   ├── rag_utils.py                # RAG 检索（FAISS + SiliconFlow Embedding）
│   ├── ocr_client.py               # PaddleOCR-VL API 客户端
│   ├── data_store.py               # 数据存储（JSON + MySQL）
│   ├── task_queue.py               # 异步任务队列
│   └── paths.py                    # 路径工具（基于项目根的绝对路径）
│
├── data/                           # 业务数据（JSON 文件）
│   ├── users.json                  # 用户数据
│   ├── courses.json                # 课程数据
│   ├── homework.json               # 作业数据
│   ├── submissions.json            # 提交数据
│   ├── grading_records.json        # 批改记录
│   ├── standards.json              # 标准答案
│   ├── knowledge.json              # 知识点
│   ├── knowledge_docs.json         # 知识库文档
│   ├── wrong_book.json             # 错题本
│   ├── collections.json            # 收藏
│   ├── settings.json               # 用户偏好
│   ├── knowledge_uploads/          # 上传的知识文档
│   ├── standards/                  # 标准答案文件
│   └── submissions/                # 学生提交文件
│
├── science_datebase/               # RAG 学科知识库
│   ├── 学科基础数据/                # 课程大纲、PPT、案例、理论模型
│   ├── 应用支撑数据/                # 实践项目、SSRN 论文、技术手册
│   ├── 行业动态数据/                # 政策、市场、行业协会报告
│   ├── documents.json              # 知识库索引
│   └── faiss_index.index           # FAISS 向量索引
│
├── scripts/                        # 辅助脚本
│   ├── init_db.py                  # 初始化数据库
│   ├── gen_test_data.py            # 生成测试数据
│   ├── check_users.py              # 用户检查
│   ├── fix_grading.py              # 修复批改
│   ├── test_mysql.py               # 测试 MySQL
│   ├── inject_responsive.py        # 注入响应式 CSS
│   ├── prd_to_docx.py              # PRD 转 Word
│   └── check_real.ps1              # PowerShell 检查脚本
│
├── static/                         # 前端静态资源
│   ├── index.html                  # 系统入口
│   ├── assets/                     # 图标、图片
│   ├── css/responsive.css          # 响应式样式
│   ├── js/interaction-enhance.js   # 交互增强脚本
│   ├── teacher/                    # 教师端 5 个页面
│   │   ├── dashboard.html
│   │   ├── homework.html
│   │   ├── grading.html
│   │   ├── knowledge.html
│   │   └── analysis.html
│   └── student/                    # 学生端 7 个页面
│       ├── overview.html
│       ├── homework.html
│       ├── result.html
│       ├── analysis.html
│       ├── knowledge.html
│       ├── wrongbook.html
│       └── collections.html
│
├── uploads/                        # 用户上传的临时文件
├── __pycache__/                    # Python 缓存
└── .codebuddy/                     # Codebuddy IDE 配置
```

---

## 安装步骤

```bash
# 进入项目目录
cd "d:\github_project\huajuan_homework v5.42"

# 创建虚拟环境（推荐）
python -m venv venv
# Windows 激活
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

> 说明：项目可在 Python 3.11 / 3.13 下运行。`PyMySQL` 与 `mysql-connector` 用于可选的 MySQL 支持，未配置 MySQL 时自动回退到 JSON 文件存储。

---

## 配置说明

在项目根目录创建 `.env` 文件（项目已提供默认模板），关键配置项如下：

```env
# ===== 服务端口 =====
PORT=3000

# ===== LLM 后端切换 =====
# LLM_BACKEND=vllm        # 学院内网 vLLM 本地部署
# LLM_BACKEND=cloud       # 外网 Qwen 云服务（默认 / 留空）
LLM_PROVIDER=qwen

# ===== Qwen 阿里云百炼 API =====
QWEN_API_KEY=your-key
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_DEFAULT_MODEL=qwen3.7-max

# ===== vLLM（学院内网） =====
VLLM_BASE_URL=http://127.0.0.1:9002/v1
VLLM_MODEL_NAME=Qwen3-8B

# ===== 各 Agent 模型（可单独配置；留空 = 使用 LLM_DEFAULT_MODEL） =====
PARSER_MODEL=qwen3.7-max
GRADING_MODEL=qwen3.7-max
AUTO_GRADING_MODEL=qwen3.7-max
RETRIEVAL_MODEL=qwen3.7-max
VALIDATION_MODEL=qwen3.7-max
OUTPUT_MODEL=qwen3.7-max
ANALYSIS_MODEL=qwen3.7-max
TUTOR_MODEL=qwen3.7-max
RECOMMENDATION_MODEL=qwen3.7-max
EARLY_WARNING_MODEL=qwen3.7-max
PLAGIARISM_MODEL=qwen3.7-max
STUDENT_PROFILE_MODEL=qwen3.7-max
QUESTION_GEN_MODEL=qwen3.7-max
RETRY_MODEL=qwen3.7-max
DIFFICULTY_MODEL=qwen3.7-max
VECTORIZATION_MODEL=qwen3.7-max
SUPERVISOR_MODEL=qwen3.7-max

# ===== SiliconFlow Embedding（RAG 向量） =====
SILICONFLOW_API_KEY=your-key
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5

# ===== PaddleOCR-VL（OCR 云端 API） =====
PADDLEOCR_TOKEN=your-token

# ===== MySQL 数据库（可选，未配置时使用 JSON 文件） =====
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=123456
MYSQL_DATABASE=huajuan_zhipi
```

> **Mock 模式**：不配置 `QWEN_API_KEY` 也不会影响系统启动，所有 LLM 调用会进入 Mock 模式，输出固定结构化数据，便于开发联调。

---

## 启动服务

```bash
# 开发模式（直接运行）
python main.py

# 或使用 uvicorn
uvicorn main:app --host 0.0.0.0 --port 3000 --reload
```

启动后访问：

- 首页：<http://localhost:3000>
- API 文档（Swagger）：<http://localhost:3000/docs>
- 健康检查：<http://localhost:3000/api/health/>
- 教师端首页：<http://localhost:3000/teacher_dashboard>
- 学生端首页：<http://localhost:3000/student_overview>

请求日志：`server_out.log` / `server_err.log`（结构化格式：时间 | 级别 | 模块 | 消息）。

---

## 演示账号

| 角色 | 用户名 | 密码 |
| ---- | ------ | ---- |
| 教师 | teacher  | 123456 |
| 教师 | teacher2 | 123456 |
| 学生 | student  | 123456 |
| 学生 | student2 | 123456 |
| 学生 | student3 | 123456 |

班级学生信息可编辑 `studentlist.txt`（格式：`班级,学生姓名`），通过 `/api/students/classes` 与 `/api/studentlist` 读取。

---

## API 接口一览

> 系统共提供 **130+ REST 接口**，分模块摘要如下。

### 1. 用户认证 / 设置

| 方法 | 路径 | 描述 |
| ---- | ---- | ---- |
| POST | `/api/login` | 用户登录（JWT） |
| POST | `/api/auth/login` | 用户登录（备用） |
| POST | `/api/auth/register` | 用户注册 |
| GET  | `/api/user/me` | 获取当前用户信息 |
| GET  | `/api/settings` | 获取用户偏好 |
| PUT  | `/api/settings` | 更新用户偏好 |

### 2. 作业 / 课程 / 提交

| 方法 | 路径 | 描述 |
| ---- | ---- | ---- |
| GET    | `/api/courses` | 课程列表 |
| GET    | `/api/homeworks` | 作业列表（角色感知） |
| GET    | `/api/homeworks/{id}` | 作业详情 |
| POST   | `/api/homeworks` | 创建作业 |
| POST   | `/api/homeworks/upload-file` | 上传作业文件 |
| POST   | `/api/homeworks/{id}/parse-questions` | 解析题目 |
| GET    | `/api/homeworks/{id}/download-file` | 下载作业文件 |
| PUT    | `/api/homeworks/{id}` | 更新作业 |
| DELETE | `/api/homeworks/{id}` | 删除作业 |
| POST   | `/api/submissions` | 创建提交 |
| GET    | `/api/submissions` | 提交列表 |
| GET    | `/api/submissions/{id}` | 提交详情 |
| GET    | `/api/homework/result/{id}` | 作业结果 |
| POST   | `/api/grade` | 提交批改（AI 或人工） |

### 3. 学生端 API

| 方法 | 路径 | 描述 |
| ---- | ---- | ---- |
| GET  | `/api/student/dashboard` | 学生仪表盘 |
| GET  | `/api/student/assignments` | 作业列表 |
| GET  | `/api/student/assignments/{id}` | 作业详情 |
| POST | `/api/student/submit` | 提交作业 |
| GET  | `/api/student/submissions` | 提交列表 |
| GET  | `/api/student/submissions/{id}` | 提交详情 |
| GET  | `/api/student/wrong-questions` | 错题列表 |
| GET  | `/api/student/wrong-questions/stats` | 错题统计 |
| POST | `/api/student/wrong-questions/{id}/resolve` | 标记错题已解决 |
| DELETE | `/api/student/wrong-questions/{id}` | 删除错题 |
| GET  | `/api/student/knowledge` | 知识库 |
| GET  | `/api/student/knowledge/stats` | 知识库统计 |
| GET  | `/api/student/knowledge-favorites` | 收藏列表 |
| DELETE | `/api/student/knowledge-favorites/{id}` | 取消收藏 |
| GET  | `/api/student/analysis/score-trend` | 成绩趋势 |
| GET  | `/api/student/analysis/knowledge-mastery` | 知识点掌握 |
| GET  | `/api/student/analysis/weak-points` | 薄弱点 |
| POST | `/api/student/ai-chat` | AI 智能问答（带上下文） |
| POST | `/api/student/generate-questions` | 生成练习题 |
| GET  | `/api/student/generate/{format}/{filename}` | 下载生成题目 |
| POST | `/api/student/submit-file` | 文件提交 |
| POST | `/api/student/submit-file-agent` | 文件提交（Agent 解析） |
| POST | `/api/student/submit-image` | 图片提交（OCR） |
| GET  | `/api/student/class-homeworks` | 班级作业 |

### 4. 教师端 API

| 方法 | 路径 | 描述 |
| ---- | ---- | ---- |
| GET  | `/api/teacher/dashboard` | 教师仪表盘 |
| GET  | `/api/teacher/assignments` | 作业列表 |
| GET  | `/api/teacher/submissions` | 待批改列表 |
| GET  | `/api/teacher/knowledge` | 知识库 |
| POST | `/api/teacher/knowledge` | 上传知识文档 |
| POST | `/api/teacher/knowledge/{id}/vectorize` | 知识文档向量化 |
| DELETE | `/api/teacher/knowledge/{id}` | 删除知识文档 |
| GET  | `/api/teacher/analysis/score-distribution` | 成绩分布 |
| GET  | `/api/teacher/analysis/knowledge-mastery` | 知识点掌握 |
| GET  | `/api/teacher/analysis/error-analysis` | 错误分析 |
| POST | `/api/teacher/submissions/{id}/grade` | 批改单份作业 |

### 5. 智能体 API（核心亮点）

| 类别 | 方法 | 路径 | 描述 |
| ---- | ---- | ---- | ---- |
| 向量化 | POST | `/api/teacher/knowledge/{id}/vectorize-real` | 真实向量化 |
| 向量化 | GET  | `/api/teacher/vectorization-stats` | 向量化统计 |
| 向量化 | GET  | `/api/teacher/vectorization-progress/{id}` | 向量化进度 |
| 自动批改 | POST | `/api/teacher/batch-grade/{id}` | 批量 AI 批改 |
| 自动批改 | GET  | `/api/teacher/batch-grade/{id}/preview` | 批改预览 |
| 抄袭检测 | GET  | `/api/teacher/plagiarism-check/{id}` | 单作业抄袭 |
| 抄袭检测 | GET  | `/api/teacher/plagiarism-check-all` | 全量抄袭 |
| 学习预警 | GET  | `/api/teacher/early-warning/class/{name}` | 班级预警 |
| 学习预警 | GET  | `/api/teacher/early-warning/student/{id}` | 学生预警 |
| 智能辅导 | POST | `/api/student/tutor-chat` | 智能辅导对话 |
| 智能出题 | POST | `/api/student/generate-questions-ai` | AI 出题 |
| 智能出题 | POST | `/api/student/generate-personalized-questions` | 个性化出题 |
| 错题再练 | GET  | `/api/student/retry-plan` | 再练计划 |
| 错题再练 | POST | `/api/student/retry-similar` | 同类错题 |
| 错题再练 | POST | `/api/student/check-answer` | 错题自检 |
| 错题再练 | GET  | `/api/student/retry-stats` | 再练统计 |
| 错题再练 | POST | `/api/student/adaptive-test` | 自适应测试 |
| 学生画像 | GET  | `/api/student/profile` | 学生画像 |
| 学生画像 | GET  | `/api/student/learning-advice` | 学习建议 |
| 学生画像 | GET  | `/api/teacher/profiles/class/{name}` | 班级画像 |
| 难度评估 | POST | `/api/grading/difficulty-assessment` | 难度评估 |
| 难度评估 | POST | `/api/grading/weighted-score` | 加权评分 |
| 学习预警 | GET  | `/api/student/early-warning` | 学生端预警 |
| 千问大模型 | POST | `/api/llm/generate-question` | 千问出题代理 |
| 千问大模型 | POST | `/api/llm/evaluate-answer` | 千问评分代理 |
| 千问大模型 | POST | `/api/llm/review-answer` | 千问复核代理 |

### 6. 通用 / 互通 / 导出

| 方法 | 路径 | 描述 |
| ---- | ---- | ---- |
| POST | `/api/auth/login` | 用户认证 |
| GET  | `/api/dashboard` | 仪表盘（角色感知） |
| GET  | `/api/poll/counts` | 轻量轮询 |
| GET  | `/api/task/{id}` | 任务进度 |
| POST | `/api/task` | 提交任务 |
| GET  | `/api/analysis/grades` | 成绩分析 |
| GET  | `/api/analysis/knowledge` | 知识点分析 |
| GET  | `/api/analysis/errors` | 错误分析 |
| GET  | `/api/analysis/trend` | 趋势分析 |
| GET  | `/api/analysis/suggestion` | 教学建议 |
| GET  | `/api/knowledge_points` | 知识点 |
| DELETE | `/api/knowledge_points/{id}` | 删除知识点 |
| PUT  | `/api/student/wrong-book/{id}/status` | 错题本状态 |
| POST | `/api/student/collections` | 添加收藏 |
| PUT  | `/api/student/collections/{id}/status` | 收藏状态 |
| POST | `/api/student/collections/{id}/view` | 记录浏览 |
| GET  | `/api/student/knowledge-docs` | 知识文档 |
| GET  | `/api/student/homework/{id}/standard` | 标准答案 |
| POST | `/api/teacher/standard-answer/upload` | 上传标准答案 |
| POST | `/api/teacher/standard-answer/upload-and-grade` | 上传并批改 |
| GET  | `/api/export/grades` | 导出成绩 |
| GET  | `/api/export/wrong-book` | 导出错题 |
| GET  | `/api/teacher/warning-summary` | 预警汇总 |
| GET  | `/api/rag/categories` | RAG 分类 |
| GET  | `/api/rag/knowledge-list` | RAG 知识列表 |
| GET  | `/api/rag/knowledge-detail/{id}` | RAG 知识详情 |
| POST | `/api/rag/search` | RAG 检索 |
| POST | `/api/rag/knowledge` | 上传 RAG 知识 |
| GET  | `/api/rag/knowledge/stats` | RAG 统计 |
| GET  | `/api/download/knowledge/{id}` | 下载知识文档 |
| GET  | `/api/download/standard/{id}` | 下载标准答案 |
| GET  | `/api/health/` | 健康检查 |

### 7. 前端页面路由

| 路径 | 描述 |
| ---- | ---- |
| `/` | 系统首页（index.html） |
| `/teacher_dashboard` `/teacher_homework` `/teacher_grading` `/teacher_knowledge` `/teacher_analysis` | 教师端 5 页面 |
| `/student_overview` `/student_homework` `/student_result` `/student_analysis` `/student_knowledge` `/student_wrongbook` `/student_collections` | 学生端 7 页面 |
| `/ai_chat` `/ai_analysis` `/about` `/dashboard` `/upload` | 通用页面 |

---

## 多智能体（Agent）体系

系统共 **18 个 AI Agent**，由 `agents/supervisor.py` 统一注册和调度：

### 核心 9 个（批改流水线）

| Agent | 模块 | 职责 |
| ----- | ---- | ---- |
| `OCRAgent` | `agents/ocr_agent.py` | 调用 PaddleOCR-VL-1.6，从图片 / PDF / Word 提取文本 |
| `ParserAgent` | `agents/parser_agent.py` | 将作业文本解析为结构化题目（学科、题型、分值、答案） |
| `RetrievalAgent` | `agents/retrieval_agent.py` | RAG 检索学科知识，生成讲解与评分标准 |
| `GradingAgent` | `agents/grading_agent.py` | 逐题评分，生成评语、错误点与改进建议 |
| `ValidationAgent` | `agents/validation_agent.py` | 校验批改的准确性 / 完整性 / 一致性 |
| `OutputAgent` | `agents/output_agent.py` | 生成结构化报告（薄弱点 / 易错点 / 改进计划） |
| `AnalysisAgent` | `agents/analysis_agent.py` | 错误类型分析（概念混淆、计算失误、逻辑断层等） |
| `RecommendationAgent` | `agents/recommendation_agent.py` | 基于 RAG 推荐个性化学习资源 |
| `SupervisorAgent` | `agents/supervisor.py` | 中央调度器：意图识别 → 路由 → 参数装配 → 执行 |

### 扩展 9 个（专项能力）

| Agent | 模块 | 职责 |
| ----- | ---- | ---- |
| `VectorizationAgent` | `agents/vectorization_agent.py` | 解析 PDF/DOCX/TXT 并构建 FAISS 索引（P0） |
| `QuestionGenerationAgent` | `agents/question_generation_agent.py` | 基于 RAG + 错题生成个性化练习题（P0） |
| `AutoGradingAgent` | `agents/auto_grading_agent.py` | 批量自动批改（P1） |
| `TutorAgent` | `agents/tutor_agent.py` | 上下文感知的个性化 AI 辅导（P1） |
| `PlagiarismAgent` | `agents/plagiarism_agent.py` | 作业间文本相似度检测（P2） |
| `StudentProfileAgent` | `agents/student_profile_agent.py` | 构建多维学习画像（P2） |
| `EarlyWarningAgent` | `agents/early_warning_agent.py` | 学业风险监测与预警（P2） |
| `RetryAgent` | `agents/retry_agent.py` | 错题再练 + 自适应测试（P2） |
| `DifficultyAgent` | `agents/difficulty_agent.py` | 题目难度评估 + 加权评分（P3） |

每个 Agent 都是独立的 `class`，由 `LLMClient` 单例统一调度，**支持 vLLM 本地 / Qwen 云服务切换**，可逐 Agent 指定模型。

---

## LangGraph 批改工作流

`workflow/grading_workflow.py` 编排的批改流水线（14 节点 + Supervisor 路由）：

```
┌────────┐
│ Start  │
└───┬────┘
    ▼
┌────────┐   ┌────────┐   ┌──────────┐   ┌──────────┐
│ ingest │──▶│ parse  │──▶│ retrieve │──▶│ evaluate │
└────────┘   └────────┘   └──────────┘   └────┬─────┘
                                              ▼
                                       ┌────────────┐
                                       │ plagiarism │
                                       └────┬───────┘
                                ┌──────────┴──────────┐
                                │ to_analyze          │ skip_analyze
                                ▼                     ▼
                       ┌────────────┐          ┌──────────┐
                       │  analyze   │          │ validate │
                       └─────┬──────┘          └────┬─────┘
                             ▼                      │
                       ┌────────────┐               │
                       │ recommend  │               │
                       └─────┬──────┘               │
                             ▼                      │
                       ┌────────────┐               │
                       │  validate  │◀──────────────┘
                       └─────┬──────┘
                             │
                ┌────────────┼────────────┐
                ▼            ▼            ▼
        ┌────────────┐ ┌──────────┐ ┌─────────────┐
        │early_warning│ │ generate │ │question_gen │
        └─────┬──────┘ └────┬─────┘ └──────┬──────┘
              ▼             │              │
        ┌────────────┐       │              ▼
        │student_profile│    │       ┌─────────────┐
        └─────┬──────┘       │       │tutor_advice │
              ▼              │       └──────┬──────┘
        ┌────────────┐       │              ▼
        │ retry_plan │       ▼       ┌─────────────┐
        └─────┬──────┘  ┌─────────┐  │   generate  │
              ▼        │   End   │  └─────────────┘
       ┌────────────┐   └─────────┘
       │question_gen│
       └─────┬──────┘
             ▼
       ┌─────────────┐
       │tutor_advice │
       └─────┬───────┘
             ▼
       ┌─────────────┐
       │  generate   │──▶ End
       └─────────────┘
```

可视化图见 `agents/test_part/workflow_mermaid.md` 与 `workflow_diagram.md`。

---

## RAG 知识库

- **存储位置**：`science_datebase/`
- **目录结构**：
  - `学科基础数据/` - 课程大纲、PPT、案例、理论模型
  - `应用支撑数据/` - 实践项目、SSRN 论文、技术手册
  - `行业动态数据/` - 政策、市场、行业协会报告
- **索引**：`faiss_index.index` + `documents.json`
- **Embedding**：[SiliconFlow](https://siliconflow.cn) `BAAI/bge-large-zh-v1.5`（1024 维）
- **检索接口**：`/api/rag/search`、`/api/rag/knowledge-list`、`/api/rag/categories`、`/api/rag/knowledge/stats`
- **增量更新**：上传文档后通过 `VectorizationAgent` 自动解析 + 分块 + 重建索引

---

## 技术栈

| 分类 | 技术 | 用途 |
| ---- | ---- | ---- |
| 后端框架 | FastAPI ≥ 0.100 | Web 框架 / API 网关 |
| ASGI 服务器 | Uvicorn ≥ 0.20 | 高性能 ASGI 容器 |
| 数据验证 | Pydantic ≥ 2.0 | 请求 / 响应模型 |
| AI 框架 | LangChain ≥ 0.1 / LangChain-OpenAI | LLM 编排 |
| 工作流 | LangGraph ≥ 0.1 | 多 Agent 状态机 |
| 向量检索 | FAISS-CPU ≥ 1.8 | RAG 相似度检索 |
| Embedding | SiliconFlow BAAI/bge-large-zh-v1.5 | 中文文本向量化 |
| LLM | vLLM (Qwen3-8B) / Qwen 阿里云百炼（qwen3.7-max 等） | 大语言模型 |
| OCR | PaddleOCR-VL-1.6 云端 API | 文档 / 图片文字识别 |
| 文档解析 | PyPDF2 / python-docx | PDF / Word 解析 |
| 数据库 | JSON 文件（11 个） / MySQL（可选，PyMySQL + mysql-connector） | 业务数据持久化 |
| 鉴权 | PyJWT ≥ 2.8 | JWT 令牌 |
| 前端 | HTML5 + CSS3 + 原生 JavaScript + Glassmorphism | 12 页面 + 响应式 + 交互增强 |
| 图标 | Unicode Emoji / 业务图标 | 视觉元素 |

---

## 使用场景

1. **K12 / 高校在线教育平台** - 自动批改学生作业，提供个性化学习建议
2. **智能辅导系统** - 根据学生薄弱点提供针对性讲解与练习
3. **教师辅助工具** - 减轻批改负担，提供班级学情分析与预警
4. **课后作业系统** - 学生提交作业（文本 / 图片 / 文件），获取即时反馈
5. **学习诊断平台** - 学习画像、错题本、知识点掌握雷达图全方位诊断
6. **校内知识库检索** - 基于 RAG 的学科知识、教学案例、论文文献检索
7. **个性化出题系统** - 基于错题与薄弱点的同知识点变式题生成
8. **学业预警系统** - 提前发现成绩下滑、作业逾期、活跃度下降等风险

---

## 注意事项

1. **API 密钥**：使用真实 AI 能力前请配置 `QWEN_API_KEY`、`SILICONFLOW_API_KEY`、`PADDLEOCR_TOKEN`；不配置时系统以 Mock 模式启动，便于联调。
2. **成本控制**：LLM 与 Embedding API 按调用次数计费，请合理控制批改任务量；可使用 vLLM 本地部署以降低成本。
3. **数据安全**：默认使用 JSON 文件存储，生产环境建议切换到 MySQL；JWT 密钥 `SECRET_KEY` 在 `utils/data_store.py` 中，请按需修改。
4. **OCR 上传**：PaddleOCR-VL 单次调用对图片 / PDF 大小有限制；超过限制的文件可能识别失败。
5. **MySQL**：若使用 MySQL，需在 `MYSQL_*` 环境变量中配置连接信息，并在 `scripts/init_db.py` 中初始化表结构。
6. **RAG 索引**：首次启动时若 `faiss_index.index` 不存在，`RAGRetriever` 会自动从 `science_datebase/` 构建；增量更新请调用向量化 Agent。
7. **跨平台**：项目使用 `utils/paths.py` 计算绝对路径，理论上可同时运行在 Windows / Linux / macOS。

---

## 许可证

MIT License

---

## 联系方式

如有问题或建议，请联系zuo'zhe。
