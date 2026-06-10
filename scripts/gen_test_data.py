"""
生成完整测试数据（管理科学主题 V6.0）：
- 用户：studentlist.txt 的10个学生 + 2个老师
- 作业：4份管理科学作业（覆盖8大分类）
- 提交：所有学生对4份作业的提交记录（含已批改和待批改）
- 课程：3门管理科学相关课程
"""
import json
import hashlib
import os
import sys
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

def md5(s):
    return hashlib.md5(s.encode()).hexdigest()

# ==================== 1. 用户数据 ====================
users = [
    {"user_id": "teacher1", "username": "张老师", "password": md5("123456"), "role": "teacher", "class_name": "管理科学2301班"},
    {"user_id": "teacher2", "username": "李老师", "password": md5("123456"), "role": "teacher", "class_name": "管理科学2302班"},
    # 管理科学2301班
    {"user_id": "stu_zhangsan",  "username": "张三",  "password": md5("123456"), "role": "student", "class_name": "管理科学2301班"},
    {"user_id": "stu_lisi",      "username": "李四",  "password": md5("123456"), "role": "student", "class_name": "管理科学2301班"},
    {"user_id": "stu_wangwu",    "username": "王五",  "password": md5("123456"), "role": "student", "class_name": "管理科学2301班"},
    {"user_id": "stu_yangshiwu", "username": "杨十五","password": md5("123456"), "role": "student", "class_name": "管理科学2301班"},
    {"user_id": "stu_lidong",    "username": "李东",  "password": md5("123456"), "role": "student", "class_name": "管理科学2301班"},
    # 管理科学2302班
    {"user_id": "stu_lili",      "username": "李丽",  "password": md5("123456"), "role": "student", "class_name": "管理科学2302班"},
    {"user_id": "stu_fuxian",    "username": "付先",  "password": md5("123456"), "role": "student", "class_name": "管理科学2302班"},
    {"user_id": "stu_shengyu",   "username": "盛誉",  "password": md5("123456"), "role": "student", "class_name": "管理科学2302班"},
    {"user_id": "stu_wangliang", "username": "王亮",  "password": md5("123456"), "role": "student", "class_name": "管理科学2302班"},
    {"user_id": "stu_wangxiao",  "username": "王小",  "password": md5("123456"), "role": "student", "class_name": "管理科学2302班"},
]

with open(os.path.join(DATA_DIR, "users.json"), "w", encoding="utf-8") as f:
    json.dump(users, f, ensure_ascii=False, indent=2)
print(f"[OK] users.json: {len(users)} users")

