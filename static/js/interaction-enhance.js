/**
 * 花卷智批 (Huajuan Smart Grading) - 交互增强模块
 * 本文件在 index.html 内联脚本之后加载，用于增强和覆盖现有交互功能。
 * 所有 UI 文本使用中文，遵循项目现有的 CSS 类和设计模式。
 */
(function () {
    'use strict';

    // ==================== 模拟数据 ====================

    var MOCK = {
        // 教师仪表盘 - 趋势数据
        trendWeek: {
            labels: ['周一', '周二', '周三', '周四', '周五', '周六', '周日'],
            values: [15, 22, 18, 30, 25, 8, 5]
        },
        trendMonth: {
            labels: ['第1周', '第2周', '第3周', '第4周'],
            values: [85, 110, 95, 123]
        },
        recentGradings: [
            { name: '张三', homework: '管理学基础测试', score: 92, status: 'done' },
            { name: '李四', homework: '管理学基础测试', score: 78, status: 'done' },
            { name: '王五', homework: '决策分析作业', score: '--', status: 'grading' },
            { name: '赵六', homework: '管理学基础测试', score: 45, status: 'review' },
            { name: '孙七', homework: '决策分析作业', score: 88, status: 'done' },
            { name: '周八', homework: '管理学基础测试', score: 72, status: 'done' },
            { name: '吴九', homework: '组织行为分析', score: 85, status: 'done' },
            { name: '郑十', homework: '决策分析作业', score: '--', status: 'pending' }
        ],

        // 批改中心 - 学生详情
        studentDetails: {
            '张三': {
                score: 92, time: '45分钟', status: '已批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+10 / 10', type: 'correct', question: '请简述管理的四大基本职能及其相互关系。', studentAnswer: '管理的四大职能是计划、组织、领导、控制。计划是管理的基础，组织是实施计划的保障，领导是调动人员积极性的核心，控制是确保目标实现的手段。四者形成一个闭环，相互联系、相互制约。', refAnswer: '计划（Planning）、组织（Organizing）、领导（Leading）、控制（Controlling），构成管理循环。', aiFeedback: '回答完整准确，对四大职能的定义和相互关系理解深刻，逻辑清晰。' },
                    { title: '第2题：案例分析题（15分）', score: '+10 / 15', type: 'partial', question: '某公司面临新产品开发决策：成功概率60%，收益200万；失败概率40%，损失80万。请用决策树方法分析。', studentAnswer: '构建决策树：节点1分两支。成功分支期望值=0.6×200=120万；失败分支期望值=0.4×(-80)=-32万。总期望值=120+(-32)=88万>0，应该投资。', refAnswer: '决策树分析：EMV=200×0.6+(-80)×0.4=88万，应投资。建议补充敏感度分析和乐观/悲观准则对比。', aiFeedback: '计算正确，决策逻辑清晰。扣分原因：缺少决策树图示说明，未讨论不同风险偏好下的决策差异。' },
                    { title: '第3题：选择题（5分）', score: '+5 / 5', type: 'correct', question: '霍桑实验对管理学发展最重要的启示是什么？\nA. 科学管理方法的重要性  B. 人际关系和社会因素对生产效率的影响  C. 组织结构的层级化  D. 定量分析方法的必要性', studentAnswer: 'B. 人际关系和社会因素对生产效率的影响', refAnswer: 'B', aiFeedback: '回答正确。霍桑实验揭示了"社会人"假设和非正式组织的重要性。' }
                ]
            },
            '李四': {
                score: 78, time: '52分钟', status: '待批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+7 / 10', type: 'partial', question: '请简述管理的四大基本职能及其相互关系。', studentAnswer: '计划、组织、领导、控制是管理的四大职能。计划就是做规划，组织就是分配工作，领导就是带团队，控制就是检查。', refAnswer: '计划、组织、领导、控制构成管理循环。', aiFeedback: '基本概念正确，但表述过于口语化，缺少学术性表述。四大职能间的闭环关系未充分说明。' },
                    { title: '第2题：案例分析题（15分）', score: '+5 / 15', type: 'partial', question: '某公司面临新产品开发决策，请用决策树方法分析。', studentAnswer: '可以做决策树，成功就赚钱，失败就亏钱，所以要谨慎。', refAnswer: '使用决策树量化分析期望值。', aiFeedback: '回答过于笼统，缺少量化分析和决策树结构描述。未计算期望值，未给出明确的决策建议。' },
                    { title: '第3题：选择题（5分）', score: '+0 / 5', type: 'wrong', question: '霍桑实验最重要的启示？', studentAnswer: 'A. 科学管理方法的重要性', refAnswer: 'B', aiFeedback: '回答错误。霍桑实验的核心发现是人际关系和社会因素对生产效率的影响，而非科学管理方法。' }
                ]
            },
            '王五': {
                score: '--', time: '38分钟', status: '批改中',
                questions: [
                    { title: '第1题：简答题（10分）', score: '批改中...', type: 'grading', question: '请简述PEST-G宏观环境分析模型包含哪些维度。', studentAnswer: 'AI正在批改中，请稍候...', refAnswer: '--', aiFeedback: 'AI批改中...' },
                    { title: '第2题：案例分析题（15分）', score: '批改中...', type: 'grading', question: '对传统零售企业进行SWOT分析。', studentAnswer: 'AI正在批改中，请稍候...', refAnswer: '--', aiFeedback: 'AI批改中...' },
                    { title: '第3题：选择题（5分）', score: '批改中...', type: 'grading', question: '以下哪项属于管理科学中定量决策方法？', studentAnswer: 'AI正在批改中，请稍候...', refAnswer: '--', aiFeedback: 'AI批改中...' }
                ]
            },
            '赵六': {
                score: 45, time: '60分钟', status: '需复核',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+3 / 10', type: 'wrong', question: '请简述计划的类型和编制过程。', studentAnswer: '计划就是提前想好要做什么。', refAnswer: '计划分为战略计划、战术计划和作业计划；编制过程包括估量机会、确定目标、确定前提、拟定方案、评价方案、选择方案、拟定派生计划、编制预算。', aiFeedback: '回答严重不足，仅泛泛而谈。建议重新学习第三章计划管理的内容。' },
                    { title: '第2题：案例分析题（15分）', score: '+2 / 15', type: 'wrong', question: '用决策树分析新产品开发决策。', studentAnswer: '应该开发新产品，因为利润高。', refAnswer: '需计算期望值EMV并给出量化结论。', aiFeedback: '缺乏量化分析，过程完全缺失。决策树分析必须包含概率、收益和期望值计算。' },
                    { title: '第3题：选择题（5分）', score: '+0 / 5', type: 'wrong', question: '管理学中SWOT分析属于哪种分析工具？', studentAnswer: 'D. 定量分析', refAnswer: 'A. 战略分析（内外环境综合分析工具）', aiFeedback: '回答错误。SWOT是战略分析工具，综合分析了内部（SW）和外部（OT）因素。' }
                ]
            },
            '孙七': {
                score: 88, time: '40分钟', status: '已批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+9 / 10', type: 'correct', question: '请简述PEST-G分析的五个维度。', studentAnswer: 'P政治法律环境、E经济环境、S社会文化环境、T技术环境、G全球化环境。PEST-G帮助组织识别宏观环境中的机会和威胁。', refAnswer: 'PEST-G模型用于宏观环境分析。', aiFeedback: '回答优秀，概念准确，维度列举完整。扣1分因为缺少各维度的具体分析指标举例。' },
                    { title: '第2题：案例分析题（15分）', score: '+12 / 15', type: 'partial', question: '对传统零售企业进行SWOT分析。', studentAnswer: 'S:品牌认知度高，线下门店网络完善；W:线上渠道薄弱，运营成本高；O:数字化转型趋势，直播电商红利；T:电商平台竞争，消费习惯转变。建议采用SO战略：利用品牌优势拓展线上业务。', refAnswer: '需覆盖四个维度并形成战略组合（SO/WO/ST/WT）。', aiFeedback: '分析框架完整，维度覆盖全面，战略建议合理。扣分原因：未明确列出WO、ST、WT战略组合。' },
                    { title: '第3题：选择题（5分）', score: '+5 / 5', type: 'correct', question: '马斯洛需要层次理论中最高层次是？', studentAnswer: '自我实现需要', refAnswer: '自我实现需要', aiFeedback: '回答正确。马斯洛五层次：生理→安全→社交→尊重→自我实现。' }
                ]
            },
            '周八': {
                score: 72, time: '55分钟', status: '待批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+6 / 10', type: 'partial', question: '简述领导与管理的区别。', studentAnswer: '领导是带领团队，管理是管事情。', refAnswer: '领导者关注愿景和变革，管理者关注秩序和效率。', aiFeedback: '回答过于简单，未从学术角度区分领导者和管理者的不同角色和职能。' },
                    { title: '第2题：案例分析题（15分）', score: '+8 / 15', type: 'partial', question: 'SWOT分析案例。', studentAnswer: '列出了S、W、O、T各一条。', refAnswer: '需全面覆盖四个维度。', aiFeedback: '分析不够全面，每个维度至少应列举2-3个因素。缺少战略组合。' },
                    { title: '第3题：选择题（5分）', score: '+3 / 5', type: 'partial', question: '双因素理论中保健因素包括？', studentAnswer: 'C. 成就感', refAnswer: 'B. 工作条件（保健因素），成就感属于激励因素', aiFeedback: '部分正确但区分不清。保健因素包括薪资、工作条件、公司政策；激励因素包括成就感、认可、成长。' }
                ]
            },
            '吴九': {
                score: 85, time: '43分钟', status: '已批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '+8 / 10', type: 'correct', question: '简述法约尔的组织管理理论。', studentAnswer: '法约尔提出了管理的五项职能（计划、组织、指挥、协调、控制）和14条管理原则，如分工、权责一致、统一指挥等。', refAnswer: '法约尔古典组织理论的核心内容。', aiFeedback: '回答正确，核心要点完整。可以更详细说明14条原则中的关键原则。' },
                    { title: '第2题：案例分析题（15分）', score: '+13 / 15', type: 'partial', question: '管理学案例分析。', studentAnswer: '分析框架完整，提出了具体建议。', refAnswer: '理论结合实践。', aiFeedback: '分析水平较高，理论应用恰当。扣分原因：建议的可行性分析不足。' },
                    { title: '第3题：选择题（5分）', score: '+5 / 5', type: 'correct', question: '目标管理（MBO）是谁提出的？', studentAnswer: 'D. 德鲁克', refAnswer: 'D. 彼得·德鲁克', aiFeedback: '回答正确。德鲁克在《管理的实践》中首次提出目标管理概念。' }
                ]
            },
            '郑十': {
                score: '--', time: '35分钟', status: '待批改',
                questions: [
                    { title: '第1题：简答题（10分）', score: '待批改', type: 'pending', question: '简述期望理论和公平理论。', studentAnswer: '待批改...', refAnswer: '--', aiFeedback: '待批改...' },
                    { title: '第2题：案例分析题（15分）', score: '待批改', type: 'pending', question: '组织文化案例分析。', studentAnswer: '待批改...', refAnswer: '--', aiFeedback: '待批改...' },
                    { title: '第3题：选择题（5分）', score: '待批改', type: 'pending', question: '路径-目标理论的提出者是？', studentAnswer: '待批改...', refAnswer: '--', aiFeedback: '待批改...' }
                ]
            }
        },

        // 教师分析 - 不同班级/作业的数据
        analyticsData: {
            '管理科学 2301班': {
                '管理学基础综合测试': {
                    avg: 82.5, median: 85, std: 12.3, passRate: 96,
                    distribution: [2, 5, 12, 18, 8],
                    rank: [
                        { name: '陈思远', score: 98 }, { name: '林雨桐', score: 95 },
                        { name: '张三', score: 92 }, { name: '孙七', score: 88 },
                        { name: '吴九', score: 85 }, { name: '李四', score: 78 },
                        { name: '周八', score: 72 }, { name: '赵六', score: 45 }
                    ],
                    knowledge: [
                        { name: '管理职能', rate: 92 }, { name: '决策理论', rate: 88 },
                        { name: '组织设计', rate: 75 }, { name: '领导理论', rate: 60 },
                        { name: '控制方法', rate: 45 }, { name: '创新管理', rate: 78 }
                    ]
                },
                '第二章 - 管理思想与理论发展': {
                    avg: 78.2, median: 80, std: 14.5, passRate: 91,
                    distribution: [3, 6, 10, 15, 11],
                    rank: [
                        { name: '林雨桐', score: 96 }, { name: '陈思远', score: 93 },
                        { name: '张三', score: 85 }, { name: '孙七', score: 82 },
                        { name: '吴九', score: 80 }, { name: '李四', score: 75 },
                        { name: '周八', score: 68 }, { name: '赵六', score: 52 }
                    ],
                    knowledge: [
                        { name: '科学管理', rate: 85 }, { name: '组织管理', rate: 78 },
                        { name: '霍桑实验', rate: 70 }, { name: '现代管理', rate: 55 },
                        { name: '决策学派', rate: 40 }, { name: '系统理论', rate: 72 }
                    ]
                },
                '第一章 - 管理学导论': {
                    avg: 78.2, median: 80, std: 14.5, passRate: 91,
                    distribution: [3, 6, 10, 15, 11],
                    rank: [
                        { name: '林雨桐', score: 96 }, { name: '陈思远', score: 93 },
                        { name: '张三', score: 85 }, { name: '孙七', score: 82 },
                        { name: '吴九', score: 80 }, { name: '李四', score: 75 },
                        { name: '周八', score: 68 }, { name: '赵六', score: 52 }
                    ],
                    knowledge: [
                        { name: '科学管理', rate: 85 }, { name: '组织管理', rate: 78 },
                        { name: '霍桑实验', rate: 70 }, { name: '现代管理', rate: 55 },
                        { name: '决策学派', rate: 40 }, { name: '系统理论', rate: 72 }
                    ]
                },
                '第一章 - 管理学导论': {
                    avg: 88.1, median: 90, std: 9.8, passRate: 98,
                    distribution: [1, 2, 8, 14, 20],
                    rank: [
                        { name: '陈思远', score: 100 }, { name: '林雨桐', score: 98 },
                        { name: '张三', score: 90 }, { name: '孙七', score: 90 },
                        { name: '吴九', score: 88 }, { name: '李四', score: 85 },
                        { name: '周八', score: 82 }, { name: '赵六', score: 70 }
                    ],
                    knowledge: [
                        { name: '管理定义', rate: 95 }, { name: '管理者角色', rate: 90 },
                        { name: '管理职能', rate: 88 }, { name: '环境分析', rate: 82 },
                        { name: '决策过程', rate: 75 }, { name: '组织文化', rate: 85 }
                    ]
                }
            },
            '管理科学 2302班': {
                '管理学基础综合测试': {
                    avg: 76.8, median: 78, std: 15.2, passRate: 88,
                    distribution: [4, 8, 14, 12, 7],
                    rank: [
                        { name: '周八', score: 92 }, { name: '赵六', score: 85 },
                        { name: '郑十', score: 82 }, { name: '王五', score: 78 },
                        { name: '李四', score: 75 }, { name: '张三', score: 70 },
                        { name: '孙七', score: 65 }, { name: '吴九', score: 55 }
                    ],
                    knowledge: [
                        { name: '管理职能', rate: 85 }, { name: '决策理论', rate: 80 },
                        { name: '组织设计', rate: 68 }, { name: '领导理论', rate: 52 },
                        { name: '控制方法', rate: 38 }, { name: '创新管理', rate: 70 }
                    ]
                },
                '第二章 - 管理思想与理论发展': {
                    avg: 72.5, median: 74, std: 16.8, passRate: 84,
                    distribution: [5, 7, 13, 10, 10],
                    rank: [
                        { name: '周八', score: 90 }, { name: '赵六', score: 82 },
                        { name: '郑十', score: 78 }, { name: '王五', score: 72 },
                        { name: '李四', score: 68 }, { name: '张三', score: 65 },
                        { name: '孙七', score: 60 }, { name: '吴九', score: 48 }
                    ],
                    knowledge: [
                        { name: '科学管理', rate: 80 }, { name: '组织管理', rate: 72 },
                        { name: '霍桑实验', rate: 62 }, { name: '现代管理', rate: 48 },
                        { name: '决策学派', rate: 35 }, { name: '系统理论', rate: 65 }
                    ]
                },
                '第一章 - 绪论与基本概念': {
                    avg: 82.3, median: 84, std: 11.5, passRate: 93,
                    distribution: [2, 4, 10, 16, 13],
                    rank: [
                        { name: '周八', score: 95 }, { name: '赵六', score: 90 },
                        { name: '郑十', score: 88 }, { name: '王五', score: 84 },
                        { name: '李四', score: 80 }, { name: '张三', score: 78 },
                        { name: '孙七', score: 72 }, { name: '吴九', score: 60 }
                    ],
                    knowledge: [
                        { name: '管理定义', rate: 90 }, { name: '管理者角色', rate: 85 },
                        { name: '管理职能', rate: 82 }, { name: '环境分析', rate: 75 },
                        { name: '决策过程', rate: 68 }, { name: '组织文化', rate: 80 }
                    ]
                }
            }
        },

        // 学生分析 - 成绩趋势
        scoreTrend: {
            labels: ['第一章', '第二章', '第三章', '第四章', '第五章'],
            scores: [90, 85, 92, 78, 88]
        },

        // 错题 - 更多数据
        moreMistakes: {
            '概念理解错误': [
                { subject: '管理学', knowledge: '决策理论', source: '第三章作业', question: '不确定型决策方法有哪些？请分别说明。', analysis: '只列举了乐观准则，遗漏了悲观准则、等概率准则和最小后悔值准则。' },
                { question: '领导与管理的区别是什么？', analysis: '混淆了领导者和管理者的角色定位和核心职能差异。' }
            ],
            '计算错误': [
                { subject: '运筹学', knowledge: '决策树分析', source: '第四章作业', question: '某项目成功概率0.7，收益300万；失败概率0.3，损失100万。计算期望值。', analysis: '期望值计算中概率权重分配错误，应为0.7×300+0.3×(-100)=180万。' },
                { question: 'EOQ经济订货批量模型中年总成本如何计算？', analysis: '混淆了订货成本与持有成本的计算公式。' }
            ]
        },

        // 知识库文档
        knowledgeDocs: [
            { name: '管理学课程大纲.docx', category: '课程教材', course: '管理科学与应用', size: '156 KB', date: '2026-05-08', status: '已就绪' },
            { name: '决策科学方法论.txt', category: '经典理论', course: '管理科学与应用', size: '2.3 KB', date: '2026-05-08', status: '已就绪' },
            { name: '供应链网络优化模型.txt', category: '经典理论', course: '管理科学与应用', size: '3.1 KB', date: '2026-05-09', status: '已就绪' },
            { name: '管理学案例研究.pdf', category: '案例资源', course: '管理科学与应用', size: '1.5 MB', date: '2026-05-09', status: '已就绪' },
            { name: '运筹学方法与应用.md', category: '知识点讲解', course: '管理科学与应用', size: '856 KB', date: '2026-05-10', status: '解析中' }
        ]
    };

    // ==================== 工具函数 ====================

    function safeQuerySelector(selector) {
        return document.querySelector(selector);
    }

    function safeQuerySelectorAll(selector) {
        return document.querySelectorAll(selector);
    }

    function getBarColor(value, max) {
        var ratio = value / max;
        if (ratio >= 0.9) return 'var(--accent-600)';
        if (ratio >= 0.7) return 'var(--accent-400)';
        if (ratio >= 0.5) return '#ffca28';
        if (ratio >= 0.3) return 'var(--warning)';
        return 'var(--danger)';
    }

    // ==================== 1. 教师仪表盘 ====================

    /**
     * 切换仪表盘趋势图（周/月）
     */
    window.switchDashboardTrend = function (period) {
        var page = safeQuerySelector('#page-teacher-dashboard');
        if (!page) return;

        var barChart = page.querySelector('.bar-chart');
        if (!barChart) return;

        var data = period === 'week' ? MOCK.trendWeek : MOCK.trendMonth;
        var maxVal = Math.max.apply(null, data.values);

        var html = '';
        for (var i = 0; i < data.labels.length; i++) {
            var pct = Math.round((data.values[i] / maxVal) * 100);
            var color = (i === data.values.indexOf(maxVal))
                ? 'background: linear-gradient(180deg, var(--accent-400), var(--accent-600));'
                : 'background: linear-gradient(180deg, var(--primary-400), var(--primary-600));';
            html += '<div class="bar-group">' +
                '<div class="bar-value">' + data.values[i] + '</div>' +
                '<div class="bar" style="height: ' + pct + '%; ' + color + '"></div>' +
                '<div class="bar-label">' + data.labels[i] + '</div>' +
                '</div>';
        }
        barChart.innerHTML = html;

        // 更新按钮状态
        var cardHeader = barChart.closest('.card').querySelector('.card-header');
        if (cardHeader) {
            var btns = cardHeader.querySelectorAll('.btn');
            btns.forEach(function (btn) {
                if ((period === 'week' && btn.textContent.trim() === '周') ||
                    (period === 'month' && btn.textContent.trim() === '月')) {
                    btn.className = 'btn btn-sm btn-primary';
                } else {
                    btn.className = 'btn btn-sm btn-outline';
                }
            });
        }

        // 更新标题
        var titleEl = cardHeader ? cardHeader.querySelector('.card-title') : null;
        if (titleEl) {
            titleEl.textContent = period === 'week' ? '批改趋势（近7天）' : '批改趋势（近4周）';
        }
    };

    // ==================== 2. 教师作业管理 ====================

    /**
     * 作业标签页筛选（HTML onclick 直接调用）
     */
    window.filterHomeworkTab = function (btn, filter) {
        var tabs = btn.parentElement;
        tabs.querySelectorAll('.tab-btn').forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');

        var table = document.querySelector('#teacherHomeworkBody');
        if (!table) table = document.querySelector('#page-teacher-homework .data-table tbody');
        if (!table) return;

        var rows = table.querySelectorAll('tr');
        rows.forEach(function (row) {
            var badge = row.querySelector('.badge');
            if (!badge) return;
            var statusText = badge.textContent.trim();
            var dataStatus = row.getAttribute('data-status') || statusText;

            if (filter === 'all') {
                row.style.display = '';
            } else if (filter === '进行中' && (dataStatus === '进行中' || statusText === '收集中')) {
                row.style.display = '';
            } else if (filter === '已截止' && (dataStatus === '已截止' || statusText === '已截止')) {
                row.style.display = '';
            } else if (filter === '已批改' && (dataStatus === '已批改' || statusText === '已完成')) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    };

    /**
     * 初始化作业标签页筛选（备用，通过 addEventListener）
     */
    window.initHomeworkTabs = function () {
        var page = safeQuerySelector('#page-teacher-homework');
        if (!page) return;

        var tabs = page.querySelector('.tabs');
        var table = page.querySelector('.data-table');
        if (!tabs || !table) return;

        var tabBtns = tabs.querySelectorAll('.tab-btn');
        tabBtns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                tabBtns.forEach(function (b) { b.classList.remove('active'); });
                this.classList.add('active');

                var filterText = this.textContent.trim();
                var rows = table.querySelectorAll('tbody tr');
                rows.forEach(function (row) {
                    var badge = row.querySelector('.badge');
                    if (!badge) return;
                    var statusText = badge.textContent.trim();
                    if (filterText === '全部作业') {
                        row.style.display = '';
                    } else if (filterText === '进行中' && (statusText === '进行中' || statusText === '收集中')) {
                        row.style.display = '';
                    } else if (filterText === '已截止' && statusText === '已截止') {
                        row.style.display = '';
                    } else if (filterText === '已批改' && statusText === '已完成') {
                        row.style.display = '';
                    } else {
                        row.style.display = 'none';
                    }
                });
            });
        });
    };

    /**
     * 作业搜索
     */
    window.handleHomeworkSearch = function (keyword) {
        var table = safeQuerySelector('#page-teacher-homework .data-table');
        if (!table) return;
        var kw = (keyword || '').toLowerCase();
        var rows = table.querySelectorAll('tbody tr');
        rows.forEach(function (row) {
            var name = row.querySelector('td');
            if (!name) return;
            if (!kw || name.textContent.toLowerCase().indexOf(kw) !== -1) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    };

    /**
     * 查看作业详情
     */
    window.viewHomeworkDetail = function (index) {
        var table = safeQuerySelector('#page-teacher-homework .data-table');
        if (!table) return;
        var rows = table.querySelectorAll('tbody tr');
        var row = rows[index];
        if (!row) return;

        var cells = row.querySelectorAll('td');
        var name = cells[0] ? cells[0].textContent.trim() : '未知作业';
        var cls = cells[1] ? cells[1].textContent.trim() : '--';
        var questions = cells[2] ? cells[2].textContent.trim() : '--';
        var deadline = cells[3] ? cells[3].textContent.trim() : '--';
        var submitInfo = cells[4] ? cells[4].textContent.trim() : '--';
        var badge = row.querySelector('.badge');
        var status = badge ? badge.textContent.trim() : '--';

        var contentHtml =
            '<div style="display: flex; flex-direction: column; gap: 16px;">' +
            '<div style="padding: 16px; background: var(--gray-50); border-radius: var(--radius-md);">' +
            '<div style="font-size: 16px; font-weight: 600; color: var(--gray-800); margin-bottom: 12px;">' + escapeHtml(name) + '</div>' +
            '<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">' +
            '<div><span style="font-size: 12px; color: var(--gray-500);">班级</span><div style="font-size: 14px;">' + escapeHtml(cls) + '</div></div>' +
            '<div><span style="font-size: 12px; color: var(--gray-500);">题目数量</span><div style="font-size: 14px;">' + escapeHtml(questions) + '</div></div>' +
            '<div><span style="font-size: 12px; color: var(--gray-500);">截止日期</span><div style="font-size: 14px;">' + escapeHtml(deadline) + '</div></div>' +
            '<div><span style="font-size: 12px; color: var(--gray-500);">提交情况</span><div style="font-size: 14px;">' + escapeHtml(submitInfo) + '</div></div>' +
            '</div></div>' +
            '<div style="padding: 12px 16px; background: #e3f2fd; border-radius: var(--radius-sm); font-size: 13px; color: #1565c0;">' +
            '当前状态：<strong>' + escapeHtml(status) + '</strong></div>' +
            '</div>';

        // 复用 createHomework 弹窗或创建内联提示
        showToast('查看作业详情：' + name);
    };

    /**
     * 批改作业 - 跳转到批改中心
     */
    window.gradeHomework = function (index) {
        switchPage('teacher', 'grading');
    };

    /**
     * 分析作业 - 跳转到数据分析
     */
    window.analyzeHomework = function (index) {
        switchPage('teacher', 'analytics');
    };

    /**
     * 编辑作业 - 打开新建作业弹窗并预填数据
     */
    window.editHomework = function (index) {
        var table = safeQuerySelector('#page-teacher-homework .data-table');
        if (!table) return;
        var rows = table.querySelectorAll('tbody tr');
        var row = rows[index];
        if (!row) return;

        var cells = row.querySelectorAll('td');
        var name = cells[0] ? cells[0].textContent.trim() : '';

        openModal('createHomework');
        // 延迟设置值，等弹窗渲染完成
        setTimeout(function () {
            var nameInput = safeQuerySelector('#modal-createHomework .form-input');
            if (nameInput) {
                nameInput.value = name;
            }
        }, 100);
    };

    /**
     * 提交新建作业
     */
    window.createHomeworkSubmit = function () {
        var modal = safeQuerySelector('#modal-createHomework');
        if (!modal) return;

        var inputs = modal.querySelectorAll('.form-input');
        var nameInput = inputs[0];
        var name = nameInput ? nameInput.value.trim() : '';

        if (!name) {
            showToast('请输入作业名称');
            return;
        }

        // 添加新行到表格
        var table = safeQuerySelector('#page-teacher-homework .data-table tbody');
        if (table) {
            var newRow = document.createElement('tr');
            newRow.innerHTML =
                '<td style="font-weight: 500;">' + escapeHtml(name) + '</td>' +
                '<td>管理科学 2301班</td>' +
                '<td>0 题</td>' +
                '<td>待设置</td>' +
                '<td>0 / 45</td>' +
                '<td><div class="progress-bar" style="width: 100px;"><div class="progress-fill blue" style="width: 0%;"></div></div><span class="text-sm text-muted">0%</span></td>' +
                '<td><span class="badge badge-info">收集中</span></td>' +
                '<td><div class="flex gap-8">' +
                '<button class="btn btn-sm btn-outline" onclick="viewHomeworkDetail(0)">查看</button>' +
                '<button class="btn btn-sm btn-outline" onclick="editHomework(0)">编辑</button>' +
                '</div></td>';
            table.insertBefore(newRow, table.firstChild);
        }

        closeModal('createHomework');
        showToast('作业创建成功：' + name);

        // 清空表单
        if (nameInput) nameInput.value = '';
    };

    // ==================== 3. 教师批改中心 ====================

    /**
     * 增强版选择学生 - 加载学生批改详情
     * 如果原始 selectStudent 已存在（批改中心重构版），则只调用原始逻辑，不再覆盖
     */
    var _originalSelectStudent = window.selectStudent;
    window.selectStudent = function (indexOrEl, el) {
        // 兼容两种调用方式：selectStudent(index, el) 和 selectStudent(el)
        var actualEl = el;
        if (!actualEl && indexOrEl && indexOrEl.nodeType === 1) {
            actualEl = indexOrEl;
        }

        // 调用原始逻辑
        if (_originalSelectStudent) {
            if (typeof indexOrEl === 'number' && actualEl) {
                _originalSelectStudent(indexOrEl, actualEl);
            } else if (actualEl) {
                _originalSelectStudent(actualEl);
            }
        }

        if (!actualEl) return;

        // 更新左侧列表高亮
        var items = actualEl.parentElement.querySelectorAll('.student-item');
        items.forEach(function(item) { item.classList.remove('active'); });
        actualEl.classList.add('active');
    };

    /**
     * 重新批改
     */
    window.regradeAll = function () {
        if (!confirm('确定要重新批改所有作业吗？此操作将覆盖已有的批改结果。')) return;
        showToast('正在重新批改，请稍候...');
        setTimeout(function () {
            showToast('重新批改完成！共批改 42 份作业');
        }, 2000);
    };

    /**
     * 确认全部通过
     */
    window.approveAllGrading = function () {
        if (!confirm('确定将所有作业标记为"已批改"吗？')) return;

        var badges = safeQuerySelectorAll('.student-item .badge');
        badges.forEach(function (badge) {
            badge.className = 'badge badge-success';
            badge.textContent = '已批改';
        });

        showToast('已将全部作业标记为"已批改"');
    };

    /**
     * 处理上传答案文件选择
     */
    window.handleAnswerFileSelect = function (input) {
        if (input.files && input.files.length > 0) {
            var file = input.files[0];
            var textEl = document.getElementById('answerUploadText');
            if (textEl) {
                textEl.textContent = '已选择: ' + file.name + ' (' + (file.size / 1024 / 1024).toFixed(2) + ' MB)';
                textEl.style.color = 'var(--accent-600)';
                textEl.style.fontWeight = '600';
            }
            showToast('已选择文件: ' + file.name);
        }
    };

    /**
     * 删除已上传的标准答案
     */
    window.deleteUploadedAnswer = function () {
        var modal = safeQuerySelector('#modal-uploadAnswer');
        if (!modal) return;
        var fileArea = modal.querySelector('div[style*="flex; align-items: center; gap: 12px"]');
        if (fileArea) {
            fileArea.innerHTML =
                '<div style="text-align: center; padding: 20px; color: var(--gray-400); font-size: 13px;">暂无已上传的标准答案</div>';
        }
        showToast('已删除标准答案文件');
    };

    /**
     * 添加评分项
     */
    window.addScoringItem = function () {
        var modal = safeQuerySelector('#modal-setScoring');
        if (!modal) return;

        // 找到评分细则区域
        var scoringLists = modal.querySelectorAll('div[style*="flex-direction: column; gap: 8px"]');
        if (scoringLists.length === 0) return;

        var lastList = scoringLists[scoringLists.length - 1];
        var newItem = document.createElement('div');
        newItem.style.cssText = 'display: flex; align-items: center; gap: 10px; padding: 8px 12px; background: #fff; border: 1px solid var(--gray-100); border-radius: var(--radius-sm);';
        newItem.innerHTML =
            '<input type="text" placeholder="输入评分细则..." style="flex: 1; padding: 4px 8px; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); font-size: 13px;">' +
            '<input type="number" value="0" style="width: 50px; padding: 4px 8px; border: 1px solid var(--gray-200); border-radius: var(--radius-sm); text-align: center; font-size: 12px;">' +
            '<span style="font-size: 12px; color: var(--gray-500);">分</span>';
        lastList.appendChild(newItem);
        showToast('已添加新评分项');
    };

    /**
     * 上传标准答案提交
     */
    window.uploadAnswerSubmit = function () {
        var modal = safeQuerySelector('#modal-uploadAnswer');
        if (!modal) return;

        var fileInput = modal.querySelector('input[type="file"]');
        if (fileInput && !fileInput.files || (fileInput && fileInput.files && fileInput.files.length === 0)) {
            // 检查是否已有上传文件
            var existingFile = modal.querySelector('div[style*="第三章_标准答案"]');
            if (!existingFile) {
                showToast('请先选择要上传的文件');
                return;
            }
        }

        closeModal('uploadAnswer');
        showToast('标准答案上传成功，AI将基于此进行智能批改');
    };

    /**
     * 保存评分标准
     */
    window.saveScoringStandard = function () {
        closeModal('setScoring');
        showToast('评分标准已保存');
    };

    // ==================== 4. 教师知识库 ====================

    /**
     * 初始化知识库上传区域
     */
    window.initKnowledgeUpload = function () {
        var uploadZone = safeQuerySelector('#uploadZone');
        if (!uploadZone) return;

        // 点击上传
        uploadZone.addEventListener('click', function () {
            if (typeof uploadKnowledgeDocument === 'function') {
                uploadKnowledgeDocument();
            }
        });

        // 拖拽上传
        uploadZone.addEventListener('dragover', function (e) {
            e.preventDefault();
            this.style.borderColor = 'var(--primary-500)';
            this.style.background = 'linear-gradient(135deg, #d4e8fc, #ede0f2)';
        });

        uploadZone.addEventListener('dragleave', function (e) {
            e.preventDefault();
            this.style.borderColor = 'var(--primary-300)';
            this.style.background = 'linear-gradient(135deg, #e8f4fd, #f3e5f5)';
        });

        uploadZone.addEventListener('drop', function (e) {
            e.preventDefault();
            this.style.borderColor = 'var(--primary-300)';
            this.style.background = 'linear-gradient(135deg, #e8f4fd, #f3e5f5)';
            if (typeof uploadKnowledgeDocument === 'function') {
                uploadKnowledgeDocument();
            }
        });

        // 绑定"上传文档"按钮
        var page = safeQuerySelector('#page-teacher-knowledge');
        if (page) {
            var uploadBtn = page.querySelector('.btn-primary');
            // 找到上传区域旁边的上传文档按钮
            var allBtns = page.querySelectorAll('.btn-primary');
            allBtns.forEach(function (btn) {
                if (btn.textContent.indexOf('上传文档') !== -1) {
                    btn.addEventListener('click', function () {
                        if (typeof uploadKnowledgeDocument === 'function') {
                            uploadKnowledgeDocument();
                        }
                    });
                }
            });
        }
    };

    /**
     * 搜索知识文档
     */
    window.searchKnowledgeDocs = function (keyword) {
        var table = safeQuerySelector('#page-teacher-knowledge .data-table');
        if (!table) return;
        var kw = (keyword || '').toLowerCase();
        var rows = table.querySelectorAll('tbody tr');
        rows.forEach(function (row) {
            var firstTd = row.querySelector('td');
            if (!firstTd) return;
            if (!kw || firstTd.textContent.toLowerCase().indexOf(kw) !== -1) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    };

    /**
     * 预览知识文档
     */
    window.previewKnowledgeDoc = function (index) {
        var table = safeQuerySelector('#page-teacher-knowledge .data-table');
        if (!table) return;
        var rows = table.querySelectorAll('tbody tr');
        var row = rows[index];
        if (!row) return;

        var cells = row.querySelectorAll('td');
        var docName = cells[0] ? cells[0].textContent.trim() : '未知文档';
        var category = cells[1] ? cells[1].textContent.trim() : '--';
        var course = cells[2] ? cells[2].textContent.trim() : '--';
        var size = cells[3] ? cells[3].textContent.trim() : '--';
        var date = cells[4] ? cells[4].textContent.trim() : '--';
        var status = cells[5] ? cells[5].textContent.trim() : '--';

        showToast('预览文档：' + docName);
    };

    // ==================== 5. 教师数据分析 ====================

    /**
     * 生成分析
     */
    window.generateAnalysis = function () {
        var page = safeQuerySelector('#page-teacher-analytics');
        if (!page) return;

        // 显示加载状态
        var btn = page.querySelector('.btn-primary');
        if (btn && btn.textContent.indexOf('生成分析') !== -1) {
            var originalText = btn.innerHTML;
            btn.innerHTML = '&#x23F3; 分析中...';
            btn.disabled = true;

            setTimeout(function () {
                btn.innerHTML = originalText;
                btn.disabled = false;

                // 获取选中的班级和作业
                var selects = page.querySelectorAll('.form-select');
                var className = selects[0] ? selects[0].value : '管理科学 2301班';
                var homeworkName = selects[1] ? selects[1].value : '管理学基础综合测试';

                var classData = MOCK.analyticsData[className];
                if (!classData) return;
                var hwData = classData[homeworkName];
                if (!hwData) return;

                // 更新成绩分布柱状图
                updateScoreDistribution(hwData.distribution);

                // 更新统计数字
                updateAnalyticsStats(hwData);

                // 更新学生排名
                updateRankList(hwData.rank);

                // 更新知识点掌握
                updateKnowledgeBars(hwData.knowledge);

                showToast('分析生成完成');
            }, 1500);
        }
    };

    function updateScoreDistribution(distribution) {
        var tabOverview = safeQuerySelector('#tabOverview');
        if (!tabOverview) return;
        var barChart = tabOverview.querySelector('.bar-chart');
        if (!barChart) return;

        var labels = ['0-59', '60-69', '70-79', '80-89', '90-100'];
        var colors = ['var(--danger)', 'var(--warning)', '#ffca28', 'var(--accent-400)', 'var(--accent-600)'];
        var maxVal = Math.max.apply(null, distribution);

        var html = '';
        for (var i = 0; i < labels.length; i++) {
            var pct = maxVal > 0 ? Math.round((distribution[i] / maxVal) * 100) : 0;
            html += '<div class="bar-group">' +
                '<div class="bar-value">' + distribution[i] + '</div>' +
                '<div class="bar" style="height: ' + pct + '%; background: ' + colors[i] + ';"></div>' +
                '<div class="bar-label">' + labels[i] + '</div>' +
                '</div>';
        }
        barChart.innerHTML = html;
    }

    function updateAnalyticsStats(data) {
        var tabOverview = safeQuerySelector('#tabOverview');
        if (!tabOverview) return;

        // 更新平均分、中位数、标准差
        var statDivs = tabOverview.querySelectorAll('.card-body div[style*="text-align: center"] div');
        if (statDivs.length >= 6) {
            statDivs[0].textContent = data.avg;
            statDivs[1].textContent = data.median;
            statDivs[2].textContent = data.std;
        }

        // 更新及格率
        var passRateEl = tabOverview.querySelector('span[style*="font-size: 20px"]');
        if (passRateEl) {
            passRateEl.textContent = data.passRate + '%';
        }
    }

    function updateRankList(rank) {
        var tabOverview = safeQuerySelector('#tabOverview');
        if (!tabOverview) return;
        var rankContainer = tabOverview.querySelector('.card:last-child .card-body');
        if (!rankContainer) return;

        var html = '';
        for (var i = 0; i < rank.length; i++) {
            var rankClass = i === 0 ? 'gold' : i === 1 ? 'silver' : 'normal';
            var barColor = rank[i].score >= 80 ? 'green' : rank[i].score >= 60 ? 'blue' : 'orange';
            if (rank[i].score < 60) barColor = '';

            html += '<div class="rank-item">' +
                '<div class="rank-number ' + rankClass + '">' + (i + 1) + '</div>' +
                '<div class="rank-name">' + escapeHtml(rank[i].name) + '</div>' +
                '<div style="flex: 2;"><div class="progress-bar"><div class="progress-fill ' + barColor + '" style="width: ' + rank[i].score + '%;' + (rank[i].score < 60 ? ' background: var(--danger);' : '') + '"></div></div></div>' +
                '<div class="rank-score"' + (rank[i].score < 60 ? ' style="color: var(--danger);"' : '') + '>' + rank[i].score + '</div>' +
                '</div>';
        }
        rankContainer.innerHTML = html;
    }

    function updateKnowledgeBars(knowledge) {
        var tabKnowledge = safeQuerySelector('#tabKnowledge');
        if (!tabKnowledge) return;

        var container = tabKnowledge.querySelectorAll('.card')[1];
        if (!container) return;
        var body = container.querySelector('.card-body');
        if (!body) return;

        var html = '<div style="display: flex; flex-direction: column; gap: 16px;">';
        knowledge.forEach(function (item) {
            var color = item.rate >= 80 ? 'var(--accent-500)' : item.rate >= 60 ? 'var(--primary-500)' : item.rate >= 40 ? 'var(--warning)' : 'var(--danger)';
            var textColor = item.rate >= 80 ? 'var(--accent-600)' : item.rate >= 60 ? 'var(--primary-500)' : item.rate >= 40 ? 'var(--warning)' : 'var(--danger)';
            html += '<div>' +
                '<div style="display: flex; justify-content: space-between; margin-bottom: 6px;">' +
                '<span style="font-size: 13px; color: var(--gray-700);">' + escapeHtml(item.name) + '</span>' +
                '<span style="font-size: 13px; font-weight: 600; color: ' + textColor + ';">' + item.rate + '%</span>' +
                '</div>' +
                '<div style="height: 8px; background: var(--gray-200); border-radius: 4px; overflow: hidden;">' +
                '<div style="width: ' + item.rate + '%; height: 100%; background: ' + color + '; border-radius: 4px;"></div>' +
                '</div></div>';
        });
        html += '</div>';
        body.innerHTML = html;
    }

    /**
     * 导出分析报表
     */
    window.exportAnalyticsReport = function () {
        var page = safeQuerySelector('#page-teacher-analytics');
        if (!page) return;

        var selects = page.querySelectorAll('.form-select');
        var className = selects[0] ? selects[0].value : '管理科学 2301班';
        var homeworkName = selects[1] ? selects[1].value : '管理学基础综合测试';

        var classData = MOCK.analyticsData[className];
        var hwData = classData ? classData[homeworkName] : null;

        var content = '花卷智批 - 数据分析报表\n' +
            '='.repeat(50) + '\n\n' +
            '班级：' + className + '\n' +
            '作业：' + homeworkName + '\n' +
            '生成时间：' + new Date().toLocaleString('zh-CN') + '\n\n';

        if (hwData) {
            content += '【成绩概览】\n';
            content += '平均分：' + hwData.avg + '\n';
            content += '中位数：' + hwData.median + '\n';
            content += '标准差：' + hwData.std + '\n';
            content += '及格率：' + hwData.passRate + '%\n\n';

            content += '【成绩分布】\n';
            var labels = ['0-59分', '60-69分', '70-79分', '80-89分', '90-100分'];
            for (var i = 0; i < labels.length; i++) {
                content += labels[i] + '：' + hwData.distribution[i] + ' 人\n';
            }
            content += '\n';

            content += '【学生排名】\n';
            hwData.rank.forEach(function (r, idx) {
                content += '第' + (idx + 1) + '名：' + r.name + ' - ' + r.score + '分\n';
            });
            content += '\n';

            content += '【知识点掌握情况】\n';
            hwData.knowledge.forEach(function (k) {
                content += k.name + '：' + k.rate + '%\n';
            });
        }

        var blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = '数据分析报表_' + new Date().toISOString().slice(0, 10) + '.txt';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        showToast('报表已导出');
    };

    /**
     * 切换错题分析章节
     */
    window.switchAnalyticsChapter = function (chapter) {
        // 模拟按章节筛选错题数据
        showToast('已切换到：' + chapter);
    };

    // ==================== 6. 学生学习分析 ====================

    /**
     * 初始化学生分析图表（ECharts）
     */
    window.initStudentAnalyticsChart = function () {
        var chartContainer = safeQuerySelector('#page-student-analytics .card:first-child .card-body');
        if (!chartContainer) return;

        // 检查是否有 ECharts
        if (typeof echarts === 'undefined') {
            console.warn('ECharts 未加载，使用静态图表');
            return;
        }

        // 移除原有的 img 标签
        var img = chartContainer.querySelector('img');
        if (img) img.remove();

        // 创建图表容器
        var chartDiv = document.createElement('div');
        chartDiv.id = 'student-score-trend-chart';
        chartDiv.style.cssText = 'width: 100%; height: 300px;';
        chartContainer.appendChild(chartDiv);

        var chart = echarts.init(chartDiv);
        var option = {
            title: { text: '成绩趋势', left: 'center', textStyle: { fontSize: 16, color: '#333' } },
            tooltip: { trigger: 'axis' },
            xAxis: {
                type: 'category',
                data: MOCK.scoreTrend.labels,
                axisLabel: { color: '#666' }
            },
            yAxis: {
                type: 'value',
                min: 0, max: 100,
                axisLabel: { color: '#666' }
            },
            series: [{
                name: '得分',
                type: 'line',
                data: MOCK.scoreTrend.scores,
                smooth: true,
                lineStyle: { color: '#3f51b5', width: 3 },
                itemStyle: { color: '#3f51b5' },
                areaStyle: {
                    color: {
                        type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
                        colorStops: [
                            { offset: 0, color: 'rgba(63,81,181,0.3)' },
                            { offset: 1, color: 'rgba(63,81,181,0.02)' }
                        ]
                    }
                },
                markLine: {
                    data: [{ type: 'average', name: '平均分' }],
                    lineStyle: { color: '#ff9800', type: 'dashed' }
                }
            }],
            grid: { left: '10%', right: '5%', bottom: '10%', top: '15%' }
        };
        chart.setOption(option);

        // 响应窗口大小变化
        window.addEventListener('resize', function () {
            if (chart && !chart.isDisposed()) {
                chart.resize();
            }
        });
    };

    /**
     * 更新知识点掌握进度
     */
    window.updateKnowledgeProgress = function (data) {
        var container = safeQuerySelector('#page-student-analytics .knowledge-item');
        if (!container || !data) return;

        var parent = container.parentElement;
        if (!parent) return;

        var html = '';
        data.forEach(function (item) {
            var colorClass = item.rate >= 80 ? 'green' : item.rate >= 60 ? 'blue' : 'orange';
            var textColor = item.rate >= 80 ? 'var(--accent-600)' : item.rate >= 60 ? 'var(--primary-500)' : 'var(--warning)';
            html += '<div class="knowledge-item" data-course="管理科学与应用">' +
                '<div class="knowledge-header">' +
                '<span class="knowledge-name">' + escapeHtml(item.name) + '</span>' +
                '<span class="knowledge-percent" style="color: ' + textColor + ';">' + item.rate + '%</span>' +
                '</div>' +
                '<div class="progress-bar"><div class="progress-fill ' + colorClass + '" style="width: ' + item.rate + '%;"></div></div>' +
                '</div>';
        });
        parent.innerHTML = html;
    };

    /**
     * 更新薄弱环节分析
     */
    window.updateWeakPoints = function (data) {
        var container = safeQuerySelector('#page-student-analytics .alert-card');
        if (!container || !data) return;

        var parent = container.parentElement;
        if (!parent) return;

        var html = '';
        data.forEach(function (item) {
            var alertClass = item.level === 'warning' ? 'warning' : item.level === 'danger' ? 'warning' : item.level === 'info' ? 'info' : 'success';
            var icon = item.level === 'warning' ? '&#x26A0;' : item.level === 'info' ? '&#x1F4A1;' : '&#x2B50;';
            html += '<div class="alert-card ' + alertClass + '" style="margin-bottom: 12px;" data-course="管理科学与应用">' +
                '<div class="alert-icon">' + icon + '</div>' +
                '<div class="alert-content">' +
                '<div class="alert-title">' + escapeHtml(item.title) + '</div>' +
                '<div class="alert-desc">' + escapeHtml(item.desc) + '</div>' +
                '</div></div>';
        });
        parent.innerHTML = html;
    };

    /**
     * 更新学习路径
     */
    window.updateLearningPath = function (data) {
        if (!data) return;
        // 学习路径可视化更新
        var pathContainer = safeQuerySelector('#page-student-analytics .card:last-child .card-body');
        if (!pathContainer) return;

        var html = '<div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">';
        data.forEach(function (item, idx) {
            var bgStyle, textStyle;
            if (item.status === 'done') {
                bgStyle = 'background: var(--accent-50); border: 2px solid var(--accent-300);';
                textStyle = 'color: var(--accent-700);';
            } else if (item.status === 'current') {
                bgStyle = 'background: #fff3e0; border: 2px solid var(--warning); animation: pulse 2s infinite;';
                textStyle = 'color: #e65100;';
            } else {
                bgStyle = 'background: var(--gray-50); border: 2px dashed var(--gray-300);';
                textStyle = 'color: var(--gray-500);';
            }

            html += '<div style="' + bgStyle + ' border-radius: var(--radius-md); padding: 12px 20px; text-align: center;">' +
                '<div style="font-size: 12px; color: var(--gray-500); margin-bottom: 4px;">' + escapeHtml(item.statusLabel) + '</div>' +
                '<div style="font-size: 14px; font-weight: 600; ' + textStyle + '">' + escapeHtml(item.name) + '</div>' +
                '</div>';

            if (idx < data.length - 1) {
                html += '<div style="font-size: 20px; color: var(--gray-400);">&#x2192;</div>';
            }
        });
        html += '</div>';
        pathContainer.innerHTML = html;
    };

    // ==================== 7. 学生知识库 ====================

    /**
     * 初始化知识库搜索
     */
    window.initKnowledgeSearch = function () {
        var page = safeQuerySelector('#page-student-knowledge');
        if (!page) return;

        var searchInput = page.querySelector('.form-input[placeholder*="搜索"]');
        if (!searchInput) return;

        searchInput.addEventListener('input', function () {
            var keyword = this.value.trim().toLowerCase();

            // 搜索课件卡片
            var cards = page.querySelectorAll('.card-body .card[onclick]');
            cards.forEach(function (card) {
                if (!keyword) {
                    card.style.display = '';
                    return;
                }
                var text = card.textContent.toLowerCase();
                card.style.display = text.indexOf(keyword) !== -1 ? '' : 'none';
            });

            // 搜索教材表格
            var table = page.querySelector('.data-table');
            if (table) {
                var rows = table.querySelectorAll('tbody tr');
                rows.forEach(function (row) {
                    if (!keyword) {
                        row.style.display = '';
                        return;
                    }
                    var text = row.textContent.toLowerCase();
                    row.style.display = text.indexOf(keyword) !== -1 ? '' : 'none';
                });
            }
        });
    };

    /**
     * 初始化知识库筛选标签
     */
    window.initKnowledgeFilterTabs = function () {
        var page = safeQuerySelector('#page-student-knowledge');
        if (!page) return;

        var filterCard = page.querySelector('.card.mb-24');
        if (!filterCard) return;

        var btns = filterCard.querySelectorAll('.btn-sm');
        btns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                btns.forEach(function (b) {
                    b.className = 'btn btn-outline btn-sm';
                });
                this.className = 'btn btn-primary btn-sm';
                this.style.background = 'var(--primary-500)';

                var filterText = this.textContent.trim();
                var allCards = page.querySelectorAll('.card.mb-24');

                allCards.forEach(function (card) {
                    var header = card.querySelector('.card-title');
                    if (!header) return;
                    var title = header.textContent;

                    if (filterText === '全部') {
                        card.style.display = '';
                    } else if (filterText === '教师课件' && title.indexOf('教师课件') !== -1) {
                        card.style.display = '';
                    } else if (filterText === '教材资料' && title.indexOf('教材') !== -1) {
                        card.style.display = '';
                    } else if (filterText === '参考书目' && title.indexOf('参考书目') !== -1) {
                        card.style.display = '';
                    } else {
                        // 不隐藏筛选栏本身
                        if (card !== filterCard) {
                            card.style.display = 'none';
                        }
                    }
                });
            });
        });
    };

    // ==================== 8. 学生错题本 ====================

    /**
     * 初始化错题本科目筛选
     */
    window.initMistakesSubjectFilter = function () {
        var page = safeQuerySelector('#page-student-mistakes');
        if (!page) return;

        var select = page.querySelector('.form-select');
        if (!select) return;

        select.addEventListener('change', function () {
            var subject = this.value;
            var cards = page.querySelectorAll('#viewByReason .card, #viewByKnowledge .card');

            cards.forEach(function (card) {
                if (subject === '全部科目') {
                    card.style.display = '';
                } else {
                    var text = card.textContent;
                    if (text.indexOf(subject) !== -1 || text.indexOf('数据结构') !== -1 || text.indexOf('算法') !== -1) {
                        card.style.display = '';
                    } else {
                        card.style.display = 'none';
                    }
                }
            });
        });
    };

    /**
     * 增强 toggleExpand - 展开/收起错题详情
     */
    var _originalToggleExpand = window.toggleExpand;
    window.toggleExpand = function (btn) {
        var card = btn.closest('.card');
        if (!card) return;

        var body = card.querySelector('.card-body');
        var isExpanded = btn.textContent.indexOf('收起') !== -1;

        if (isExpanded) {
            btn.textContent = '展开全部';
            // 隐藏多余的错题项（保留第一个）
            var items = body.querySelectorAll('div[style*="border-bottom"]');
            for (var i = 1; i < items.length; i++) {
                items[i].style.display = 'none';
            }
            // 隐藏"查看更多"按钮
            var moreBtns = body.querySelectorAll('button[onclick*="showMoreMistakes"]');
            moreBtns.forEach(function (b) { b.style.display = ''; });
        } else {
            btn.textContent = '收起全部';
            // 显示所有错题项
            var items = body.querySelectorAll('div[style*="border-bottom"]');
            items.forEach(function (item) { item.style.display = ''; });
            // 隐藏"查看更多"按钮
            var moreBtns = body.querySelectorAll('button[onclick*="showMoreMistakes"]');
            moreBtns.forEach(function (b) { b.style.display = 'none'; });
        }
    };

    /**
     * 增强 showMoreMistakes - 加载更多错题
     */
    var _originalShowMoreMistakes = window.showMoreMistakes;
    window.showMoreMistakes = function (btn) {
        var card = btn.closest('.card');
        if (!card) return;

        var header = card.querySelector('.card-title');
        var categoryName = header ? header.textContent.trim() : '';

        // 查找匹配的模拟数据
        var moreData = null;
        if (categoryName.indexOf('概念理解') !== -1) {
            moreData = MOCK.moreMistakes['概念理解错误'];
        } else if (categoryName.indexOf('计算错误') !== -1) {
            moreData = MOCK.moreMistakes['计算错误'];
        }

        if (!moreData || moreData.length === 0) {
            showToast('没有更多错题了');
            btn.style.display = 'none';
            return;
        }

        var body = card.querySelector('.card-body');
        if (!body) return;

        // 移除"查看更多"按钮
        var moreContainer = btn.parentElement;
        if (moreContainer) moreContainer.remove();

        // 添加更多错题
        moreData.forEach(function (item) {
            var div = document.createElement('div');
            div.style.cssText = 'border-bottom: 1px solid var(--gray-100); padding: 16px 20px;';
            div.innerHTML =
                '<div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 16px;">' +
                '<div style="flex: 1;">' +
                '<div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">' +
                '<span class="badge" style="background: var(--primary-50); color: var(--primary-600);">' + escapeHtml(item.subject) + '</span>' +
                '<span class="badge" style="background: #e8f5e9; color: #2e7d32;">' + escapeHtml(item.knowledge) + '</span>' +
                '<span style="font-size: 12px; color: var(--gray-400);">来自：' + escapeHtml(item.source) + '</span>' +
                '</div>' +
                '<div style="font-size: 14px; color: var(--gray-800); line-height: 1.6;">' +
                '<strong>题目：</strong>' + escapeHtml(item.question) +
                '</div>' +
                '<div style="margin-top: 10px; padding: 10px; background: #fff3e0; border-radius: var(--radius-sm); font-size: 13px;">' +
                '<div style="color: #e65100; font-weight: 500; margin-bottom: 4px;">&#x26A0; 错误分析：</div>' +
                '<div style="color: #5d4037;">' + escapeHtml(item.analysis) + '</div>' +
                '</div></div>' +
                '<div style="display: flex; flex-direction: column; gap: 8px;">' +
                '<button class="btn btn-sm btn-outline" style="font-size: 12px;" onclick="viewMistakeDetail(this)">&#x1F4DD; 查看详情</button>' +
                '<button class="btn btn-sm btn-primary" style="font-size: 12px;" onclick="retryMistake(this)">&#x1F504; 重新练习</button>' +
                '</div></div>';
            body.appendChild(div);
        });

        showToast('已加载 ' + moreData.length + ' 条更多错题');
    };

    // ==================== 9. 学生知识点收藏 ====================

    /**
     * 初始化收藏章节筛选
     */
    window.initBookmarksChapterFilter = function () {
        var page = safeQuerySelector('#page-student-bookmarks');
        if (!page) return;

        var select = page.querySelector('.form-select');
        if (!select) return;

        select.addEventListener('change', function () {
            var chapter = this.value;
            var items = page.querySelectorAll('.card-body > div[style*="border-bottom"], .card-body > div[style*="padding: 16px"]');

            items.forEach(function (item) {
                if (chapter === '全部章节') {
                    item.style.display = '';
                } else {
                    var text = item.textContent;
                    if (text.indexOf(chapter.replace(/第.*章\s*-\s*/, '')) !== -1 || text.indexOf(chapter) !== -1) {
                        item.style.display = '';
                    } else {
                        item.style.display = 'none';
                    }
                }
            });
        });
    };

    /**
     * 增强 viewKnowledgeDetail - 根据知识点名称生成具体内容
     */
    var _originalViewKnowledgeDetail = window.viewKnowledgeDetail;
    window.viewKnowledgeDetail = function (btn) {
        var item = btn.closest('[data-course]') || btn.closest('div[style*="border-bottom"]') || btn.closest('div[style*="padding: 16px"]');
        if (!item) return;

        var titleEl = item.querySelector('[style*="font-weight: 600"]') || item.querySelector('[style*="font-size: 15px"]');
        var title = titleEl ? titleEl.textContent.trim() : '未知知识点';

        // 根据知识点名称生成特定内容
        var knowledgeContent = getKnowledgeContent(title);

        var statusBadge = item.querySelector('.badge');
        var status = statusBadge ? statusBadge.textContent.trim() : '需复习';

        var sourceEl = item.querySelector('[style*="font-size: 13px"]');
        var source = sourceEl ? sourceEl.textContent.trim() : '';

        currentKnowledge = { title: title, status: status, source: source };

        var contentHtml =
            '<div style="margin-bottom: 20px;">' +
            '<div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">' +
            '<span style="color: var(--warning); font-size: 24px;">&#x2605;</span>' +
            '<span style="font-size: 18px; font-weight: 600; color: var(--gray-800);">' + escapeHtml(title) + '</span>' +
            '<span class="badge" style="background: ' + (status === '已掌握' ? '#e8f5e9' : '#fff3e0') + '; color: ' + (status === '已掌握' ? '#2e7d32' : '#e65100') + ';">' + escapeHtml(status) + '</span>' +
            '</div>' +
            '<div style="font-size: 13px; color: var(--gray-500); margin-bottom: 12px;">' + escapeHtml(source) + '</div>' +
            '</div>' +
            '<div style="background: var(--gray-50); border-radius: var(--radius-md); padding: 16px; margin-bottom: 20px;">' +
            '<div style="font-size: 13px; font-weight: 600; color: var(--gray-600); margin-bottom: 12px;">&#x1F4DA; 知识点详解</div>' +
            '<div style="font-size: 14px; color: var(--gray-700); line-height: 1.8;">' + knowledgeContent + '</div>' +
            '</div>' +
            '<div style="background: #e3f2fd; border-radius: var(--radius-md); padding: 16px; border: 1px solid rgba(33,150,243,0.2);">' +
            '<div style="font-size: 13px; font-weight: 600; color: #1565c0; margin-bottom: 8px;">&#x1F4A1; 学习建议</div>' +
            '<div style="font-size: 14px; color: #283593; line-height: 1.7;">' +
            '建议先复习教材相关章节，理解基本概念后通过练习题巩固。可以点击"去练习"按钮选择题目进行练习。' +
            '</div></div>';

        var detailContent = safeQuerySelector('#knowledge-detail-content');
        if (detailContent) {
            detailContent.innerHTML = contentHtml;
        }
        openModal('knowledgeDetail');
    };

    function getKnowledgeContent(title) {
        var contents = {
            '决策树分析方法': '<p style="margin-bottom: 12px;"><strong>决策树（Decision Tree）</strong>是管理科学中常用的决策支持工具。</p>' +
                '<p style="margin-bottom: 12px;"><strong>核心思路：</strong>通过决策节点、机会节点和终结点的树状结构，整合资源代价、风险与随机事件结果。</p>' +
                '<p style="margin-bottom: 12px;"><strong>期望值计算：</strong>EMV = Σ(概率 × 收益)。如成功概率60%，收益200万；失败概率40%，损失80万 → EMV = 200×0.6 + (-80)×0.4 = 88万。</p>' +
                '<p><strong>决策准则：</strong>EMV > 0 则投资；同时建议补充乐观准则、悲观准则和最小后悔值准则对比分析。</p>',
            '管理的四大职能': '<p style="margin-bottom: 12px;"><strong>计划（Planning）：</strong>确定目标、制定方案、编制预算，是管理的首要职能。</p>' +
                '<p style="margin-bottom: 12px;"><strong>组织（Organizing）：</strong>设计组织结构、分配权责、配置资源。</p>' +
                '<p style="margin-bottom: 12px;"><strong>领导（Leading）：</strong>指挥、激励、协调、沟通，调动人员积极性。</p>' +
                '<p><strong>控制（Controlling）：</strong>设定标准、衡量绩效、纠正偏差，确保目标实现。四者构成PDCA管理循环。</p>',
            'PEST-G宏观环境分析': '<p style="margin-bottom: 12px;"><strong>PEST-G模型</strong>是宏观环境分析的重要工具：</p>' +
                '<ul style="margin-left: 20px; margin-top: 8px;">' +
                '<li><strong>P（Political）：</strong>政治法律环境</li>' +
                '<li><strong>E（Economic）：</strong>经济环境</li>' +
                '<li><strong>S（Social）：</strong>社会文化环境</li>' +
                '<li><strong>T（Technological）：</strong>技术环境</li>' +
                '<li><strong>G（Global）：</strong>全球化环境</li>' +
                '</ul>',
            'SWOT战略分析': '<p style="margin-bottom: 12px;"><strong>SWOT</strong>是内外环境综合分析工具：</p>' +
                '<ul style="margin-left: 20px; margin-top: 8px;">' +
                '<li><strong>S（Strengths）：</strong>内部优势</li>' +
                '<li><strong>W（Weaknesses）：</strong>内部劣势</li>' +
                '<li><strong>O（Opportunities）：</strong>外部机会</li>' +
                '<li><strong>T（Threats）：</strong>外部威胁</li>' +
                '</ul><p>形成SO/WO/ST/WT四种战略组合。</p>',
            '马斯洛需要层次理论': '<p style="margin-bottom: 12px;"><strong>五层次（由低到高）：</strong></p>' +
                '<ol style="margin-left: 20px; margin-top: 8px;">' +
                '<li>生理需要（基本生存）</li><li>安全需要（稳定保障）</li>' +
                '<li>社交需要（归属感）</li><li>尊重需要（认可地位）</li>' +
                '<li>自我实现需要（潜能发挥）</li></ol>' +
                '<p>核心观点：需要逐层满足，未满足的需要是激励因素。</p>',
            '霍桑实验启示': '<p style="margin-bottom: 12px;"><strong>霍桑实验</strong>（1924-1932）由梅奥主持，颠覆了古典管理理论。</p>' +
                '<p style="margin-bottom: 12px;"><strong>核心发现：</strong>工人是"社会人"而非"经济人"，非正式组织影响生产效率。</p>' +
                '<p><strong>启示：</strong>新型领导能力在于提高工人满意度，关注人际关系和团队氛围。</p>',
            '排队论应用': '<p style="margin-bottom: 12px;"><strong>排队论（Queuing Theory）</strong>研究服务系统的效率优化。</p>' +
                '<p style="margin-bottom: 12px;"><strong>核心概念：</strong>顾客到达率（λ）、服务率（μ）、系统利用率（ρ=λ/μ）。</p>' +
                '<p><strong>关键指标：</strong>平均等待时间、平均队列长度、系统空闲概率。适用于物流分拣、银行窗口、呼叫中心等场景。</p>'
        };

        if (contents[title]) return contents[title];

        return '<p style="margin-bottom: 12px;"><strong>' + escapeHtml(title) + '</strong>是本课程的核心知识点之一。</p>' +
            '<p style="margin-bottom: 12px;"><strong>核心概念：</strong>理解该知识点的基本原理和应用场景。</p>' +
            '<p style="margin-bottom: 12px;"><strong>常见应用：</strong>在算法设计、数据结构实现中有广泛应用。</p>' +
            '<p><strong>学习要点：</strong>掌握基本概念和原理，理解典型应用场景，能够独立完成相关编程题。</p>';
    }

    // ==================== 10. 学生批改结果 ====================

    /**
     * 初始化结果统计 - 从表格数据动态计算
     */
    window.initResultStats = function () {
        var table = safeQuerySelector('#result-table');
        if (!table) return;

        var rows = table.querySelectorAll('tbody tr');
        var scores = [];
        rows.forEach(function (row) {
            var cells = row.querySelectorAll('td');
            var scoreText = cells[3] ? cells[3].textContent.trim() : '';
            var match = scoreText.match(/(\d+)\s*\/\s*(\d+)/);
            if (match) {
                scores.push(parseInt(match[1]));
            }
        });

        if (scores.length === 0) return;

        var total = scores.length;
        var sum = scores.reduce(function (a, b) { return a + b; }, 0);
        var avg = (sum / total).toFixed(1);
        var max = Math.max.apply(null, scores);
        var min = Math.min.apply(null, scores);

        var statCards = safeQuerySelectorAll('#page-student-result .stat-value');
        if (statCards.length >= 4) {
            statCards[0].textContent = total;
            statCards[1].textContent = avg;
            statCards[2].textContent = max;
            statCards[3].textContent = min;
        }
    };

    /**
     * 增强 viewResultDetail - 根据不同作业加载不同题目
     */
    var _originalViewResultDetail = window.viewResultDetail;
    window.viewResultDetail = function (chapter, score, date) {
        // 调用原始逻辑
        if (_originalViewResultDetail) {
            _originalViewResultDetail(chapter, score, date);
        }

        // 根据章节加载不同的题目内容
        var questionData = getResultQuestions(chapter);
        if (!questionData) return;

        var detailBody = safeQuerySelector('#page-student-result-detail .grading-detail-body');
        if (!detailBody) return;

        var html = '';
        questionData.forEach(function (q) {
            var scoreClass = q.type === 'correct' ? 'correct' : q.type === 'partial' ? 'partial' : 'wrong';
            var answerClass = q.type === 'correct' ? 'correct-answer' : q.type === 'wrong' ? 'wrong-answer' : '';

            html += '<div class="question-card">' +
                '<div class="question-header">' +
                '<span class="question-title">' + escapeHtml(q.title) + '</span>' +
                '<span class="question-score ' + scoreClass + '">' + escapeHtml(q.score) + '</span>' +
                '</div>' +
                '<div class="question-body">' +
                '<div class="answer-block"><div class="answer-label">题目内容</div>' +
                '<div class="answer-text">' + escapeHtml(q.question).replace(/\n/g, '<br>') + '</div></div>' +
                '<div class="answer-block"><div class="answer-label">学生答案</div>' +
                '<div class="answer-text ' + answerClass + '">' + escapeHtml(q.studentAnswer).replace(/\n/g, '<br>') + '</div></div>' +
                '<div class="answer-block"><div class="answer-label">参考答案</div>' +
                '<div class="answer-text">' + escapeHtml(q.refAnswer).replace(/\n/g, '<br>') + '</div></div>' +
                '<div class="ai-feedback"><div class="ai-label">&#x1F916; AI 批改分析</div>' +
                '<div class="ai-text">' + escapeHtml(q.aiFeedback) + '</div></div>' +
                '</div></div>';
        });

        detailBody.innerHTML = html;
    };

    function getResultQuestions(chapter) {
        var questions = {
            '第一章': [
                { title: '第1题：简答题（10分）', score: '+10 / 10', type: 'correct', question: '请简述管理的四大基本职能。', studentAnswer: '计划、组织、领导、控制。四者构成管理循环，相互联系相互制约。', refAnswer: '计划、组织、领导、控制构成闭环管理过程。', aiFeedback: '回答完整准确，对四大职能的关系理解透彻。' },
                { title: '第2题：选择题（5分）', score: '+5 / 5', type: 'correct', question: '"管理就是决策"这一观点是谁提出的？\nA. 泰罗  B. 西蒙  C. 法约尔  D. 梅奥', studentAnswer: 'B. 西蒙', refAnswer: 'B. 赫伯特·西蒙', aiFeedback: '回答正确。西蒙因决策理论获得1978年诺贝尔经济学奖。' },
                { title: '第3题：计算题（10分）', score: '+8 / 10', type: 'partial', question: '某项目成功概率0.6，收益300万；失败概率0.4，损失120万。请用期望值法分析是否应投资。', studentAnswer: 'EMV=300×0.6+(-120)×0.4=180-48=132万>0，应投资。', refAnswer: 'EMV=132万>0，应投资。建议补充敏感度分析。', aiFeedback: '计算正确，但缺少对不同风险偏好下的决策建议分析。' }
            ],
            '第二章': [
                { title: '第1题：简答题（10分）', score: '+8 / 10', type: 'partial', question: '简述泰罗科学管理理论的核心内容。', studentAnswer: '科学管理的核心是提高劳动生产率，通过标准化工作方法、差别计件工资制和职能工长制来实现。', refAnswer: '科学管理四原则：用科学方法代替经验、科学选拔培训工人、与工人合作、管理者与工人分工。', aiFeedback: '基本正确，但遗漏了科学管理的四原则内容。' },
                { title: '第2题：分析题（15分）', score: '+12 / 15', type: 'partial', question: '分析霍桑实验对管理学的启示。', studentAnswer: '霍桑实验发现了社会因素对生产效率的影响，提出"社会人"假设。', refAnswer: '三个核心发现：社会人假设、非正式组织、人际关系的重要性。', aiFeedback: '核心观点正确，但缺少对实验过程和具体发现的详细描述。' },
                { title: '第3题：选择题（5分）', score: '+5 / 5', type: 'correct', question: '法约尔提出的管理原则有几条？', studentAnswer: '14条', refAnswer: '14条', aiFeedback: '回答正确。法约尔在《工业管理与一般管理》中提出了14条管理原则。' }
            ],
            '第三章': [
                { title: '第1题：简答题（10分）', score: '+10 / 10', type: 'correct', question: '简述不确定型决策的五种准则。', studentAnswer: '乐观准则（maxmax）、悲观准则（maxmin）、等概率准则（Laplace）、最小后悔值准则（Savage）、折衷准则（Hurwicz）。', refAnswer: '五种决策准则各有适用场景。', aiFeedback: '回答完整准确，五种准则列举齐全。' },
                { title: '第2题：分析题（15分）', score: '+10 / 15', type: 'partial', question: '用PEST-G模型分析新能源汽车行业的宏观环境。', studentAnswer: '列举了政策和经济的部分因素。', refAnswer: '需覆盖五个维度的全面分析。', aiFeedback: '分析框架正确但覆盖不全面，技术和全球化维度分析不足。' },
                { title: '第3题：选择题（5分）', score: '+5 / 5', type: 'correct', question: 'SWOT中的O代表什么？', studentAnswer: 'Opportunities（机会）', refAnswer: 'Opportunities', aiFeedback: '回答正确。O属于外部环境分析中的机会因素。' }
            ]
        };

        return questions[chapter] || questions['第三章'];
    }

    // ==================== 初始化绑定 ====================

    function bindTeacherDashboard() {
        // 绑定趋势图切换按钮
        var page = safeQuerySelector('#page-teacher-dashboard');
        if (!page) return;

        var trendBtns = page.querySelectorAll('.bar-chart');
        if (trendBtns.length > 0) {
            var cardHeader = trendBtns[0].closest('.card').querySelector('.card-header');
            if (cardHeader) {
                var btns = cardHeader.querySelectorAll('.btn');
                btns.forEach(function (btn) {
                    btn.addEventListener('click', function () {
                        var period = this.textContent.trim() === '周' ? 'week' : 'month';
                        window.switchDashboardTrend(period);
                    });
                });
            }
        }

        // 绑定"查看全部"按钮
        var viewAllBtn = page.querySelector('.btn-outline');
        if (viewAllBtn && viewAllBtn.textContent.trim() === '查看全部') {
            viewAllBtn.addEventListener('click', function () {
                switchPage('teacher', 'grading');
            });
        }

        // 添加 id="teacher-recent-gradings" 到最近批改记录的 card-body
        var recentCards = page.querySelectorAll('.card');
        recentCards.forEach(function (card) {
            var header = card.querySelector('.card-title');
            if (header && header.textContent.trim() === '最近批改记录') {
                var body = card.querySelector('.card-body');
                if (body && !body.id) {
                    body.id = 'teacher-recent-gradings';
                }
            }
        });
    }

    function bindTeacherHomework() {
        // 添加 data-status 属性到表格行
        var table = safeQuerySelector('#page-teacher-homework .data-table');
        if (!table) return;

        var rows = table.querySelectorAll('tbody tr');
        rows.forEach(function (row, index) {
            var badge = row.querySelector('.badge');
            if (badge) {
                var statusText = badge.textContent.trim();
                var statusMap = {
                    '进行中': 'active', '收集中': 'collecting', '已截止': 'closed',
                    '已完成': 'completed', '已批改': 'graded'
                };
                row.setAttribute('data-status', statusMap[statusText] || statusText);
            }

            // 绑定操作按钮
            var actionBtns = row.querySelectorAll('.btn-sm');
            actionBtns.forEach(function (btn) {
                var text = btn.textContent.trim();
                if (text === '查看') {
                    btn.setAttribute('onclick', 'viewHomeworkDetail(' + index + ')');
                } else if (text === '批改') {
                    btn.setAttribute('onclick', 'gradeHomework(' + index + ')');
                } else if (text === '分析') {
                    btn.setAttribute('onclick', 'analyzeHomework(' + index + ')');
                } else if (text === '编辑') {
                    btn.setAttribute('onclick', 'editHomework(' + index + ')');
                }
            });
        });

        // 初始化标签页
        window.initHomeworkTabs();
    }

    function bindTeacherGrading() {
        // 绑定"重新批改"和"确认全部通过"按钮
        var page = safeQuerySelector('#page-teacher-grading');
        if (!page) return;

        var headerBtns = page.querySelectorAll('.page-header .btn');
        headerBtns.forEach(function (btn) {
            var text = btn.textContent.trim();
            if (text.indexOf('重新批改') !== -1) {
                btn.setAttribute('onclick', 'regradeAll()');
            } else if (text.indexOf('确认全部通过') !== -1) {
                btn.setAttribute('onclick', 'approveAllGrading()');
            }
        });

        // 绑定上传答案弹窗中的文件上传区域
        var uploadModal = safeQuerySelector('#modal-uploadAnswer');
        if (uploadModal) {
            var uploadZone = uploadModal.querySelector('div[style*="dashed"]');
            var fileInput = uploadModal.querySelector('input[type="file"]');
            if (uploadZone && fileInput) {
                uploadZone.addEventListener('click', function (e) {
                    if (e.target === fileInput) return;
                    fileInput.click();
                });

                fileInput.addEventListener('change', function () {
                    if (this.files && this.files.length > 0) {
                        showToast('已选择文件：' + this.files[0].name);
                    }
                });
            }

            // 绑定删除按钮
            var deleteBtn = uploadModal.querySelector('button[style*="danger"]');
            if (deleteBtn) {
                deleteBtn.setAttribute('onclick', 'deleteUploadedAnswer()');
            }

            // 绑定提交按钮
            var submitBtn = uploadModal.querySelector('.modal-footer .btn-primary');
            if (submitBtn) {
                submitBtn.setAttribute('onclick', 'uploadAnswerSubmit()');
            }
        }

        // 绑定评分标准弹窗中的"添加评分项"按钮
        var scoringModal = safeQuerySelector('#modal-setScoring');
        if (scoringModal) {
            var addBtn = scoringModal.querySelector('.btn-outline');
            if (addBtn && addBtn.textContent.indexOf('添加评分项') !== -1) {
                addBtn.setAttribute('onclick', 'addScoringItem()');
            }
        }
    }

    function bindTeacherKnowledge() {
        // 绑定文档表格中的预览和删除按钮
        var table = safeQuerySelector('#page-teacher-knowledge .data-table');
        if (!table) return;

        var rows = table.querySelectorAll('tbody tr');
        rows.forEach(function (row, index) {
            var btns = row.querySelectorAll('.btn-sm');
            btns.forEach(function (btn) {
                if (btn.textContent.trim() === '预览' && !btn.disabled) {
                    btn.setAttribute('onclick', 'previewKnowledgeDoc(' + index + ')');
                } else if (btn.textContent.trim() === '删除') {
                    btn.setAttribute('onclick', 'deleteKnowledgeDoc(' + (index + 1) + ', this)');
                }
            });
        });

        // 绑定搜索框
        var searchInput = safeQuerySelector('#page-teacher-knowledge .form-input[placeholder*="搜索"]');
        if (searchInput) {
            var searchBtn = searchInput.parentElement.querySelector('.btn');
            if (searchBtn) {
                searchBtn.addEventListener('click', function () {
                    window.searchKnowledgeDocs(searchInput.value);
                });
            }
            searchInput.addEventListener('keyup', function (e) {
                if (e.key === 'Enter') {
                    window.searchKnowledgeDocs(this.value);
                }
            });
        }

        // 初始化上传区域
        window.initKnowledgeUpload();
    }

    function bindTeacherAnalytics() {
        // 绑定"生成分析"按钮
        var page = safeQuerySelector('#page-teacher-analytics');
        if (!page) return;

        var generateBtn = page.querySelector('.btn-primary');
        if (generateBtn && generateBtn.textContent.indexOf('生成分析') !== -1) {
            generateBtn.setAttribute('onclick', 'generateAnalysis()');
        }

        // 绑定"导出报表"按钮
        var exportBtn = page.querySelector('.btn-outline');
        if (exportBtn && exportBtn.textContent.indexOf('导出报表') !== -1) {
            exportBtn.setAttribute('onclick', 'exportAnalyticsReport()');
        }

        // 绑定班级/作业选择下拉
        var selects = page.querySelectorAll('.form-select');
        selects.forEach(function (select) {
            select.addEventListener('change', function () {
                // 选择变化时可以自动触发分析
            });
        });

        // 绑定错题分析章节选择
        var tabMistakes = safeQuerySelector('#tabMistakes');
        if (tabMistakes) {
            var chapterSelect = tabMistakes.querySelector('.form-select');
            if (chapterSelect) {
                chapterSelect.addEventListener('change', function () {
                    window.switchAnalyticsChapter(this.value);
                });
            }
        }
    }

    function bindStudentAnalytics() {
        // 尝试初始化 ECharts 图表
        window.initStudentAnalyticsChart();
    }

    function bindStudentKnowledge() {
        window.initKnowledgeSearch();
        window.initKnowledgeFilterTabs();
    }

    function bindStudentMistakes() {
        window.initMistakesSubjectFilter();

        // 绑定缺失的详情/练习按钮
        var page = safeQuerySelector('#page-student-mistakes');
        if (!page) return;

        var viewByKnowledge = safeQuerySelector('#viewByKnowledge');
        if (viewByKnowledge) {
            var cards = viewByKnowledge.querySelectorAll('.card');
            cards.forEach(function (card) {
                var title = card.querySelector('.card-title');
                if (title && (title.textContent.trim() === '决策理论' || title.textContent.trim() === '管理职能')) {
                    var btns = card.querySelectorAll('.btn-sm');
                    btns.forEach(function (btn) {
                        var text = btn.textContent.trim();
                        if (text.indexOf('详情') !== -1 && !btn.getAttribute('onclick')) {
                            btn.setAttribute('onclick', 'viewMistakeDetail(this)');
                    }
                    if (text.indexOf('练习') !== -1 && !btn.getAttribute('onclick')) {
                        btn.setAttribute('onclick', 'retryMistake(this)');
                    }
                });
            }
        });
    }

    function bindStudentBookmarks() {
        window.initBookmarksChapterFilter();
    }

    function bindStudentResult() {
        window.initResultStats();
    }

    // ==================== 增强数据加载函数 ====================

    // 增强 loadTeacherDashboard - API 失败时使用模拟数据
    var _originalLoadTeacherDashboard = window.loadTeacherDashboard;
    window.loadTeacherDashboard = function () {
        if (_originalLoadTeacherDashboard) {
            _originalLoadTeacherDashboard().catch(function () {
                loadTeacherDashboardMock();
            });
        } else {
            loadTeacherDashboardMock();
        }
    };

    function loadTeacherDashboardMock() {
        // 更新统计卡片
        var statCards = safeQuerySelectorAll('#page-teacher-dashboard .stat-value');
        if (statCards.length >= 4) {
            statCards[0].textContent = '12';
            statCards[1].textContent = '86';
            statCards[2].textContent = '156';
            statCards[3].textContent = '82.5';
        }

        // 更新最近批改记录
        var recentEl = safeQuerySelector('#teacher-recent-gradings');
        if (recentEl) {
            var html = '';
            MOCK.recentGradings.forEach(function (g) {
                var icon, meta, iconBg, iconColor;
                if (g.status === 'done') {
                    icon = '&#x2705;'; meta = '批改完成'; iconBg = 'var(--accent-50)'; iconColor = 'var(--accent-600)';
                } else if (g.status === 'grading') {
                    icon = '&#x23F3;'; meta = 'AI批改中...'; iconBg = '#fff3e0'; iconColor = 'var(--warning)';
                } else if (g.status === 'review') {
                    icon = '&#x26A0;'; meta = '需人工复核'; iconBg = '#ffebee'; iconColor = 'var(--danger)';
                } else {
                    icon = '&#x23F3;'; meta = '等待批改'; iconBg = '#fff3e0'; iconColor = 'var(--warning)';
                }

                var scoreText = g.score !== '--' ? '得分 ' + g.score + '/100' : meta;
                html += '<div class="list-item">' +
                    '<div class="list-item-icon" style="background: ' + iconBg + '; color: ' + iconColor + ';">' + icon + '</div>' +
                    '<div class="list-item-content">' +
                    '<div class="list-item-title">' + escapeHtml(g.name) + ' - ' + escapeHtml(g.homework) + '</div>' +
                    '<div class="list-item-meta">' + meta + (g.score !== '--' ? ' &middot; 得分 ' + g.score + '/100' : '') + '</div>' +
                    '</div></div>';
            });
            recentEl.innerHTML = html;
        }
    }

    // 增强 loadTeacherAnalytics - API 失败时更新 DOM
    var _originalLoadTeacherAnalytics = window.loadTeacherAnalytics;
    window.loadTeacherAnalytics = function () {
        if (_originalLoadTeacherAnalytics) {
            _originalLoadTeacherAnalytics().catch(function () {
                // 使用默认模拟数据更新 DOM
                var defaultData = MOCK.analyticsData['管理科学 2301班']['管理学基础综合测试'];
                if (defaultData) {
                    updateScoreDistribution(defaultData.distribution);
                    updateAnalyticsStats(defaultData);
                    updateRankList(defaultData.rank);
                    updateKnowledgeBars(defaultData.knowledge);
                }
            });
        }
    };

    // 增强 loadStudentAnalysis - API 返回数据时更新 DOM
    var _originalLoadStudentAnalysis = window.loadStudentAnalysis;
    window.loadStudentAnalysis = function () {
        if (_originalLoadStudentAnalysis) {
            _originalLoadStudentAnalysis().then(function () {
                // API 成功后可以在这里更新 DOM
            }).catch(function () {
                // 使用模拟数据
                window.updateKnowledgeProgress([
                    { name: '管理职能', rate: 95 },
                    { name: '决策理论', rate: 88 },
                    { name: '领导理论', rate: 90 },
                    { name: '组织设计', rate: 65 },
                    { name: '控制方法', rate: 58 },
                    { name: '创新管理', rate: 82 }
                ]);

                window.updateWeakPoints([
                    { level: 'warning', title: '组织设计 - 需要加强', desc: '案例分析题中对组织结构的优缺点分析不足。建议重点复习组织设计原则和集权分权理论。' },
                    { level: 'warning', title: '控制方法 - 需要关注', desc: '质量控制方法相关题目错误率较高，建议从PDCA循环基础开始系统复习。' },
                    { level: 'info', title: '决策方法 - 提升空间', desc: '量化决策分析中多次出现计算错误，建议专项练习期望值法和决策树。' },
                    { level: 'success', title: '管理职能 - 掌握优秀', desc: '连续三次作业相关题目全部正确，可以适当挑战更高难度的案例分析。' }
                ]);

                window.updateLearningPath([
                    { name: '管理学导论', status: 'done', statusLabel: '已完成' },
                    { name: '管理思想理论', status: 'done', statusLabel: '已完成' },
                    { name: '决策与计划', status: 'current', statusLabel: '进行中' },
                    { name: '组织与领导', status: 'pending', statusLabel: '待学习' },
                    { name: '控制与创新', status: 'pending', statusLabel: '待学习' }
                ]);
            });
        }
    };

    // ==================== DOMContentLoaded 初始化 ====================

    document.addEventListener('DOMContentLoaded', function () {
        // 教师端绑定
        bindTeacherDashboard();
        bindTeacherHomework();
        bindTeacherGrading();
        bindTeacherKnowledge();
        bindTeacherAnalytics();

        // 学生端绑定
        bindStudentAnalytics();
        bindStudentKnowledge();
        bindStudentMistakes();
        bindStudentBookmarks();
        bindStudentResult();
    });

})();
