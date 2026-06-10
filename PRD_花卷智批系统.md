# 花卷智批系统 PRD

## 产品需求文档

| 项目 | 内容 |
|------|------|
| **版本** | V5.42 |
| **日期** | 2026年6月 |
| **变更记录** | V5.42：①**15 节点双段工作流 + Supervisor 动态路由区落地**：`supervisor_router` 节点按 GradingState 状态字段缺失度动态决策下一步，5 节点后段（early_warning / student_profile / retry_plan / question_gen / tutor_advice）支持跳过/重入/扩展；`plagiarism` 节点新增全对时 `skip_analyze` 优化分支；`run_grading_workflow_supervised` 入口实现 query 驱动的 18 Agent 智能分发（覆盖 vectorize_document / batch_grade_homework 离线入口与单 Agent 直调）；②`supervisor.py` 增强：STATE_ROUTING_RULES 与 workflow node name 对齐，新增 ParamsResolver 自动参数装配、chat_loop 多轮对话、export_schema / health_check 工具方法；D-24（Supervisor 中央调度模式）完成 |
| **编号** | L-4 |
| **项目名称** | 基于RAG与LangGraph的多智能体协同作业批改系统 |

---

## 1. 项目概述

### 1.1 项目背景

面向传统专业课程作业批改低效、反馈滞后、缺乏个性化辅导等问题，设计基于 **RAG + LangGraph + 多智能体协同** 的智能批改系统。系统采用 **Supervisor 模式** 调度 18 个专业 AI Agent，实现从作业解析、知识检索、智能批改、质量校验到学习诊断的完整闭环。

核心业务场景：教师通过教师端新建作业（支持 AI辅助 / 半自动批改 / 全自动批改 三种模式），选择班级（来源 `studentlist.txt`，当前为管理科学2301班和管理科学2302班共10名学生）发布。系统支持 PDF / DOCX / TXT 文件题目解析，学生可在学生端通过在线答题、上传 Word 或上传图片三种方式提交。提交后教师端通过轮询机制实时感知新提交，AI批改引擎按选定的批改模式执行批改，学生端轮询感知批改结果。

核心技术栈包括：
- **LangGraph** 工作流编排：15 节点双段架构（**主干流水线** 6 节点：ingest→parse→retrieve→evaluate→plagiarism→validate；**Supervisor 动态路由区** 5 节点：early_warning→student_profile→retry_plan→question_gen→tutor_advice；汇总节点 1 个：generate + 动态路由节点 1 个：supervisor_router + 旁路节点 2 个：analyze/recommend）。Supervisor 模式按 GradingState 状态动态决定下一步，支持跳过/重入/扩展
- **RAG 知识增强**：FAISS 向量检索 + SiliconFlow Embedding + 本地知识库（`science_datebase/`，管理科学学科 11 个 JSON 文件约 169 条知识数据）
- **双后端 LLM 架构**：支持 vLLM 学院内网本地部署（Qwen3-8B）+ 外网千问云服务（阿里云百炼）无缝切换，通过 `LLM_BACKEND` 环境变量一键切换，无需修改任何业务代码
- **多智能体协同**：18 个 Agent 各司其职，覆盖批改、辅导、预警、画像等全场景。`run_grading_workflow_supervised` 入口支持 query 驱动的全 Agent 调度，智能分发到对应 Agent
- **轮询通知机制**：教师端/学生端每 30 秒轮询 `/api/poll/counts`，前端 Toast 弹窗通知新提交/新作业/批改完成

### 1.2 项目目标

- 实现多题型（单选、多选、简答、编程/计算）智能批改，支持文件上传自动解析（`POST /api/parse/homework`）
- 基于 RAG 技术实现精准知识检索与知识点关联
- 基于 LangGraph 实现 15 节点双段工作流编排（主干流水线 + Supervisor 动态路由区），支持同步/异步两种模式
- 提供教师端（5页）和学生端（7页）双角色交互界面（SPA单页应用，20个HTML页面）
- 集成千问大模型 API（阿里云百炼 + vLLM 本地部署），支持双后端无缝切换
- 实现 **18 个 AI Agent**（核心 9 + 扩展 9），覆盖全教学场景。SupervisorAgent 拥有 5 种调度能力：①关键词快速路由 ②LLM 深度意图理解 ③ParamsResolver 自动参数装配 ④chat_loop 多轮对话 ⑤状态路由（与 LangGraph 无缝集成）
- 支持数据持久化存储（JSON文件/MySQL双模），包含 10 个数据实体
- 内置预设题库（8 个管理科学知识分类，约 40 道练习题），支持智能出题与变式训练
- 实现轮询通知系统（教师端感知新提交、学生端感知新作业和批改结果）
- 支持文件格式：PDF / DOCX / TXT 题目解析，旧 .doc 格式明确不支持（仅 .docx）

### 1.3 目标用户

| 用户角色 | 主要需求 |
|----------|----------|
| **教师** | 发布作业、上传标准答案、设置评分标准、AI辅助批改、知识库管理（文档向量化）、错题分析、数据分析、批量自动批改、抄袭检测、学习预警 |
| **学生** | 提交作业（在线作答/文档上传/图片上传）、查看批改结果、智能辅导（AI助教）、智能出题练习、错题本（含再练习与变式题）、知识点收藏、学习分析、学习画像 |

---

## 2. 系统架构

### 2.1 技术架构

```
┌──────────────────────────────────────────────────────────────────┐
│                      前端展示层 (SPA)                            │
│             (HTML5/CSS3/JavaScript 单页应用)                    │
│   教师端 (5页) + 学生端 (7页) + 通用页面 (8页) = 20个页面       │
│    毛玻璃效果 (Glassmorphism) 响应式设计 角色一键切换            │
├──────────────────────────────────────────────────────────────────┤
│                     API网关层 (FastAPI)                          │
│         70+ REST端点：认证/作业/批改/分析/智能体API               │
├──────────────────────────────────────────────────────────────────┤
│              工作流编排层 (LangGraph StateGraph)                  │
│  【主干流水线】                                                   │
│   ingest → parse → retrieve → evaluate → plagiarism              │
│         → analyze → recommend → validate                         │
│  【Supervisor 动态路由区】                                        │
│   validate → {early_warning → student_profile → retry_plan       │
│              → question_gen → tutor_advice → generate}           │
│   通过 supervisor_router 节点按 GradingState 动态决策下一步        │
├──────────┬──────────┬──────────┬──────────┬──────────────────────┤
│ 核心     │ 批改     │ 辅导     │ 诊断     │ 管理                 │
│ Agent    │ Agent    │ Agent    │ Agent    │ Agent                │
├──────────┼──────────┼──────────┼──────────┼──────────────────────┤
│ Parser   │ Grading  │ Tutor    │ Analysis │ Vectorization        │
│ OCR      │ Auto     │ Question │ Profile  │ Plagiarism           │
│ Retrieval│ Grading  │ Gen      │ Warning  │ Difficulty           │
│ Validat. │          │ Retry    │          │                      │
│ Output   │          │          │          │                      │
│ Superv.  │          │          │          │                      │
├──────────┴──────────┴──────────┴──────────┴──────────────────────┤
│                   大模型 API 层（双后端兼容）                      │
│  vLLM 内网 (Qwen3-8B) / 千问云服务 (qwen3.7-max)              │
│  SiliconFlow BAAI/bge-large-zh-v1.5 (Embedding)                  │
├──────────────────────────────────────────────────────────────────┤
│                    数据持久层                                     │
│   JSON文件 (users/homework/submissions/knowledge/wrong_book/      │
│   collections/grading_records/standards/courses/knowledge_docs)   │
│   + MySQL (可选) + FAISS向量索引 + 文件存储 (knowledge_uploads/)  │
└──────────────────────────────────────────────────────────────────┘
```

### 2.2 技术选型

| 层级 | 技术方案 | 说明 |
|------|----------|------|
| **前端** | HTML5 + CSS3 + JavaScript | SPA 单页应用，毛玻璃效果，20个页面，响应式设计 |
| **后端** | Python (FastAPI) | 高性能异步框架，70+ REST端点，自动 API 文档 |
| **AI框架** | LangGraph + LangChain | **15 节点双段工作流**（主干流水线 6 节点 + Supervisor 动态路由区 5 节点 + 旁路 2 节点 + 汇总 1 节点 + 路由节点 1 个）。SupervisorAgent 5 种调度能力：关键词路由 / LLM 意图 / ParamsResolver / chat_loop / 状态路由 |
| **大模型** | 千问（双后端） | 阿里云百炼云服务 + vLLM 内网自部署，`LLM_BACKEND` 一键切换 |
| **Embedding** | SiliconFlow API | BAAI/bge-large-zh-v1.5 中文语义向量模型 |
| **向量数据库** | FAISS | 本地向量索引，支持文档向量化与语义检索 |
| **关系数据库** | JSON文件 / MySQL | JSON 为主（10 个数据文件），MySQL 可选 |
| **异步任务** | asyncio 任务队列 | 批改任务异步执行，进度追踪，并发控制 (max=3) |