# ==================== 2. 作业数据（管理科学） ====================
homeworks = [
    # hw001: 管理学基础 + 组织行为学（2301班）
    {
        "homework_id": "hw001",
        "title": "管理学基础与组织行为学单元测试",
        "subject": "管理科学",
        "description": "本次作业涵盖管理学基础知识、科学管理理论、组织行为学核心概念，包含选择题和简答题。",
        "questions": [
            {"question_id": "q1", "type": "single", "content": "以下哪位学者被称为「科学管理之父」？",
             "options": ["A. 亨利·法约尔", "B. 弗雷德里克·泰勒", "C. 马克斯·韦伯", "D. 彼得·德鲁克"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q2", "type": "single", "content": "管理学中的「管理的四大职能」不包括以下哪项？",
             "options": ["A. 计划", "B. 组织", "C. 营销", "D. 控制"],
             "score": 10, "correct_answer": "C"},
            {"question_id": "q3", "type": "single", "content": "马斯洛需求层次理论中，最高层次的需求是？",
             "options": ["A. 安全需求", "B. 尊重需求", "C. 社交需求", "D. 自我实现需求"],
             "score": 10, "correct_answer": "D"},
            {"question_id": "q4", "type": "essay", "content": "请阐述泰勒科学管理理论的核心思想和主要内容。", "score": 20,
             "correct_answer": "泰勒科学管理理论的核心是通过科学方法提高劳动生产率。主要内容包括：工作定额原理、标准化原理、能力与工作相适应、差别计件工资制、计划职能与执行职能分离。"},
            {"question_id": "q5", "type": "essay", "content": "请比较正式组织与非正式组织的特征和作用。", "score": 15,
             "correct_answer": "正式组织有明确目标、结构和制度，通过正式权力链协调行为，追求效率。非正式组织自发形成，以情感和兴趣为纽带。管理者应引导非正式组织发挥积极作用。"},
        ],
        "max_score": 65, "deadline": "2026-06-15", "status": "active",
        "created_by": "teacher1", "created_at": "2026-05-28",
        "course_id": "course001", "chapter_id": "ch001", "section_id": "sec001",
        "class_id": "class_ms2301", "ai_mode": "semi_auto"
    },
    # hw002: 决策理论 + 战略管理（2301班）
    {
        "homework_id": "hw002",
        "title": "决策理论与战略管理综合测试",
        "subject": "管理科学",
        "description": "涵盖决策分析方法、波特竞争战略、SWOT/PEST分析等核心内容。",
        "questions": [
            {"question_id": "q1", "type": "single", "content": "在不确定型决策中，最悲观的决策准则是？",
             "options": ["A. 乐观准则（大中取大）", "B. 悲观准则（小中取大）", "C. 最小后悔值准则", "D. 等概率准则"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q2", "type": "single", "content": "西蒙提出的「有限理性」决策模型认为，决策者追求的是？",
             "options": ["A. 最优方案", "B. 最满意方案", "C. 风险最小方案", "D. 收益最大方案"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q3", "type": "single", "content": "波特五力模型不包括以下哪一力？",
             "options": ["A. 供应商议价能力", "B. 政府政策影响", "C. 潜在进入者威胁", "D. 替代品威胁"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q4", "type": "essay", "content": "请详细解释波特的三种通用竞争战略（成本领先、差异化、集中化）。", "score": 20,
             "correct_answer": "成本领先战略通过规模经济、成本控制使企业价格低于竞争对手。差异化战略通过独特价值让消费者溢价购买。集中化战略聚焦特定市场。企业应避免「夹在中间」。"},
            {"question_id": "q5", "type": "essay", "content": "某企业拟投资一个项目，有三种方案可选：A方案收益确定500万；B方案有70%概率收益800万、30%概率收益200万；C方案有50%概率收益1200万、50%概率收益0。请用期望值法决策。", "score": 15,
             "correct_answer": "A=500万 B=620万 C=600万 选择B方案"},
        ],
        "max_score": 65, "deadline": "2026-06-10", "status": "active",
        "created_by": "teacher1", "created_at": "2026-05-26",
        "course_id": "course001", "chapter_id": "ch002", "section_id": "sec003",
        "class_id": "class_ms2301", "ai_mode": "semi_auto"
    },
    # hw003: 人力资源管理 + 市场营销（2302班）
    {
        "homework_id": "hw003",
        "title": "人力资源与市场营销专题测试",
        "subject": "管理科学",
        "description": "涵盖人员培训、绩效考核、KPI方法、4P营销组合、STP战略等内容。",
        "questions": [
            {"question_id": "q1", "type": "single", "content": "人力资源规划的第一步是？",
             "options": ["A. 人力资源供给预测", "B. 人力资源需求预测", "C. 制定招聘计划", "D. 人力资源现状盘点"],
             "score": 10, "correct_answer": "D"},
            {"question_id": "q2", "type": "single", "content": "KPI（关键绩效指标）考核方法的核心思想是？",
             "options": ["A. 全面评价员工所有表现", "B. 聚焦影响企业成功的关键因素", "C. 由同事相互评价", "D. 只看最终结果不考虑过程"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q3", "type": "single", "content": "4P营销组合理论不包括以下哪项？",
             "options": ["A. 产品（Product）", "B. 价格（Price）", "C. 人员（People）", "D. 渠道（Place）"],
             "score": 10, "correct_answer": "C"},
            {"question_id": "q4", "type": "essay", "content": "请阐述360度绩效考核法的优缺点。", "score": 20,
             "correct_answer": "优点：多角度反馈、增强自我认知、促进团队沟通。缺点：实施成本高、可能成为人缘测试、匿名性不足导致报复。"},
            {"question_id": "q5", "type": "essay", "content": "请阐述STP营销战略的三个步骤及其意义。", "score": 15,
             "correct_answer": "S市场细分 T目标市场选择 P市场定位。STP是现代营销战略的核心，确保企业聚焦最有价值的客户群体。"},
        ],
        "max_score": 65, "deadline": "2026-06-12", "status": "active",
        "created_by": "teacher2", "created_at": "2026-05-27",
        "course_id": "course002", "chapter_id": "ch003", "section_id": "sec005",
        "class_id": "class_ms2302", "ai_mode": "semi_auto"
    },
    # hw004: 运营管理 + 财务管理（2302班）
    {
        "homework_id": "hw004",
        "title": "运营管理与财务管理综合测试",
        "subject": "管理科学",
        "description": "涵盖精益生产、EOQ模型、TQM质量管理、NPV/IRR投资决策、杜邦分析法等核心内容。",
        "questions": [
            {"question_id": "q1", "type": "single", "content": "精益生产的核心目标是？",
             "options": ["A. 最大化库存", "B. 消除一切浪费", "C. 提高员工满意度", "D. 增加产品种类"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q2", "type": "single", "content": "企业财务管理的核心目标是？",
             "options": ["A. 利润最大化", "B. 收入最大化", "C. 股东财富最大化", "D. 市场份额最大化"],
             "score": 10, "correct_answer": "C"},
            {"question_id": "q3", "type": "single", "content": "杜邦分析法中，ROE被分解为哪三个因素的乘积？",
             "options": ["A. 毛利率×周转率×杠杆率", "B. 净利率×资产周转率×权益乘数", "C. 毛利率×负债率×周转率", "D. 营业利润率×存货周转率×资产负债率"],
             "score": 10, "correct_answer": "B"},
            {"question_id": "q4", "type": "essay", "content": "请简述全面质量管理（TQM）的核心原则和实施要点。", "score": 20,
             "correct_answer": "以顾客为中心、全员参与、持续改进（PDCA）、过程管理、基于事实决策。实施要点：建立质量文化、导入质量工具、设立质量目标。"},
            {"question_id": "q5", "type": "essay", "content": "请分析财务杠杆的双刃剑效应。", "score": 15,
             "correct_answer": "正面：资产报酬率高于债务利息率时提升ROE。负面：低于利息率时侵蚀收益，增加财务风险。适度负债优化资本结构，过度负债带来财务危机。"},
        ],
        "max_score": 65, "deadline": "2026-06-08", "status": "active",
        "created_by": "teacher2", "created_at": "2026-05-25",
        "course_id": "course002", "chapter_id": "ch004", "section_id": "sec007",
        "class_id": "class_ms2302", "ai_mode": "semi_auto"
    },
]

with open(os.path.join(DATA_DIR, "homework.json"), "w", encoding="utf-8") as f:
    json.dump(homeworks, f, ensure_ascii=False, indent=2)
print(f"[OK] homework.json: {len(homeworks)} homeworks")

# ==================== 3. 提交数据 ====================
ms2301_students = ["stu_zhangsan", "stu_lisi", "stu_wangwu", "stu_yangshiwu", "stu_lidong"]
ms2302_students = ["stu_lili", "stu_fuxian", "stu_shengyu", "stu_wangliang", "stu_wangxiao"]

# ---- hw001 管理科学基础（2301班） ----
hw001_answers = {
    "stu_zhangsan": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "D"},
            {"question_id": "q4", "answer": "泰勒科学管理理论的核心是通过科学方法提高劳动生产率。主要内容包括：工作定额原理（制定合理的日工作量）、标准化原理（工具和操作方法标准化）、能力与工作相适应（工人选择与培训）、差别计件工资制（按完成定额情况支付工资）、计划职能与执行职能分离。该理论开创了现代管理学的先河。"},
            {"question_id": "q5", "answer": "正式组织有明确的目标、结构和制度，通过正式权力链协调成员行为，追求效率最大化。非正式组织自发形成，以情感和共同兴趣为纽带，满足成员的社交需求。管理者应该认识到非正式组织的存在，引导其发挥积极作用，如促进信息沟通和增强团队凝聚力。"},
        ],
        "status": "graded", "score": 62, "feedback": "回答完整，理论知识扎实，简答题表述清晰。",
        "ai_analysis": "管理学基础理论掌握牢固，对泰勒科学管理和组织理论理解深入。"
    },
    "stu_lisi": {
        "answers": [
            {"question_id": "q1", "answer": "A"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "D"},
            {"question_id": "q4", "answer": "泰勒是科学管理之父，他的理论主要是提高工作效率，让工人做得更快。"},
            {"question_id": "q5", "answer": "正式组织是公司定的，非正式组织是大家自己形成的小团体。"},
        ],
        "status": "graded", "score": 28, "feedback": "第1题选错（法约尔≠科学管理之父），简答题内容过于简略。",
        "ai_analysis": "基本概念混淆（混淆了泰勒与法约尔），简答题需要更系统的阐述。"
    },
    "stu_wangwu": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "D"},
            {"question_id": "q4", "answer": "科学管理强调用科学方法代替经验管理，包括制定标准化的操作流程、科学地选拔和培训工人、实行差别计件工资制度等。"},
            {"question_id": "q5", "answer": "正式组织有明确的规章制度，非正式组织基于人际关系自发形成。两者并存于企业中，管理者要利用非正式组织的正面效应。"},
        ],
        "status": "graded", "score": 48, "feedback": "选择题全对，简答题回答较好但不够全面。",
        "ai_analysis": "基础概念掌握良好，但简答论述的深度还有提升空间。"
    },
    "stu_yangshiwu": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "A"},
            {"question_id": "q4", "answer": "泰勒提出了科学管理理论，他认为应该用科学的方法来管理工人，提高生产效率。"},
            {"question_id": "q5", "answer": "正式组织和非正式组织的区别在于前者是官方设立的，后者是员工自发形成的。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
    "stu_lidong": {
        "answers": [
            {"question_id": "q1", "answer": "C"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "D"},
            {"question_id": "q4", "answer": "不是很清楚科学管理的具体内容。"},
            {"question_id": "q5", "answer": "正式组织就是公司的架构，非正式组织就是同事关系。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
}

# ---- hw002 决策与战略（2301班） ----
hw002_answers = {
    "stu_zhangsan": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "波特提出三种通用竞争战略：1）成本领先战略——通过规模经济、技术改进和成本控制，使企业总成本低于竞争对手，以低价获取市场份额，如沃尔玛。2）差异化战略——通过独特的产品设计、品牌形象或服务，使消费者愿意支付溢价，如苹果公司。3）集中化战略——聚焦特定细分市场或地域，在窄市场上实现成本领先或差异化。企业应避免「夹在中间」——没有明确战略定位。"},
            {"question_id": "q5", "answer": "A方案确定收益500万。B方案期望值=0.7×800+0.3×200=560+60=620万。C方案期望值=0.5×1200+0.5×0=600万。比较：620>600>500，因此选择B方案。"},
        ],
        "status": "graded", "score": 63, "feedback": "答题完整准确，期望值计算正确，战略分析全面。",
        "ai_analysis": "决策分析和战略管理知识扎实，能用实际案例说明理论。"
    },
    "stu_lisi": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "A"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "成本领先就是打价格战，差异化就是做高端产品。"},
            {"question_id": "q5", "answer": "B方案期望收益=800×0.7+200×0.3=620万，选B。"},
        ],
        "status": "graded", "score": 32, "feedback": "第2题选错（混淆了最优与最满意），简答题过于简化。",
        "ai_analysis": "能进行基本期望值计算，但决策理论和战略理论的深度不足。"
    },
    "stu_wangwu": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "成本领先战略是通过大规模生产降低成本来获得竞争优势。差异化战略通过独特的产品特性来吸引顾客。集中化是专注特定市场。"},
            {"question_id": "q5", "answer": "B方案的期望值是800×0.7+200×0.3=620万，是最高的，选B。"},
        ],
        "status": "graded", "score": 52, "feedback": "选择题正确，简答题基本正确但不够详细。",
        "ai_analysis": "战略管理概念掌握较好，决策计算正确，但论述不够深入。"
    },
    "stu_yangshiwu": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "A"},
            {"question_id": "q4", "answer": "波特五力模型用于分析行业竞争，三种竞争战略是成本领先、差异化和集中化。"},
            {"question_id": "q5", "answer": "用期望值计算后选择B方案。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
    "stu_lidong": {
        "answers": [
            {"question_id": "q1", "answer": "A"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "C"},
            {"question_id": "q4", "answer": "波特理论分析了行业竞争格局。"},
            {"question_id": "q5", "answer": "选收益最大的C方案。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
}

# ---- hw003 人力资源与营销（2302班） ----
hw003_answers = {
    "stu_lili": {
        "answers": [
            {"question_id": "q1", "answer": "D"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "C"},
            {"question_id": "q4", "answer": "360度绩效考核法的优点包括：1）多角度反馈更全面客观（来自上级、同事、下属、客户和自评）；2）增强员工的自我认知和发展动力；3）促进团队沟通和文化建设。缺点包括：1）实施成本高、耗时长；2）可能成为「人缘测试」而非真实能力评估；3）匿名性不足时可能导致报复或虚假反馈；4）反馈信息过多可能让员工困惑。适用于组织发展阶段和人才培养场景。"},
            {"question_id": "q5", "answer": "STP营销战略包含三个步骤：S（市场细分）——按地理、人口、心理、行为等变量将市场划分为子市场，发现不同消费群体需求差异；T（目标市场选择）——评估各细分市场吸引力，结合企业资源选择目标市场；P（市场定位）——为目标市场设计独特价值主张，在消费者心目中形成差异化印象。STP确保企业将有限资源聚焦于最有价值的客户群体。"},
        ],
        "status": "graded", "score": 61, "feedback": "非常优秀！理论和应用分析都很到位。",
        "ai_analysis": "人力资源管理和市场营销知识体系完整，分析逻辑清晰。"
    },
    "stu_fuxian": {
        "answers": [
            {"question_id": "q1", "answer": "D"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "C"},
            {"question_id": "q4", "answer": "360度考核就是让周围的人都给你打分，比较全面但也有可能不公平。"},
            {"question_id": "q5", "answer": "STP是市场细分、目标市场和定位的缩写，是营销的基本框架。"},
        ],
        "status": "graded", "score": 38, "feedback": "简答题过于口语化，缺少专业理论的系统阐述。",
        "ai_analysis": "基本概念了解但表达能力不足，需要练习专业论述。"
    },
    "stu_shengyu": {
        "answers": [
            {"question_id": "q1", "answer": "D"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "C"},
            {"question_id": "q4", "answer": "360度考核从多角度评价员工，有助于全面了解员工表现，但也存在主观性较强的问题。"},
            {"question_id": "q5", "answer": "STP战略通过细分市场、选择目标市场、确定市场定位三个步骤，帮助企业制定有效的营销策略。"},
        ],
        "status": "graded", "score": 48, "feedback": "回答正确但缺乏深度，需要更多具体细节。",
        "ai_analysis": "基本理论掌握正确，但案例分析能力有待提升。"
    },
    "stu_wangliang": {
        "answers": [
            {"question_id": "q1", "answer": "C"}, {"question_id": "q2", "answer": "A"},
            {"question_id": "q3", "answer": "C"},
            {"question_id": "q4", "answer": "绩效考核很重要，可以帮助公司了解员工表现。"},
            {"question_id": "q5", "answer": "STP是营销的重要理论。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
    "stu_wangxiao": {
        "answers": [
            {"question_id": "q1", "answer": "D"}, {"question_id": "q2", "answer": "B"},
            {"question_id": "q3", "answer": "A"},
            {"question_id": "q4", "answer": "考核方法有很多种，360度是其中之一。"},
            {"question_id": "q5", "answer": "市场细分、目标市场、定位是营销的三个核心环节。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
}

# ---- hw004 运营与财务（2302班） ----
hw004_answers = {
    "stu_lili": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "全面质量管理（TQM）的核心原则包括：1）以顾客为中心——质量由顾客定义；2）全员参与——从高层到一线员工都参与质量改进；3）持续改进——通过PDCA循环不断优化；4）过程管理——将工作视为相互关联的过程；5）基于事实的决策——用数据和统计方法驱动决策。实施要点：建立质量文化、导入质量工具（鱼骨图、控制图等）、设立质量目标、建立供应商合作关系。"},
            {"question_id": "q5", "answer": "财务杠杆具有双刃剑效应：正面效应——当企业资产报酬率高于债务利息率时，借入资金创造超额收益，提升股东回报率，发挥「以小博大」的杠杆效应。负面效应——当资产报酬率低于债务利息率时，债务侵蚀股东收益；固定付息压力增加财务风险，经济下行时可能导致资金链断裂。企业应保持适度负债，优化资本结构。"},
        ],
        "status": "graded", "score": 60, "feedback": "回答完整，理论联系实际，分析深入。",
        "ai_analysis": "运营管理和财务管理理论扎实，对TQM和财务杠杆理解深入。"
    },
    "stu_fuxian": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "A"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "TQM是企业全面质量管理，要求所有部门都参与质量控制。"},
            {"question_id": "q5", "answer": "财务杠杆就是用借钱来赚钱，好处是可以放大收益，坏处是风险大。"},
        ],
        "status": "graded", "score": 32, "feedback": "第2题选错（利润最大化≠股东财富最大化），简答过于简略。",
        "ai_analysis": "基础概念不够准确，容易混淆利润最大化与财富最大化的区别。"
    },
    "stu_shengyu": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "A"},
            {"question_id": "q4", "answer": "全面质量管理强调以客户为导向，持续改进质量水平，需要全员参与。"},
            {"question_id": "q5", "answer": "财务杠杆用债务资金放大投资回报，但也会增加企业的偿债风险。"},
        ],
        "status": "graded", "score": 40, "feedback": "第3题选错，简答题不够详细。",
        "ai_analysis": "运营管理概念基本掌握，财务分析需要加强系统理解。"
    },
    "stu_wangliang": {
        "answers": [
            {"question_id": "q1", "answer": "B"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "TQM是全面质量管理，是企业质量管理的重要方法。"},
            {"question_id": "q5", "answer": "财务杠杆是通过借钱来投资，借钱太多会有风险。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
    "stu_wangxiao": {
        "answers": [
            {"question_id": "q1", "answer": "C"}, {"question_id": "q2", "answer": "C"},
            {"question_id": "q3", "answer": "B"},
            {"question_id": "q4", "answer": "质量管理在现代企业中非常重要。"},
            {"question_id": "q5", "answer": "负债经营有好有坏，需要控制风险。"},
        ],
        "status": "submitted", "score": 0, "feedback": "", "ai_analysis": ""
    },
}

# ========== 构建提交列表 ==========
submissions = []
sub_idx = 0

submission_times = [
    "2026-06-01 14:30", "2026-06-01 16:45", "2026-06-01 09:15",
    "2026-06-02 20:30", "2026-06-02 10:00", "2026-06-02 18:20",
    "2026-06-03 08:45", "2026-06-03 22:10", "2026-06-03 15:30",
    "2026-06-04 19:00", "2026-05-30 14:30", "2026-05-30 16:45",
    "2026-05-30 09:15", "2026-05-31 20:30", "2026-05-31 10:00",
    "2026-05-31 18:20", "2026-05-29 08:45", "2026-05-29 22:10",
    "2026-05-29 15:30", "2026-05-28 19:00",
]

def make_submission(sid, hid, answers_data, status, score, feedback, ai_analysis, content=""):
    global sub_idx
    t = submission_times[sub_idx % len(submission_times)]
    sub_idx += 1
    return {
        "submission_id": f"sub{str(sub_idx).zfill(3)}",
        "homework_id": hid,
        "student_id": sid,
        "answers": answers_data["answers"],
        "submission_time": t,
        "status": status,
        "score": score,
        "feedback": feedback,
        "ai_analysis": ai_analysis,
        "content": content
    }

# 2301班 → hw001, hw002
for sid in ms2301_students:
    if sid in hw001_answers:
        d = hw001_answers[sid]
        submissions.append(make_submission(sid, "hw001", d, d["status"], d["score"], d["feedback"], d["ai_analysis"]))
    if sid in hw002_answers:
        d = hw002_answers[sid]
        submissions.append(make_submission(sid, "hw002", d, d["status"], d["score"], d["feedback"], d["ai_analysis"]))

# 2302班 → hw003, hw004
for sid in ms2302_students:
    if sid in hw003_answers:
        d = hw003_answers[sid]
        submissions.append(make_submission(sid, "hw003", d, d["status"], d["score"], d["feedback"], d["ai_analysis"]))
    if sid in hw004_answers:
        d = hw004_answers[sid]
        submissions.append(make_submission(sid, "hw004", d, d["status"], d["score"], d["feedback"], d["ai_analysis"]))

with open(os.path.join(DATA_DIR, "submissions.json"), "w", encoding="utf-8") as f:
    json.dump(submissions, f, ensure_ascii=False, indent=2)
print(f"[OK] submissions.json: {len(submissions)} submissions")

# ==================== 4. 课程数据（管理科学） ====================
courses = [
    {
        "course_id": "course001",
        "course_name": "管理学原理",
        "subject": "管理科学",
        "teacher_id": "teacher1",
        "class_ids": ["class_ms2301"],
        "chapters": [
            {"chapter_id": "ch001", "chapter_name": "第一章 管理导论", "sections": [
                {"section_id": "sec001", "section_name": "1.1 管理的内涵与职能"},
                {"section_id": "sec002", "section_name": "1.2 管理理论发展"}
            ]},
            {"chapter_id": "ch002", "chapter_name": "第二章 决策与计划", "sections": [
                {"section_id": "sec003", "section_name": "2.1 决策理论与方法"},
                {"section_id": "sec004", "section_name": "2.2 战略管理"}
            ]},
            {"chapter_id": "ch003", "chapter_name": "第三章 组织行为学", "sections": [
                {"section_id": "sec005", "section_name": "3.1 个体行为基础"},
                {"section_id": "sec006", "section_name": "3.2 激励理论"}
            ]}
        ]
    },
    {
        "course_id": "course002",
        "course_name": "管理科学与应用",
        "subject": "管理科学",
        "teacher_id": "teacher2",
        "class_ids": ["class_ms2302"],
        "chapters": [
            {"chapter_id": "ch001", "chapter_name": "第四章 人力资源管理", "sections": [
                {"section_id": "sec001", "section_name": "4.1 人力资源规划"},
                {"section_id": "sec002", "section_name": "4.2 绩效考核与薪酬"}
            ]},
            {"chapter_id": "ch002", "chapter_name": "第五章 市场营销", "sections": [
                {"section_id": "sec003", "section_name": "5.1 营销战略STP"},
                {"section_id": "sec004", "section_name": "5.2 营销组合4P"}
            ]},
            {"chapter_id": "ch003", "chapter_name": "第六章 运营与财务", "sections": [
                {"section_id": "sec005", "section_name": "6.1 运营管理基础"},
                {"section_id": "sec006", "section_name": "6.2 财务管理基础"}
            ]}
        ]
    },
    {
        "course_id": "course003",
        "course_name": "组织行为与领导力",
        "subject": "管理科学",
        "teacher_id": "teacher1",
        "class_ids": ["class_ms2301", "class_ms2302"],
        "chapters": [
            {"chapter_id": "ch001", "chapter_name": "第七章 领导理论", "sections": [
                {"section_id": "sec001", "section_name": "7.1 领导特质与行为"},
                {"section_id": "sec002", "section_name": "7.2 情境领导理论"}
            ]},
            {"chapter_id": "ch002", "chapter_name": "第八章 组织文化", "sections": [
                {"section_id": "sec003", "section_name": "8.1 组织文化内涵"},
                {"section_id": "sec004", "section_name": "8.2 文化变革与管理"}
            ]}
        ]
    },
]

with open(os.path.join(DATA_DIR, "courses.json"), "w", encoding="utf-8") as f:
    json.dump(courses, f, ensure_ascii=False, indent=2)
print(f"[OK] courses.json: {len(courses)} courses")

# ==================== 5. 重置其他数据 ====================
# 清空 grading_records.json
with open(os.path.join(DATA_DIR, "grading_records.json"), "w", encoding="utf-8") as f:
    json.dump([], f, ensure_ascii=False, indent=2)
print("[OK] grading_records.json: 已清空")

# 清空 wrong_book.json
with open(os.path.join(DATA_DIR, "wrong_book.json"), "w", encoding="utf-8") as f:
    json.dump([], f, ensure_ascii=False, indent=2)
print("[OK] wrong_book.json: 已清空")

# 清空 collections.json
with open(os.path.join(DATA_DIR, "collections.json"), "w", encoding="utf-8") as f:
    json.dump([], f, ensure_ascii=False, indent=2)
print("[OK] collections.json: 已清空")

print("\n" + "="*60)
print("  管理科学测试数据生成完毕！")
print("="*60)
print(f"  用户:     12人 (2位老师 + 10名学生)")
print(f"  作业:     4份 (管理科学8大分类全覆盖)")
print(f"  提交:     {len(submissions)}条 (含已批改和待批改)")
print(f"  课程:     3门")
print(f"  登录密码: 均为 123456")
print(f"  班级:     管理科学2301班 / 管理科学2302班")
print()
print("  题库覆盖:")
print("    hw001: 管理学基础 + 组织行为学 (单选3 + 简答2)")
print("    hw002: 决策理论 + 战略管理     (单选3 + 简答2)")
print("    hw003: 人力资源管理 + 市场营销 (单选3 + 简答2)")
print("    hw004: 运营管理 + 财务管理     (单选3 + 简答2)")
