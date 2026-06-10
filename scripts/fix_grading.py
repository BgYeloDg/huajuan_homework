"""
修复批改中心破损数据：移除孤立的gradingStudents数组及虚假学生数据，
改为从 classStudentsMap 动态生成。
"""
import re

filepath = r"d:\软件\codebuddy project\agent\static\index.html"

with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

# 找到 window.gradingStudents = [ 的位置（第一个出现）
start_marker = "window.gradingStudents = ["
start_pos = content.find(start_marker)
if start_pos == -1:
    print("ERROR: 找不到 gradingStudents 定义!")
    exit(1)

print(f"找到 gradingStudents 定义位置: {start_pos}")

# 找到紧随其后的第一个 ];
# 但需要找到正确的结束位置 —— 即在孤立的 ]; 之后紧跟 window.currentStudentIndex
# 寻找 window.currentStudentIndex = 0; 的位置
end_marker = "window.currentStudentIndex = 0;"
end_pos = content.find(end_marker, start_pos)
if end_pos == -1:
    print("ERROR: 找不到 currentStudentIndex 定义!")
    exit(1)

print(f"找到 currentStudentIndex 位置: {end_pos}")

# 往回找最近的 ]; —— 这就是 orphaned 数组的结束
# 在 start_pos 和 end_pos 之间寻找所有 ];
search_region = content[start_pos:end_pos]
close_positions = [m.start() for m in re.finditer(r'\];', search_region)]
if not close_positions:
    print("ERROR: 找不到 ];")
    exit(1)

print(f"在gradingStudents区域内找到 {len(close_positions)} 个 ];")

# 我们使用最后一个 ]; 之后到 end_marker 之间的部分
last_close = start_pos + close_positions[-1]
print(f"最后一个 ]; 位置: {last_close}")

# 保留 last_close 到 end_pos 之间的空白部分
tail_blank = content[last_close + 2:end_pos]