### 2.3 项目结构

```
agent/
├── main.py                          # FastAPI 主入口，SPA 服务 + 70+ API 端点
├── requirements.txt                 # 项目依赖
├── .env                             # 环境变量配置（LLM/Embedding API Key）
├── studentlist.txt                  # 班级学生名单（CSV格式）
├── agents/                          # AI 智能体模块（18个 Agent）
│   ├── __init__.py                  # 统一导出所有 Agent 类
│   ├── supervisor.py                # SupervisorAgent - 流程调度
│   ├── parser_agent.py              # ParserAgent - 作业解析
│   ├── ocr_agent.py                 # OCRAgent - 文本识别
│   ├── retrieval_agent.py           # RetrievalAgent - 知识检索
│   ├── grading_agent.py             # GradingAgent - 作业批改
│   ├── validation_agent.py          # ValidationAgent - 批改校验
│   ├── output_agent.py              # OutputAgent - 报告输出
│   ├── analysis_agent.py            # AnalysisAgent - 错误分析
│   ├── recommendation_agent.py      # RecommendationAgent - 学习推荐
│   ├── vectorization_agent.py       # VectorizationAgent - 文档向量化 ⭐P0
│   ├── question_generation_agent.py # QuestionGenerationAgent - 智能出题 ⭐P0
│   ├── auto_grading_agent.py        # AutoGradingAgent - 自动批改 ⭐P1
│   ├── tutor_agent.py               # TutorAgent - 智能辅导 ⭐P1
│   ├── plagiarism_agent.py          # PlagiarismAgent - 抄袭检测 ⭐P2
│   ├── student_profile_agent.py     # StudentProfileAgent - 学生画像 ⭐P2
│   ├── early_warning_agent.py       # EarlyWarningAgent - 学习预警 ⭐P2
│   ├── retry_agent.py               # RetryAgent - 错题练习 ⭐P2
│   └── difficulty_agent.py          # DifficultyAgent - 难度评估 ⭐P3
├── routes/                          # API 路由模块
│   ├── __init__.py
│   ├── grading.py                   # 批改工作流路由 (/api/grading)
│   ├── agent.py                     # AI 代理对话路由 (/api/agent)
│   ├── health.py                    # 健康检查路由 (/api/health)
│   ├── file_parser.py               # 文件解析路由 (/api/parse)
│   └── student_list.py              # 学生列表路由 (/api/students)
├── utils/                           # 工具模块
│   ├── llm_client.py                # LLM 客户端（双后端：vLLM内网 + 云服务外网，20+ Agent 自动适配）
│   ├── rag_utils.py                 # RAG 检索器（FAISS + SiliconFlow）
│   ├── data_store.py                # 数据存储层（10 类 JSON + MySQL）
│   └── task_queue.py                # 异步任务队列（并发控制）
├── workflow/                        # 工作流定义
│   └── grading_workflow.py          # LangGraph 15 节点双段工作流（主干 + Supervisor 路由区）
├── data/                            # JSON 数据文件（10个）
│   ├── users.json                   # 用户数据
│   ├── courses.json                 # 课程结构
│   ├── homework.json                # 作业数据
│   ├── submissions.json             # 提交记录
│   ├── grading_records.json         # 批改历史
│   ├── standards.json               # 评分标准
│   ├── knowledge.json               # 知识点库
│   ├── knowledge_docs.json          # 知识文档索引
│   ├── wrong_book.json              # 错题本
│   ├── collections.json             # 知识点收藏
│   └── knowledge_uploads/           # 知识文档上传目录
├── scripts/                         # 辅助脚本
│   ├── gen_test_data.py             # 测试数据生成
│   ├── init_db.py                   # MySQL 初始化
│   ├── fix_grading.py               # 数据修复工具
│   ├── check_users.py               # 用户检查
│   └── test_mysql.py                # MySQL 测试
├── science_datebase/                # RAG 知识库（FAISS 索引源）
└── static/                          # 前端文件（20个 HTML）
    ├── index.html                   # SPA 主页面
    ├── teacher/                     # 教师端页面（5个）
    │   ├── dashboard.html           # 仪表盘
    │   ├── homework.html            # 作业管理
    │   ├── grading.html             # 批改中心
    │   ├── analysis.html            # 数据分析
    │   └── knowledge.html           # 知识库管理
    └── student/                     # 学生端页面（7个）
        ├── overview.html            # 学习概览
        ├── homework.html            # 我的作业
        ├── result.html              # 批改结果
        ├── analysis.html            # 学习分析
        ├── knowledge.html           # 知识库
        ├── wrongbook.html           # 错题本
        └── collections.html         # 知识点收藏
```

---

## 3. 智能体系统架构

### 3.1 多智能体协同模型

系统采用 **Supervisor 模式** 调度 18 个 AI Agent，按优先级分为核心 Agent（9个）和扩展 Agent（9个）：

```
                   ┌──────────────────────┐
                   │   SupervisorAgent    │
                   │     (流程调度)        │
                   └──────────┬───────────┘
                              │
     ┌────────────┬───────────┼───────────┬────────────┐
     ▼            ▼           ▼           ▼            ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ Parser  │ │  OCR    │ │Retrieval│ │ Grading │ │Analysis │
│ Agent   │ │ Agent   │ │ Agent   │ │ Agent   │ │ Agent   │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
     ▼            ▼           ▼           ▼            ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│Validat. │ │ Output  │ │Recommend│ │Vectoriz.│ │ Auto    │
│ Agent   │ │ Agent   │ │ Agent   │ │ Agent   │ │ Grading │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
     ▼            ▼           ▼           ▼            ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ Tutor   │ │Question │ │Plagiarism│ │Profile  │ │Warning  │
│ Agent   │ │Gen Agent│ │ Agent   │ │ Agent   │ │ Agent   │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
     ▼            ▼
┌─────────┐ ┌─────────┐
│ Retry   │ │Difficult│
│ Agent   │ │y Agent  │
└─────────┘ └─────────┘
```

### 3.2 核心 Agent（批改流水线）

| Agent | 类名 | 模型配置 | 职责 |
|-------|------|----------|------|
| 作业解析 | `ParserAgent` | `PARSER_MODEL` | 将原始作业文本解析为结构化题目列表（学科、题型、分值、参考答案等） |
| 文本识别 | `OCRAgent` | — | 从文件/图片中提取文本内容（PaddleOCR-VL） |
| 知识检索 | `RetrievalAgent` | `RETRIEVAL_MODEL` | 结合 RAG 从 FAISS 知识库检索知识点，LLM 生成讲解与评分标准 |
| 作业批改 | `GradingAgent` | `GRADING_MODEL` | 逐题评分，生成评语、错误点与改进建议 |
| 批改校验 | `ValidationAgent` | `VALIDATION_MODEL` | 检查批改准确性、完整性、一致性，识别评分计算错误 |
| 报告输出 | `OutputAgent` | `OUTPUT_MODEL` | 汇总生成详细报告（总分/薄弱点/易错点/改进计划） |
| 错误分析 | `AnalysisAgent` | `ANALYSIS_MODEL` | 识别错误类型（概念混淆/计算失误/逻辑断层/审题不清），分布统计 |
| 学习推荐 | `RecommendationAgent` | `RECOMMENDATION_MODEL` | 根据分析结果推荐个性化学习资源（视频/文档/练习题） |
| 流程调度 | `SupervisorAgent` | `SUPERVISOR_MODEL` | 管理完整批改流水线，自动决定 15 节点双段流程流转（主干流水线 + Supervisor 动态路由区） |

> **模型说明**：各 Agent 通过对应环境变量配置模型名，支持双后端自动适配。
> - **vLLM 内网模式**（`LLM_BACKEND=vllm`）：所有 Agent 统一使用 `VLLM_MODEL_NAME`（如 Qwen3-8B）
> - **云服务外网模式**（`LLM_BACKEND=cloud` 或留空）：各 Agent 按 `XXX_MODEL` 环境变量独立指定模型

### 3.3 扩展 Agent（教学增强）

| 优先级 | Agent | 类名 | 职责 |
|--------|-------|------|------|
| **P0** | 文档向量化 | `VectorizationAgent` | 解析 PDF/DOCX/TXT 文档→文本提取→FAISS 向量索引构建，支持增量更新 |
| **P0** | 智能出题 | `QuestionGenerationAgent` | 基于 RAG 知识库 + 学生错题历史，LLM 自动生成个性化练习题（多题型/多难度） |
| **P1** | 自动批改 | `AutoGradingAgent` | 批量自动批改学生提交，调用 AI 评分工作流逐份批改，生成汇总报告 |
| **P1** | 智能辅导 | `TutorAgent` | 上下文感知 AI 助教，读取学生完整学习档案（错题/收藏/成绩趋势），因材施教答疑 |
| **P2** | 抄袭检测 | `PlagiarismAgent` | 文本向量化 + 余弦相似度计算，检测作业间抄袭，标记可疑提交对 |
| **P2** | 学生画像 | `StudentProfileAgent` | 构建多维学习画像（成绩趋势/知识点掌握/学习风格/错误模式/学习行为） |
| **P2** | 学习预警 | `EarlyWarningAgent` | 监测 5 类学业风险信号（成绩连续下滑/作业逾期/知识点断层/错题积压/活跃度下降） |
| **P2** | 错题练习 | `RetryAgent` | 基于错题本生成同知识点变式练习题，支持自适应测试（答对升难度/答错降难度） |
| **P3** | 难度评估 | `DifficultyAgent` | 根据学生历史表现和题目特性动态调整难度权重，确保评分公平性 |

### 3.4 LangGraph 批改流水线（15 节点双段架构）

基于 **LangGraph StateGraph** 实现 15 节点协同批改流程，采用 **主干流水线 + Supervisor 动态路由区** 的双段架构：

#### 3.4.1 节点总览（17 节点：15 业务 + 2 虚拟）

| 段 | 节点 | 智能体 | 职责 | 预估耗时 |
|----|------|--------|------|---------|
| **主干流水线**（实线边，硬编码顺序）| `ingest` | `OCRAgent` | 从文件/PDF/图片中提取文本 | 1s |
| | `parse` | `ParserAgent` | 将作业文本解析为结构化题目 | 3s |
| | `retrieve` | `RetrievalAgent` | RAG 检索 FAISS 知识库 | 5s |
| | `evaluate` | `GradingAgent` + `DifficultyAgent` | 逐题评分 + 难度权重计算 | 8s |
| | `plagiarism` | `PlagiarismAgent` | 抄袭检测（条件分支） | 3s |
| | `analyze` | `AnalysisAgent` | 错误类型分析（仅全对时跳过） | 5s |
| | `recommend` | `RecommendationAgent` | 推荐个性化学习资源 | 3s |
| | `validate` | `ValidationAgent` | 校验批改准确性 | 1s |
| **动态路由区**（虚线边，Supervisor 调度）| `early_warning` | `EarlyWarningAgent` | 学业风险监测 | 2s |
| | `student_profile` | `StudentProfileAgent` | 刷新多维学习画像 | 2s |
| | `retry_plan` | `RetryAgent` | 生成错题变式题与复习计划 | 3s |
| | `question_gen` | `QuestionGenerationAgent` | 基于薄弱知识点智能出题 | 4s |
| | `tutor_advice` | `TutorAgent` | AI 助教生成辅导建议 | 3s |
| | `generate` | `OutputAgent` | 汇总生成最终报告 | 3s |
| | `supervisor_router` | `SupervisorAgent` | 中央调度器，按 GradingState 动态决策下一步 | <1s |
| 虚拟节点 | `__start__` / `__end__` | — | LangGraph 入口与出口标记 | — |

#### 3.4.2 工作流图

```
                              ┌─────────────────────────────────────────────┐
                              │          Grading Workflow (V5.42)            │
                              │  主干流水线 + Supervisor 动态路由区           │
                              └─────────────────────────────────────────────┘

  ╔══════════════════════════════════════════════════════════════════════════╗
  ║  第一段：主干流水线（实线，硬编码顺序）                                     ║
  ╚══════════════════════════════════════════════════════════════════════════╝

        ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
   ──▶  │ ① ingest │──▶│ ② parse  │──▶│③retrieve │──▶│④evaluate │ ◀── GradingAgent + DifficultyAgent
        │  OCR     │   │  Parser  │   │  RAG     │   │  批改    │
        └──────────┘   └──────────┘   └──────────┘   └──────────┘
                                                            │
                                                            ▼
        ┌──────────────────────────────────────────────────────────────────┐
        │                  ⑤ plagiarism (条件分支)                          │
        │                                                                  │
        │  ┌──────────────────────┐       ┌──────────────────────────┐    │
        │  │ to_analyze (有错题)   │       │ skip_analyze (全对时)     │    │
        │  └──────────┬───────────┘       └────────────┬─────────────┘    │
        └─────────────┼────────────────────────────────┼──────────────────┘
                      ▼                                │
        ┌──────────┐   ┌──────────┐                    │
        │⑥ analyze │──▶│⑦recommend│                    │
        │  错因分析 │   │  学习推荐 │                    │
        └──────────┘   └────┬─────┘                    │
                            │                          │
                            └──────────┬───────────────┘
                                       ▼
        ┌──────────────────────────────────────────────────────┐
        │  ⑧ validate（ValidationAgent 批改校验）                │
        └────────────────────────┬─────────────────────────────┘
                                 │ ◀── Supervisor 动态路由起点
                                 ▼

  ╔══════════════════════════════════════════════════════════════════════════╗
  ║  第二段：Supervisor 动态路由区（虚线，按 GradingState 决策）              ║
  ╚══════════════════════════════════════════════════════════════════════════╝

        ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐
        │  early_  │ │ student_ │ │  retry_  │ │ question │ │  tutor_  │
        │  warning │ │ profile  │ │  plan    │ │  _gen    │ │  advice  │
        │  风险监测 │ │ 多维画像  │ │ 变式题   │ │ 智能出题  │ │ 辅导建议  │
        └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘
             │            │            │            │            │
             └────────────┴────────────┼────────────┴────────────┘
                                       │
                                       ▼
                          ┌──────────────────────┐
                          │  supervisor_router   │ ◀── SupervisorAgent.route(state)
                          │   动态调度器         │     根据 GradingState 决定下一步
                          └──────────┬───────────┘
                                     │
            ┌────────────────────────┼────────────────────────┐
            ▼                        ▼                        ▼
   ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
   │ 回到上述某个     │    │  ⑨ generate      │    │  __end__         │
   │ 节点重试/重入    │    │  报告汇总         │    │  流程结束         │
   └──────────────────┘    └────────┬─────────┘    └──────────────────┘
                                    │
                                    ▼
                              ┌──────────┐
                              │  __end__ │
                              └──────────┘
```

> 📌 **图例说明**
> - **实线箭头 (`→`)**：硬编码的固定流程（前段主干）
> - **虚线箭头 (`-.→`)**：Supervisor 动态路由（后段）
> - **菱形节点** `supervisor_router`：中央调度器，每次执行后重新决定下一步
> - **完整 PNG 图**：`agents/test_part/workflow_graph.png`（74 KB）
> - **Mermaid 源码**：`agents/test_part/workflow_mermaid.md`

#### 3.4.3 Supervisor 动态路由规则

`supervisor_router` 节点调用 `SupervisorAgent.route(state)`，按以下优先级决策（命中即返回）：

| 优先级 | 状态条件 | 下一步节点 |
|--------|----------|-----------|
| 0 | `final_report` 已存在 | `__end__` |
| 1 | `file_path` 存在但 `ocr_result` 为空 | `ingest` |
| 2 | `parsed_data` 不存在 | `parse` |
| 3 | `knowledge_data` 不存在 | `retrieve` |
| 4 | `grading_result` 不存在 | `evaluate` |
| 5 | `validation_result` 不存在 | `validate` |
| 6 | `early_warning_result` 不存在 | `early_warning` |
| 7 | `student_profile_result` 不存在 | `student_profile` |
| 8 | `retry_plan_result` 不存在 | `retry_plan` |
| 9 | `question_gen_result` 不存在 | `question_gen` |
| 10 | `tutor_advice_result` 不存在 | `tutor_advice` |
| 11 | `final_report` 不存在 | `generate` |

> 💡 **设计意图**
> 1. **前段确定性强**：OCR→批改→校验是固定流水线，保证核心批改质量
> 2. **后段弹性高**：Supervisor 按状态决定下一步，可实现：①跳过（已有结果时不再执行）②重入（失败节点自动重试）③扩展（新增节点只需在 `STATE_ROUTING_RULES` 追加一条）
> 3. **容错性强**：每个节点失败仅记录到 `state['errors']`，不影响主流程
> 4. **可观测性好**：所有节点耗时通过 `_update_step_time()` 记录到 `state['step_times']`，便于前端实时展示进度

#### 3.4.4 双入口函数

```python
# 入口 1：直接执行（不经过 Supervisor 决策）
async def run_grading_workflow(homework_content, task_id, user_id,
                                homework_id, student_id, file_path, subject) -> dict:
    """适用于：教师端批改按钮直接触发；前端已确定需要批改"""

# 入口 2：Supervisor 驱动（query 智能路由）
async def run_grading_workflow_supervised(query, context, file_path,
                                            homework_id, student_id, user_id,
                                            subject, auto_route, homework_content) -> dict:
    """适用于：学生/教师自然语言提问；
       SupervisorAgent.decide_agent(query) 决策后自动分发到：
       - 完整工作流：grading/parser/retrieval/output
       - 离线入口：vectorize_document / batch_grade_homework
       - 单 Agent 直调：plagiarism/student_profile/early_warning/tutor/
                       question_generation/retry/difficulty/analysis/...
    """
```