# 构建新的替换内容
new_code = """window.gradingStudents = [];

                // ========== 批改中心学生数据（从classStudentsMap动态生成） ==========
                (function initGradingStudents() {
                    var allStudents = [];
                    var classNames = Object.keys(window.classStudentsMap);
                    classNames.forEach(function(className) {
                        var names = window.classStudentsMap[className];
                        names.forEach(function(name, idx) {
                            var status = 'pending';
                            var score = null;
                            var comment = '';
                            var submitTime = '';
                            var duration = '未提交';
                            var hasSubmission = false;

                            if (idx === 0) {
                                status = 'graded';
                                score = 92;
                                comment = '表现优秀，答案完整准确，对数据结构基本概念掌握扎实';
                                submitTime = '2026-05-15 09:30';
                                duration = '45分钟';
                                hasSubmission = true;
                            } else if (idx === 1) {
                                status = 'graded';
                                score = 85;
                                comment = '表现良好，基础知识掌握不错，有小错误需改进';
                                submitTime = '2026-05-15 10:15';
                                duration = '38分钟';
                                hasSubmission = true;
                            } else if (idx === 2) {
                                status = 'graded';
                                score = 78;
                                comment = '中等水平，编程能力需加强，建议多做练习';
                                submitTime = '2026-05-15 11:00';
                                duration = '50分钟';
                                hasSubmission = true;
                            } else if (idx === 3) {
                                status = 'pending';
                                score = null;
                                comment = '';
                                submitTime = '2026-05-15 14:20';
                                duration = '35分钟';
                                hasSubmission = true;
                            } else if (idx === 4) {
                                status = 'not_submitted';
                                score = null;
                                comment = '';
                                submitTime = '';
                                duration = '未提交';
                                hasSubmission = false;
                            }

                            var studentObj = {
                                name: name,
                                className: className,
                                status: status,
                                score: score,
                                totalMax: 100,
                                submitTime: submitTime,
                                duration: duration,
                                comment: comment,
                                questions: []
                            };

                            if (hasSubmission) {
                                var qScore1 = (status === 'graded') ? (8 + Math.floor(idx * 0.5)) : null;
                                var qScore2 = (status === 'graded') ? (12 + Math.floor(idx * 0.8)) : null;
                                studentObj.questions = [
                                    {
                                        type: '简答题', max: 10, score: qScore1, qComment: '',
                                        title: '请简述栈（Stack）和队列（Queue）的区别，并各举一个实际应用场景。',
                                        studentAnswer: '栈是一种后进先出（LIFO）的线性数据结构，队列是一种先进先出（FIFO）的线性数据结构。栈的应用场景包括函数调用栈、表达式求值、括号匹配等；队列的应用场景包括任务调度、消息队列、BFS遍历等。',
                                        refAnswer: '栈（Stack）：后进先出（LIFO），最后插入的元素最先被删除。应用：函数调用栈、撤销操作、括号匹配。队列（Queue）：先进先出（FIFO），最先插入的元素最先被删除。应用：任务调度、消息队列、BFS遍历。',
                                        aiAnalysis: status === 'graded' ? '回答完整准确，正确区分了栈和队列的核心特性（LIFO vs FIFO），并给出了合理的应用场景。表述清晰，逻辑性强。' : '等待AI批改...',
                                        isCorrect: status === 'graded' ? true : null
                                    },
                                    {
                                        type: '编程题', max: 15, score: qScore2, qComment: status === 'graded' ? '注意空间复杂度要求' : '',
                                        title: '实现一个单链表的逆置操作，要求空间复杂度为 O(1)。',
                                        studentAnswer: status === 'graded' ? 'def reverse_list(head):\\n    prev = None\\n    curr = head\\n    while curr:\\n        next_node = curr.next\\n        curr.next = prev\\n        prev = curr\\n        curr = next_node\\n    return prev' : '（待批改）',
                                        refAnswer: 'def reverse_list(head):\\n  prev = None\\n  curr = head\\n  while curr:\\n    next_node = curr.next\\n    curr.next = prev\\n    prev = curr\\n    curr = next_node\\n  return prev',
                                        aiAnalysis: status === 'graded' ? '实现正确，使用三指针法原地逆置，空间复杂度满足O(1)要求。' : '等待AI批改...',
                                        isCorrect: status === 'graded' ? true : null
                                    },
                                    {
                                        type: '选择题', max: 5, score: status === 'graded' ? 5 : null, qComment: '',
                                        title: '以下哪种排序算法在最坏情况下的时间复杂度为 O(n log n)？\\nA. 快速排序  B. 归并排序  C. 冒泡排序  D. 选择排序',
                                        studentAnswer: status === 'graded' ? 'B. 归并排序' : '（待批改）',
                                        refAnswer: 'B. 归并排序',
                                        aiAnalysis: status === 'graded' ? '回答正确。归并排序通过分治策略保证了最坏情况下的时间复杂度为 O(n log n)。' : '等待AI批改...',
                                        isCorrect: status === 'graded' ? true : null
                                    },
                                    {
                                        type: '综合题', max: 20, score: status === 'graded' ? (15 + Math.floor(idx * 0.5)) : null, qComment: '',
                                        title: '给定一个整数数组 nums 和一个目标值 target，请实现查找所有和为 target 的两个数索引组合的函数，要求时间复杂度优于 O(n^2)，并分析算法复杂度。',
                                        studentAnswer: status === 'graded' ? 'def two_sum(nums, target):\\n    hash_map = {}\\n    result = []\\n    for i, num in enumerate(nums):\\n        complement = target - num\\n        if complement in hash_map:\\n            result.append([hash_map[complement], i])\\n        hash_map[num] = i\\n    return result\\n\\n时间复杂度：O(n)，空间复杂度：O(n)。利用哈希表将查找操作从 O(n) 降到 O(1)。' : '（待批改）',
                                        refAnswer: '使用哈希表一次遍历，时间复杂度 O(n)，空间复杂度 O(n)。注意：需处理重复元素情况。',
                                        aiAnalysis: status === 'graded' ? '算法实现正确，使用了哈希表优化查找，时间复杂度分析准确。整体思路清晰，代码规范。' : '等待AI批改...',
                                        isCorrect: status === 'graded' ? true : null
                                    }
                                ];
                            }

                            allStudents.push(studentObj);
                        });
                    });

                    window.gradingStudents = allStudents;
                })();"""

# 替换整个区域
new_content = content[:start_pos] + new_code + tail_blank + content[end_pos:]

with open(filepath, 'w', encoding='utf-8') as f:
    f.write(new_content)

print("SUCCESS: 批改中心数据已修复!")
print(f"移除了 {end_pos - start_pos} 字符的破损数据")
print(f"植入了 {len(new_code)} 字符的动态生成代码")