支持两种批改模式：
- **同步批改**（`POST /api/grading/grade`）：实时返回结果
- **异步批改**（`POST /api/grading/grade/async`）：返回 task_id，轮询进度

---


## 4. 功能需求

### 4.1 教师端功能（5个页面）

#### 4.1.1 仪表盘

| 功能项 | 描述 |
|--------|------|
| 待批改统计 | 显示待批改作业数量（实时更新，30s轮询） |
| 已批改统计 | 显示已完成批改数量 |
| 学生数量 | 班级学生总数统计 |
| 平均分统计 | 班级平均分展示 |
| 最近批改记录 | 展示最近批改的作业列表 |
| 批改趋势图表 | 可视化展示批改效率趋势（近7天） |
| AI批改效率 | 统计AI自动批改的效率数据 |
| 新提交提醒 | 新提交 Toast 通知（轮询感知） |

#### 4.1.2 作业管理

| 功能项 | 描述 |
|--------|------|
| 创建作业 | 设置作业名称、题目、评分标准、截止日期、选择班级（`studentlist.txt`） |
| 文件题目解析 | 上传 PDF/DOCX 文件自动解析为结构化题目，支持点击和拖拽 |
| 作业列表 | 查看所有作业及其状态（进行中/已截止/草稿），含 ai_mode 和 class_name 标签 |
| 状态管理 | 作业发布/关闭/删除操作 |
| AI批改模式 | 选择批改模式：全自动(full_auto🤖)/半自动(semi_auto🔍)/AI辅助(ai_assisted💬) |
| 作业进度 | 显示学生提交进度条 |
| 作业编辑 | 修改已有作业内容 |
| 班级筛选 | 教师按班级筛选作业，学生仅见本班作业 |

#### 4.1.3 批改中心

| 功能项 | 描述 |
|--------|------|
| 学生提交列表 | 左侧面板展示学生提交情况（待批改/已批改） |
| AI自动批改 | 调用AI批改引擎进行智能批改 |
| 批改结果展示 | 右侧面板显示得分、错误原因、作业分析 |
| 人工复核 | 教师可修改AI批改结果 |
| AI复查 | 对批改结果进行AI二次检查 |
| 个性化反馈 | 生成针对性学习建议 |
| 上传标准答案 | 教师可上传Word/PDF格式的标准答案文件 |
| 设置评分标准 | 按题目设置满分及评分细则（支持不同题型） |

#### 4.1.4 知识库管理

| 功能项 | 描述 |
|--------|------|
| 文档上传 | 上传课程知识文档（PDF/Word/TXT/Markdown），自动保存至磁盘并写入数据记录 |
| 文档列表 | 动态展示已上传文档（名称/类别/课程/格式/日期），上传后即时刷新 |
| 向量化状态 | 显示文档向量化处理状态（待处理/处理中/已向量化），支持手动触发向量化 |
| 知识检索测试 | 测试RAG检索效果 |
| 文档管理 | 删除文档（即时从列表移除，同时清除磁盘文件与数据记录） |
| 数据持久化 | 文档元数据存储于 `knowledge_docs.json`，文件存储于 `knowledge_uploads/` 目录 |

**数据模型（KnowledgeDoc）**：

| 字段 | 类型 | 说明 |
|------|------|------|
| doc_id | String | MD5哈希生成的唯一文档ID（12位） |
| title | String | 文档标题（默认取文件名去扩展名） |
| file_name | String | 原始文件名（含扩展名） |
| file_path | String | 文件在服务器上的存储路径 |
| file_type | String | 文件格式（PDF/DOCX/TXT/MD等） |
| file_size | Int | 文件大小（字节） |
| category | String | 分类（课件/参考答案/评分标准/知识点讲解/历年真题） |
| course | String | 关联课程名称 |
| created_at | String | 上传时间（ISO格式） |
| vectorized | Bool | 是否已完成向量化 |
| vector_status | String | 向量化状态（pending/processing/done） |

**API端点**：

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/teacher/knowledge` | 获取知识文档列表 |
| POST | `/api/teacher/knowledge` | 上传文档（multipart/form-data） |
| POST | `/api/teacher/knowledge/{doc_id}/vectorize` | 触发文档向量化 |
| DELETE | `/api/teacher/knowledge/{doc_id}` | 删除文档（同时删除磁盘文件） |

#### 4.1.5 数据分析（标签页形式）

**标签页一：成绩概览**

| 功能项 | 描述 |
|--------|------|
| 成绩分布图 | 班级成绩分布柱状图（0-59/60-69/70-79/80-89/90-100） |
| 统计卡片 | 平均分、中位数、标准差 |
| 及格率 | 环形图展示及格率及人数 |
| 学生排名 | 成绩排名列表，支持导出报表 |

**标签页二：知识点掌握**

| 功能项 | 描述 |
|--------|------|
| 雷达图 | 知识点掌握雷达图（栈与队列/链表/排序算法/树结构/图论/查找算法） |
| 掌握进度条 | 各知识点掌握百分比及进度条展示 |

**标签页三：错题分析**

| 功能项 | 描述 |
|--------|------|
| 章节选择 | 支持按章节筛选错题数据 |
| 错题原因分布 | 5种错误类型的比例卡片（概念理解错误/计算错误/审题不清/代码实现错误/其他） |
| 各题错误率 | 每道题的错误率进度条及主要错误原因标签 |
| AI教学建议 | 基于错题数据自动生成针对性教学建议 |

### 4.2 学生端功能（7个页面）

#### 4.2.1 学习概览

| 功能项 | 描述 |
|--------|------|
| 统计卡片 | 已完成作业数、平均成绩、待提交作业、班级排名 |
| 最近成绩 | 展示最近批改的作业成绩列表 |
| 待办提醒 | 作业截止日期提醒（含紧急程度标识） |
| 点击交互 | 卡片点击跳转对应页面 |

#### 4.2.2 我的作业

| 功能项 | 描述 |
|--------|------|
| 作业列表 | 查看所有作业及状态（待提交/已提交/已批改），显示班级、批改模式标签 |
| 按班级筛选 | 学生仅能看到所属班级的作业（`class_id` + `class_name`） |
| 批改模式可见 | 显示作业批改模式（🤖全自动/🔍半自动/💬AI辅助）含悬停说明 |
| 在线作答 | 支持在线逐题答题（单选/多选/简答等），含题目导航、答题进度 |
| 文档上传 | 支持上传 DOCX/TXT 格式的作业文档，支持拖拽上传 |
| 图片上传 | 支持拍照或上传手写作业图片（JPG/PNG/HEIC），多图管理 |
| 下载完整题目 | 在线作答时可下载教师上传的原始题目文件（PDF/DOCX），无原始文件时降级为TXT导出 |
| 状态跟踪 | 查看作业批改进度，轮询感知批改完成 Toast 通知 |
| 保存草稿 | 支持保存未完成的作业 |
| 提交人数展示 | 作业卡片底部显示"📝 N人提交"统计 |

#### 4.2.3 批改结果详情

| 功能项 | 描述 |
|--------|------|
| 成绩总览 | 总分、各题得分、正确率 |
| 逐题详情 | 每道题的题目、我的答案、正确答案对比 |
| AI反馈 | 错误分析与改进建议 |
| 查看标准答案 | 查看教师上传的标准答案文件（PDF/Word），支持下载 |
| 知识点关联 | 每道题展示知识库中对应的知识点及教材/课件位置 |
| 知识点收藏 | 学生可收藏薄弱知识点，方便后续复习 |
| AI智能问答 | 页面顶部统一入口，学生可针对错题或知识点向大模型提问（带上下文） |
| 综合评价 | AI生成的学习报告 |
| 下载报告 | 支持下载批改结果报告 |

#### 4.2.4 学习分析

| 功能项 | 描述 |
|--------|------|
| 成绩趋势 | 折线图展示个人成绩变化曲线（近7次作业） |
| 知识点掌握 | 各知识点掌握进度条 |
| 薄弱环节 | AI诊断的学习薄弱点分析 |
| 学习路径 | 个性化学习路径推荐 |

#### 4.2.5 知识库

| 功能项 | 描述 |
|--------|------|
| 搜索筛选 | 按关键词搜索，按类型筛选（教师课件/教材资料/参考书目） |
| 统计概览 | 教师课件数、教材资料数、参考书目数 |
| 教师课件 | 课件卡片式展示（含渐变色封面、教师、课程、日期、格式标签） |
| 教材资料 | 资料列表表格（含类型、来源、大小、下载操作） |
| 推荐书目 | AI推荐的参考书目（含评分、作者、推荐理由） |

#### 4.2.6 错题本

| 功能项 | 描述 |
|--------|------|
| 统计概览 | 错题总数、已复习、待复习、掌握率 |
| 按错误原因分类 | 概念理解错误/计算错误/审题不清/代码实现错误，含AI错误分析 |
| 按知识点分类 | 树与二叉树/图论基础/排序算法/链表等，含掌握率进度条 |
| 查看详情 | 题目内容、来源、错误分析 |
| 重新练习 | 针对错题进行重新作答（含变式题生成） |
| 自适应练习 | 基于 RetryAgent 的动态难度调整练习模式 |
| 导出错题 | 支持导出错题集 |
| 科目筛选 | 按科目筛选错题 |

#### 4.2.7 知识点收藏

| 功能项 | 描述 |
|--------|------|
| 统计概览 | 收藏知识点数、关联错题数、已掌握数 |
| 收藏列表 | 知识点名称、掌握状态（需复习/已掌握）、来源题目及得分 |
| 知识点定位 | 教材/课件位置链接，方便快速查阅 |
| AI智能问答 | 页面顶部统一入口，可针对收藏的知识点向AI提问（带上下文） |
| 去练习 | 跳转到相关错题进行练习 |
| 章节筛选 | 按章节筛选收藏的知识点 |
| 查看记录 | 显示收藏时间和查看次数 |

### 4.3 智能体增强功能

#### 4.3.1 教师端智能增强

| 功能模块 | Agent | 描述 |
|----------|-------|------|
| 知识文档向量化 | VectorizationAgent | 上传 PDF/DOCX/TXT 后自动解析文本并构建 FAISS 向量索引，支持语义检索 |
| 批量自动批改 | AutoGradingAgent | 一键批量批改全班提交，AI 评分工作流逐份批改，生成汇总报告 |
| 抄袭检测 | PlagiarismAgent | 文本向量化 + 余弦相似度检测作业间抄袭，标记可疑提交对（可调阈值） |
| 学习预警 | EarlyWarningAgent | 监测 5 类风险信号，按班级/个人维度生成预警报告 |
| 学生画像 | StudentProfileAgent | 生成全班学生多维画像汇总，辅助精准教学决策 |
| 难度评估 | DifficultyAgent | 评估题目难度系数，支持加权评分计算 |

#### 4.3.2 学生端智能增强

| 功能模块 | Agent | 描述 |
|----------|-------|------|
| 智能辅导 | TutorAgent | 上下文感知 AI 助教，读取学生完整学习档案，实现因材施教的答疑解惑 |
| 智能出题 | QuestionGenerationAgent | 基于 RAG 知识库 + 错题历史，自动生成个性化练习题 |
| 个性化出题 | QuestionGenerationAgent | 基于错题记录生成同知识点变式题 |
| 错题再练习 | RetryAgent | 生成复习计划（每日/每周/自定义），变式题练习，自适应难度测试 |
| 学习画像 | StudentProfileAgent | 生成个人多维学习画像报告（成绩趋势/知识点掌握/学习风格/错误模式） |
| 个人预警 | EarlyWarningAgent | 学生可查看自己的学业预警状态 |

---

## 5. API 接口设计

### 5.1 API 总览

系统共提供 **70+ REST API 端点**，按模块分类如下：

| 模块 | 前缀 | 端点数 | 说明 |
|------|------|--------|------|
| 用户认证 | `/api/auth` `/api/login` | 4 | 登录、注册、Token 验证、用户信息 |
| 作业管理 | `/api/homeworks` `/api/courses` | 8 | CRUD + 课程管理 + 结果查询 + 文件上传/下载 |
| 作业提交 | `/api/submissions` | 3 | 提交、查询、详情 |
| 智能批改 | `/api/grading` | 5 | 同步/异步批改、解析、状态、加权评分 |
| AI 代理 | `/api/agent` | 2 | AI 对话、文本补全 |
| 文件解析 | `/api/parse` | 1 | 上传作业文件自动解析 |
| 教师端 | `/api/teacher/*` | 10 | 仪表盘/作业/提交/知识库/数据分析 |
| 学生端 | `/api/student/*` | 14 | 仪表盘/作业/提交/错题/收藏/分析/AI聊天/出题 |
| 知识库 | `/api/knowledge_points` `/api/teacher/knowledge` | 5 | 知识点CRUD + 知识文档管理 |

### 5.2 智能体专属 API

| 分组 | 端点 | Agent | 说明 |
|------|------|-------|------|
| 向量化 | `POST /api/teacher/knowledge/{doc}/vectorize-real` | VectorizationAgent | 执行文档向量化 |
| 向量化 | `GET /api/teacher/vectorization-stats` | VectorizationAgent | FAISS索引统计 |
| 自动批改 | `POST /api/teacher/batch-grade/{hw}` | AutoGradingAgent | 批量自动批改 |
| 自动批改 | `GET /api/teacher/batch-grade/{hw}/preview` | AutoGradingAgent | 预览待批改提交 |
| 抄袭检测 | `GET /api/teacher/plagiarism-check/{hw}` | PlagiarismAgent | 单作业抄袭检测 |
| 抄袭检测 | `GET /api/teacher/plagiarism-check-all` | PlagiarismAgent | 全量抄袭检测 |
| 学习预警 | `GET /api/teacher/early-warning/class/{class}` | EarlyWarningAgent | 班级预警汇总 |
| 学习预警 | `GET /api/teacher/early-warning/student/{id}` | EarlyWarningAgent | 个人预警详情 |
| 学习预警 | `GET /api/student/early-warning` | EarlyWarningAgent | 学生自查预警 |
| 智能辅导 | `POST /api/student/tutor-chat` | TutorAgent | 因材施教 AI 答疑 |
| 智能出题 | `POST /api/student/generate-questions-ai` | QuestionGenerationAgent | 基于知识点生成练习 |
| 智能出题 | `POST /api/student/generate-personalized-questions` | QuestionGenerationAgent | 基于错题生成变式题 |
| 错题练习 | `GET /api/student/retry-plan` | RetryAgent | 生成复习计划 |
| 错题练习 | `POST /api/student/retry-similar` | RetryAgent | 单题变式生成 |
| 错题练习 | `GET /api/student/retry-stats` | RetryAgent | 复习统计 |
| 错题练习 | `POST /api/student/adaptive-test` | RetryAgent | 自适应难度测试 |
| 学习画像 | `GET /api/student/profile` | StudentProfileAgent | 个人画像 |
| 学习画像 | `GET /api/teacher/profiles/class/{class}` | StudentProfileAgent | 班级画像汇总 |
| 辅导建议 | `GET /api/student/learning-advice` | TutorAgent | 学习建议 |
| 难度评估 | `POST /api/grading/difficulty-assessment` | DifficultyAgent | 题目难度评估 |
| 难度评估 | `POST /api/grading/weighted-score` | DifficultyAgent | 加权评分计算 |

### 5.3 预设题库 API

系统内置 **8 个数据结构知识分类** 的预设题库（约 40 道练习题），涵盖单选、简答等题型：

| 知识点 | 题目数 | 端点 |
|--------|--------|------|
| 栈 / 队列 / 排序 / 链表 / 二叉树 / 图 / 查找 / 哈希 | ~5题/类 | `POST /api/student/generate-questions` |

支持按知识点关键词匹配、按难度筛选（简单=单选为主 / 困难=含简答题）。

---

## 6. 非功能需求

### 6.1 性能要求

| 指标 | 要求 |
|------|------|
| 页面加载时间 | < 3秒 |
| AI批改响应时间 | < 10秒（同步）/ 异步轮询 |
| AI问答响应时间 | < 5秒 |
| 并发用户支持 | 100+ 用户 |
| 数据库查询 | < 500ms |
| 文档向量化 | < 30秒/文档 |
| 批量批改 | 支持异步任务队列，并发控制 max=3 |

### 6.2 安全要求

| 要求项 | 描述 |
|--------|------|
| 用户认证 | JWT Token认证机制（HS256） |
| 角色权限 | 教师/学生角色权限分离 |
| 数据加密 | HTTPS传输加密 |
| API安全 | 大模型API接口调用频率限制与鉴权 |
| Token验证 | 支持 URL 参数和 Header 两种方式传递 Token |

### 6.3 可用性要求

| 要求项 | 描述 |
|--------|------|
| 响应式设计 | 适配PC端浏览器（1280px+） |
| 界面设计 | 毛玻璃效果（Glassmorphism），现代教育科技风格 |
| 角色切换 | 教师端/学生端一键切换 |
| 侧边栏 | 可折叠/展开，节省屏幕空间 |
| 操作流程 | 清晰的功能导航，标签页组织 |
| 错误提示 | 友好的错误信息展示 |
| 异步体验 | 批改任务异步执行，进度实时反馈 |
| 离线支持 | Mock 模式支持无 API 密钥运行（降级体验） |

### 6.4 UI设计要求

| 要求项 | 描述 |
|--------|------|
| 主色调 | 深蓝/靛蓝为主色调，绿色为强调色 |
| 视觉效果 | 毛玻璃效果（backdrop-filter）、渐变背景 |
| 品牌标识 | 卡通花卷吉祥物图标 |
| 动画效果 | 页面切换淡入、卡片悬浮、按钮交互动画 |
| 内容区背景 | 柔和浅蓝色渐变底色 |
| 页面数量 | 20个 HTML 页面（教师5 + 学生7 + 通用8） |

---

## 7. 数据设计

### 7.1 核心数据实体

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│    用户     │     │    作业     │     │    题目     │
├─────────────┤     ├─────────────┤     ├─────────────┤
│ id          │     │ id          │     │ id          │
│ 用户名      │     │ 作业名称    │     │ 题目内容    │
│ 密码(加密)  │     │ 课程        │     │ 题型        │
│ 角色        │     │ 创建时间    │     │ 分值        │
│ 所属班级    │     │ 截止时间    │     │ 参考答案    │
│ 创建时间    │     │ 状态        │     │ 评分标准    │
│             │     │ 文件路径    │     │             │
│             │     │ 文件内容    │     │             │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           ▼
                    ┌─────────────┐     ┌─────────────┐
                    │   提交记录  │     │  批改结果   │
                    ├─────────────┤     ├─────────────┤
                    │ id          │     │ id          │
                    │ 学生ID      │     │ 提交记录ID  │
                    │ 作业ID      │     │ 题目ID      │
                    │ 提交时间    │     │ 得分        │
                    │ 提交方式    │     │ 错误分析    │
                    │ 文件路径    │     │ AI反馈      │
                    │ 状态        │     │ 知识点关联  │
                    └─────────────┘     └─────────────┘
                           │
       ┌───────────────────┼───────────────────┐
       ▼                   ▼                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  标准答案   │     │   错题本    │     │ 知识点收藏  │
├─────────────┤     ├─────────────┤     ├─────────────┤
│ id          │     │ id          │     │ id          │
│ 作业ID      │     │ 学生ID      │     │ 学生ID      │
│ 文件路径    │     │ 题目ID      │     │ 知识点名称  │
│ 上传时间    │     │ 错误原因    │     │ 教材位置    │
│ 文件格式    │     │ 收藏时间    │     │ 课件位置    │
└─────────────┘     │ 复习状态    │     │ 来源题目    │
                    └─────────────┘     │ 掌握状态    │
                                        │ 收藏时间    │
                                        └─────────────┘
```

### 7.2 数据存储要求

- 共 **10 个 JSON 数据文件**：users / courses / homework / submissions / grading_records / standards / knowledge / knowledge_docs / wrong_book / collections
- 所有数据可持久化存储（JSON 文件或 MySQL）
- 支持数据查询与统计
- 支持数据导出功能
- 知识点存储于 `knowledge.json`，知识文档元数据存储于 `knowledge_docs.json`，文件实体存储于 `knowledge_uploads/` 目录
- 知识库文档向量化存储（FAISS + SiliconFlow Embedding `BAAI/bge-large-zh-v1.5`）
- 标准答案文件存储与关联
- 删除知识文档时同步清理磁盘文件与数据记录
- 数据存储层支持单例模式，全局统一访问
- 预设题库（8 个知识分类，约 40 道题）内嵌于 main.py

---

## 8. 评估指标

### 8.1 批改准确性

| 指标 | 描述 |
|------|------|
| 评分一致性 | AI评分与人工评分的相关系数 |
| 错误识别率 | 正确识别答案错误的准确率 |
| 反馈质量 | 反馈内容的有效性评估 |
| 知识点关联准确率 | RAG检索的知识点与题目的匹配度 |

### 8.2 智能体性能

| 指标 | 描述 |
|------|------|
| 抄袭检测召回率 | 检测出的抄袭对占实际抄袭的比例 |
| 学习预警精准率 | 预警学生的实际风险匹配度 |
| 智能出题质量 | 生成题目的知识点覆盖度和难度匹配度 |
| 辅导回答相关性 | TutorAgent 回答与学生画像的关联度 |

### 8.3 系统性能

| 指标 | 描述 |
|------|------|
| 批改效率提升 | 相比人工批改的时间节省比例 |
| 响应时间 | 各功能模块的响应速度 |
| 系统稳定性 | 系统可用率 |
| AI问答准确率 | 大模型回答的准确性和相关性 |
| 异步任务吞吐量 | 批改任务队列处理能力 |

### 8.4 用户满意度

| 指标 | 描述 |
|------|------|
| 教师满意度 | 教师使用体验评分 |
| 学生满意度 | 学生使用体验评分 |
| 学习效果 | 学生成绩提升情况 |
| 知识点收藏使用率 | 学生使用知识点收藏功能的频率 |

---

## 9. 项目交付物

| 交付物 | 描述 |
|--------|------|
| 功能演示 | 完整系统功能演示视频/现场演示 |
| 后端功能代码 | FastAPI 主服务 (main.py) + 18个 Agent + 5个路由模块 + 4个工具模块 + 1个工作流 |
| 前端交互页面 | 20个 HTML 页面（SPA 单页应用） |
| 数据层代码 | DataStore 单例（10 类 JSON 管理）+ 可选 MySQL 连接 |
| 测试脚本 | 智能体单测脚本、数据生成脚本、修复工具 |
| 调研报告 | 用户需求调研与痛点分析报告 |
| PRD文档 | 产品需求文档（Markdown版） |

---

## 10. 项目评分标准

| 项目 | 分值 | 要求 |
|------|------|------|
| 调研报告 | 10分 | 完成调研报告，写清关键内容 |
| 后端功能代码 | 40分 | 逻辑正确，项目可成功正确运行（18个Agent + 70+ API） |
| 数据存储 | 15分 | 数据可持久化存储（10个JSON数据文件 + FAISS向量索引） |
| 前端交互页面 | 15分 | 界面完善，交互流畅（20个HTML页面） |
| 功能演示 | 10分 | 完整演示系统功能 |
| 评价指标 | 10分 | 设计合适的评价指标（含智能体性能指标） |
| **总计** | **100分** | |

---

## 11. 系统页面清单

### 11.1 教师端页面（5个）

| 页面 | 文件 | 说明 |
|------|------|------|
| 仪表盘 | `teacher/dashboard.html` | 统计概览、批改趋势、最近记录 |
| 作业管理 | `teacher/homework.html` | 作业列表、创建作业、状态管理、作业编辑 |
| 批改中心 | `teacher/grading.html` | AI批改、上传标准答案、设置评分标准、人工复核 |
| 知识库管理 | `teacher/knowledge.html` | 文档上传、向量化状态管理、检索测试 |
| 数据分析 | `teacher/analysis.html` | 成绩概览/知识点掌握/错题分析（标签页） |

### 11.2 学生端页面（7个）

| 页面 | 文件 | 说明 |
|------|------|------|
| 学习概览 | `student/overview.html` | 作业统计卡片、最近成绩、待办提醒 |
| 我的作业 | `student/homework.html` | 作业列表、在线作答/文档上传/图片上传 |
| 批改结果详情 | `student/result.html` | 逐题详情、标准答案、知识点关联、AI问答 |
| 学习分析 | `student/analysis.html` | 成绩趋势、知识点掌握、薄弱环节 |
| 知识库 | `student/knowledge.html` | 教师课件、教材资料、参考书目 |
| 错题本 | `student/wrongbook.html` | 按错误原因/知识点分类、重新练习、自适应练习 |
| 知识点收藏 | `student/collections.html` | 收藏管理、AI问答、去练习 |

### 11.3 通用页面（8个）

| 页面 | 文件 | 说明 |
|------|------|------|
| SPA主入口 | `index.html` | 单页应用主框架（角色切换、导航） |
| 仪表盘 | `dashboard.html` | 通用仪表盘 |
| 文件上传 | `upload.html` | 作业文件上传 |
| 批改结果 | `grading_result.html` | 批改结果展示 |
| AI分析 | `ai_analysis.html` | AI 分析展示 |
| AI对话 | `ai_chat.html` | AI 对话界面 |
| 关于页面 | `about.html` | 系统介绍 |
| 错题本 | `wrong_book.html` | 错题管理 |

---

## 附录

### A. 实验数据来源

- Mohler Dataset
- SCALEFeedback
- 自行收集数据

### B. 参考资料

- RAG技术文档
- LangGraph官方文档
- 千问 API 文档
- SiliconFlow Embedding 文档
- FAISS 向量检索文档
- 教育AI应用案例

### E. LLM 模型配置

系统采用 **双后端 LLM 架构**，通过 `LLM_BACKEND` 环境变量一键切换，所有 20+ Agent 自动适配，无需修改业务代码。

#### E.1 双后端架构设计

```
                  ┌──────────────────────────┐
                  │    LLM_BACKEND 开关       │
                  │  .env 中配置              │
                  └────────────┬─────────────┘
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                      ▼
  ┌─────────────────────┐              ┌─────────────────────┐
  │  vLLM 内网模式       │              │  云服务外网模式       │
  │  (LLM_BACKEND=vllm)  │              │  (LLM_BACKEND=cloud) │
  ├─────────────────────┤              ├─────────────────────┤
  │ 本地 vLLM 服务器      │              │ 千问云服务           │
  │ http://127.0.0.1:9002│              │ 阿里云百炼           │
  │ 模型: VLLM_MODEL_NAME │              │ QWEN_API_KEY          │
  │ 所有 Agent 共享同模型  │              │ 各 Agent 独立指定模型 │
  │ 无需外网 API Key      │              │                       │
  └─────────────────────┘              └─────────────────────┘
```

#### E.2 环境变量配置

| 变量 | 用途 | 示例值 |
|------|------|--------|
| `LLM_BACKEND` | 后端切换开关 | `vllm`（内网）/ `cloud` 或留空（外网） |
| `LLM_PROVIDER` | 云服务商选择（外网模式） | `qwen` |
| `LLM_DEFAULT_MODEL` | 默认模型（外网模式） | `qwen3.7-max` |
| `VLLM_BASE_URL` | vLLM 服务地址 | `http://127.0.0.1:9002/v1` |
| `VLLM_MODEL_NAME` | vLLM 部署的模型名 | `Qwen3-8B` |
| `VLLM_API_KEY` | vLLM API Key（占位符即可） | `sk-anything` |
| `VLLM_TEMPERATURE` | vLLM 推理温度 | `0.0` |

#### E.3 各 Agent 模型环境变量（外网模式生效）

| Agent | 环境变量 | 外网默认值 |
|-------|----------|-----------|
| Parser（作业解析） | `PARSER_MODEL` | `qwen3.7-max` |
| Grading（作业批改） | `GRADING_MODEL` | `qwen3.7-max` |
| Grading Knowledge（知识评分） | `GRADING_KNOWLEDGE_MODEL` | `qwen3.7-max` |
| Auto Grading（自动批改） | `AUTO_GRADING_MODEL` | `qwen3.7-max` |
| Auto Grading Fast（快速批改） | `AUTO_GRADING_FAST_MODEL` | `qwen3.7-max` |
| Retrieval（知识检索） | `RETRIEVAL_MODEL` | `qwen3.7-max` |
| Validation（批改校验） | `VALIDATION_MODEL` | `qwen3.7-max` |
| Output（报告输出） | `OUTPUT_MODEL` | `qwen3.7-max` |
| Analysis（错误分析） | `ANALYSIS_MODEL` | `qwen3.7-max` |
| Tutor（智能辅导） | `TUTOR_MODEL` | `qwen3.7-max` |
| Tutor Fast（快速辅导） | `TUTOR_FAST_MODEL` | `qwen3.7-max` |
| Recommendation（学习推荐） | `RECOMMENDATION_MODEL` | `qwen3.7-max` |
| Early Warning（学习预警） | `EARLY_WARNING_MODEL` | `qwen3.7-max` |
| Plagiarism（抄袭检测） | `PLAGIARISM_MODEL` | `qwen3.7-max` |
| Student Profile（学生画像） | `STUDENT_PROFILE_MODEL` | `qwen3.7-max` |
| Question Gen（智能出题） | `QUESTION_GEN_MODEL` | `qwen3.7-max` |
| Question Gen Fast（快速出题） | `QUESTION_GEN_FAST_MODEL` | `qwen3.7-max` |
| Retry（错题再练） | `RETRY_MODEL` | `qwen3.7-max` |
| Retry Fast（快速再练） | `RETRY_FAST_MODEL` | `qwen3.7-max` |
| Difficulty（难度评估） | `DIFFICULTY_MODEL` | `qwen3.7-max` |
| Vectorization（文档向量化） | `VECTORIZATION_MODEL` | `qwen3.7-max` |
| Supervisor（流程调度） | `SUPERVISOR_MODEL` | `qwen3.7-max` |

#### E.4 切换方式

```bash
# 内网学院服务器 → 修改 .env 中一行即可
LLM_BACKEND=vllm

# 外网 → 注释掉或改为 cloud，配合 LLM_PROVIDER 选择云服务商
# LLM_BACKEND=cloud
LLM_PROVIDER=qwen
```

**所有 20+ Agent 自动适配，无需修改任何业务代码。**

> **注意**：vLLM 模式下各 Agent 的模型环境变量（如 `PARSER_MODEL`）将被忽略，所有 Agent 统一使用 `VLLM_MODEL_NAME`。

Embedding 模型：**SiliconFlow BAAI/bge-large-zh-v1.5**（768维中文语义向量），用于 RAG 知识检索与抄袭检测。

### F. RAG 知识库

知识库位于 `science_datebase/` 目录，包含 11 个 JSON 文件（不含 `documents.json` 索引缓存），总计 **169 条知识数据**，覆盖管理科学学科领域：

| 分类 | 文件数 | 条数 | 内容 |
|------|--------|------|------|
| 行业动态 → 市场需求数据 | 1 | 1 | 管科岗位招聘需求 |
| 行业动态 → 前沿政策资讯 | 1 | 14 | 官方公开报告 |
| 行业动态 → 行业实践数据 | 1 | 12 | 行业协会报告 |
| 学科基础 → 经典理论与模型 | 1 | 13 | 供应链/决策树等 |
| 学科基础 → 教学案例资源 | 1 | 6 | 企业管理案例 |
| 学科基础 → 课程核心知识 | 3 | 101 | 授课PPT(64)+案例文档(36)+课程大纲(1) |
| 应用支撑 → 实践项目数据 | 1 | 5 | 综合实践项目 |
| 应用支撑 → 检索增强语料库 | 2 | 17 | SSRN论文(13)+技术手册(4) |
| **合计** | **11** | **169** | |

知识库通过 FAISS 构建向量索引（`science_datebase/science_datebase.index`），支持增量更新与语义相似度检索。Embedding 模型：SiliconFlow BAAI/bge-large-zh-v1.5（768维）。

### C. 更新记录

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| V1.0 | 2026-05 | 初始版本 |
| V2.0 | 2026-05 | 新增：标准答案上传、评分标准设置、AI智能问答、知识点关联与收藏、错题分析标签页、多方式作业提交、错题本、知识库 |
| V3.0 | 2026-05 | 重构：SPA单页应用架构、侧边栏折叠功能、上下文感知AI问答、完善的API接口、Mock模式支持 |
| V3.1 | 2026-05 | 修复：知识库管理删除按钮不生效、上传后文档不在列表显示。新增KnowledgeDoc数据模型与knowledge_docs.json持久化存储，完善知识文档CRUD接口 |
| **V4.0** | **2026-05** | **重大更新：18个多智能体协同架构。新增9个扩展Agent（文档向量化/智能出题/自动批改/智能辅导/抄袭检测/学生画像/学习预警/错题练习/难度评估）。引入千问多模型分层调度、SiliconFlow Embedding向量检索。8步LangGraph批改流水线（同步+异步）。70+ REST API端点。预设题库（8类40题）。异步任务队列。10个JSON数据实体。20个HTML前端页面。** |
| **V4.1** | **2026-05** | **前端完善：修复教师端导航断裂（main.py路由改为FileResponse）。CSS主题统一为绿色（12页：教师5页+学生7页）。作业管理题目动态编辑（questions字段不再硬编码、created_by改为实际用户名）。知识库管理上传实时对接API、编辑功能实现完整模态框。抄袭检测可视化（grading.html弹窗展示相似度进度条/风险等级统计/dashboard.html内联汇总）。学业预警面板完善（成绩预警/待批改/逾期分类）。数据导出功能（analysis.html文本+CSV、homework.html CSV、knowledge.html CSV）。** |
| **V4.2** | **2026-05** | **教师端↔学生端文件互通：新增3个文件下载API（知识文档下载 + 标准答案下载 + 学生文件提交）。学生端知识库新增"教师课件&资料"板块。学生端作业提交支持在线作答/文件上传双模式切换。学生端批改结果页新增标准答案查看/下载、批改报告下载。Submission模型增加 file_path/file_type 字段。VectorizationAgent 增加进度追踪。D-7/D-13/D-14 完成。** |
| **V4.3** | **2026-05** | **science_datebase 数据全面驱动：RAG 文档表示改回按 JSON 条目独立索引。新增6个 RAG API。学生端 knowledge.html 知识库页全面 RAG 化。系统前端从模拟数学题库完整迁移到管理科学知识库。** |
| **V4.4** | **2026-05** | **学科迁移：全班学生数据从"计算机科学"全面迁移到"管理科学"。覆盖 12 个文件。** |
| **V4.5** | **2026-05** | **5项未完成事项补齐：①用户设置偏好持久化（UserSettings/GET PUT /api/settings）、②学生做题增强（草稿/倒计时/全屏/富文本）、③题库主题迁移（管理科学8类40题）、④日志完善（logging+中间件请求追踪）。** |
| **V5.0** | **2026-05** | **全部完成！D-6 MySQL 数据库支持（11张表、JSON/MySQL双模切换、一键迁移）；D-18 移动端响应式适配（3层断点、汉堡菜单、44px触控）。19/19 事项全部完成。** |
| **V5.1** | **2026-05** | **AI批改模式完善 + 批改中心数据同步修复：①AI批改模式功能（全自动/半自动/仅AI辅助三种模式选择器、作业列表彩色徽章、批改面板模式指示条）；②批改中心待批改数同步修复。** |
| **V5.2** | **2026-06** | **端到端测试通过 + 功能完善：①轮询通知系统上线（统一 /api/poll/counts 端点，教师端感知新提交+学生端感知新作业和批改完成，5个前端页面30s轮询+Toast通知+visibilitychange暂停/恢复）；②文件题目上传功能（教师端作业创建页支持PDF/DOCX文件点击+拖拽上传、自动解析题目填充）；③学生作业列表显示批改模式标签和班级名（class_name字段返回、三种模式图标+悬停说明）；④移除旧.doc格式支持（全端仅保留.docx，旧版二进制.doc无法被python-docx正确解析）。端到端测试 50/50 全通过。** |
| **V5.3** | **2026-06** | **知识点收藏AI出题 + 作业答题修复 + 批改中心完善：①知识点收藏"AI自动生成题目"改为调用千问大模型生成5道题（3单选+2简答），选完答案自动显示正确答案和解析；②"我的作业"下一题按钮无响应修复（hwData解包问题）；③批改中心杨十五答案生成实际内容、每题50分共2题；④AI复查改为调用千问大模型；⑤保存批改后左侧状态自动改为已批改并显示分数。** |
| **V5.4** | **2026-06** | **作业原始文件上传下载互通：①Homework模型新增file_path字段保存原始文件路径；②新增POST /api/homeworks/upload-file（教师上传原始文件保存到uploads/目录）；③新增GET /api/homeworks/{id}/download-file（学生端下载原始文件）；④作答弹窗"下载完整题目"优先下载教师上传的原始文件，无原始文件时降级为TXT导出；⑤学生端作业卡片显示"下载题目文件"按钮。** |
| **V5.41** | **2026-06** | **大模型双后端兼容改造（D-23 完成）：①新增 LLM_BACKEND 双后端架构，支持 vLLM 学院内网本地部署（Qwen3-8B） + 千问云服务（阿里云百炼）无缝切换；②LLMClient 重构为双模式初始化（_init_vllm / _init_cloud），vLLM 模式下所有 Agent 统一使用 VLLM_MODEL_NAME，云服务模式下各 Agent 独立指定模型；③清理 DeepSeek/OpenAI 遗留代码和配置，统一为千问双后端架构；④20+ Agent 无需修改代码即可零成本切换后端。** |

| **V5.42** | **2026年06月** | **15 节点双段工作流 + Supervisor 动态路由区落地（D-24 完成）**：①supervisor_router 节点按GradingState 状态字段缺失度动态决策下一步；②5 节点后段（early_warning / student_profile / retry_plan / question_gen / tutor_advice）支持跳过/重入/扩展；③plagiarism 节点新增全对时 skip_analyze 优化分支；④run_grading_workflow_supervised 入口实现 query 驱动的 18 Agent 智能分发（覆盖 vectorize_document / batch_grade_homework 离线入口与单 Agent 直调）；⑤supervisor.py 增强：STATE_ROUTING_RULES 与 workflow node name 对齐，新增 ParamsResolver 自动参数装配、chat_loop 多轮对话、export_schema / health_check 工具方法。** |

| **V5.42** | **2026年06月** | **15 节点双段工作流 + Supervisor 动态路由区落地（D-24 完成）**

### D. 未完成事项

| 编号 | 事项 | 优先级 | 状态 | 说明 |
|------|------|--------|------|------|
| D-1 | 知识文档向量化功能 | 高 | ✅ 已完成 | VectorizationAgent 已实现 PDF/DOCX/TXT 解析 + FAISS 索引构建 |
| D-2 | RAG知识检索测试 | 高 | ✅ 已完成 | RAGRetriever 已集成 FAISS + SiliconFlow Embedding，语义搜索可用 |
| D-3 | AI智能问答-真实模型接入 | 高 | ✅ 已完成 | LLMClient 已接入千问大模型 API（阿里云百炼 + vLLM 本地部署） |
| D-4 | 多题型智能批改-真实模型接入 | 高 | ✅ 已完成 | 15 节点 LangGraph 双段工作流（V5.42 升级）+ AutoGradingAgent |
| D-5 | 数据导出功能 | 中 | ✅ 已完成 | analysis.html 文本/CSV导出、homework.html CSV导出 |
| D-6 | MySQL数据库支持 | 低 | ✅ 已完成 | JSON/MySQL双模切换，一键迁移工具 |
| D-7 | 标准答案上传后的自动评分 | 中 | ✅ 已完成 | upload-and-grade API + 前端集成 |
| D-8 | 学生端错题复习/再练习 | 中 | ✅ 已完成 | RetryAgent 复习计划、变式题、自适应测试 |
| D-9 | 系统监控与日志完善 | 低 | ✅ 已完成 | logging模块 + 请求追踪中间件 |
| D-10 | 前端集成智能体功能 | 高 | ✅ 已完成 | 查重可视化、学业预警面板、知识文档上传/编辑 |
| D-11 | 抄袭检测报告可视化 | 中 | ✅ 已完成 | grading.html弹窗、dashboard.html汇总 |
| D-12 | 学习预警通知推送 | 中 | ✅ 已完成 | 预警面板、学生端自查 |
| D-13 | 知识文档向量化进度推送 | 低 | ✅ 已完成 | VectorizationAgent 进度追踪 + 前端轮询 |
| D-14 | 教师-学生文件共享互通 | 高 | ✅ 已完成 | 知识文档下载、标准答案下载、学生文件提交、作业原始文件上传下载（V5.4增强） |
| D-15 | 教师端系统设置/偏好保存 | 高 | ✅ 已完成 | UserSettings 数据模型、GET/PUT /api/settings |
| D-16 | 学生端个人设置/学习偏好保存 | 高 | ✅ 已完成 | 复用 UserSettings 模型 |
| D-17 | 学生端做题页面增强 | 中 | ✅ 已完成 | 草稿自动保存、倒计时、全屏、富文本 |
| D-18 | 移动端适配 | 中 | ✅ 已完成 | responsive.css 3层断点、20个HTML全注入 |
| D-19 | 预设题库主题迁移 | 中 | ✅ 已完成 | 管理科学8类40题 |
| D-20 | 轮询通知系统 | 高 | ✅ 已完成 | **V5.2新增**：/api/poll/counts、5页面30s轮询、Toast通知 |
| D-21 | 文件题目解析上传 | 中 | ✅ 已完成 | **V5.2新增**：点击+拖拽上传、PDF/DOCX自动解析 |
| **D-22** | **师生互动/即时通讯** | **高** | **❌ 未实现** | 教师端与学生端之间缺乏实时沟通渠道。需实现：站内消息系统、批改反馈私信、群发通知、未读提醒 |
| **D-23** | **大模型双后端兼容（千问 + vLLM）** | **高** | **✅ 已完成 (V5.41)** | 已实现双后端 LLM 架构：支持 vLLM 学院内网（Qwen3-8B）+ 千问云服务（阿里云百炼），通过 `LLM_BACKEND` 一键切换，20+ Agent 自动适配 |
| **D-24** | **Supervisor 中央调度模式** | **高** | **✅ 已完成 (V5.42)** | SupervisorAgent + 5 种调度能力（关键词/LLM/ParamsResolver/chat_loop/状态路由）+ LangGraph 集成（supervisor_router 节点 + SupervisorStateRouter 条件边） |

### D.2 完成率统计

| 状态 | 数量 | 占比 |
|------|------|------|
| ✅ 已完成 | **22** | **95.7%** |
| ❌ 未实现 | 1（D-22） | 4.3% |
| **总计** | **23** | **100%** |

> **📊 22/23 完成（V5.42）**。V5.41 大模型双后端兼容（vLLM 内网 Qwen3-8B + 千问云服务 阿里云百炼）。V5.42 15 节点工作流 + Supervisor 中央调度。**剩余 D-22 师生互动/即时通讯 待实现**。下一阶段可拓展方向：师生互通闭环（基于 /api/poll/counts 通知字段扩展双向消息）

---

*文档结束*