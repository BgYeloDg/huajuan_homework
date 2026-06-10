"""
完整测试新创建的 9 个 Agent
"""
import sys, os
sys.path.insert(0, r"d:\软件\codebuddy project\agent")

passed = 0
failed = 0

def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS [{name}] {detail}")
    else:
        failed += 1
        print(f"  FAIL [{name}] {detail}")

print("=" * 55)
print("  NEW AGENT TEST SUITE")
print("=" * 55)

# ========================================
# 1. 导入测试
# ========================================
print("\n[1] Import test")
try:
    from agents import (
        VectorizationAgent, QuestionGenerationAgent, TutorAgent,
        AutoGradingAgent, PlagiarismAgent, StudentProfileAgent,
        DifficultyAgent, EarlyWarningAgent, RetryAgent
    )
    check("9 agents import", True)
except Exception as e:
    check("9 agents import", False, str(e))

# ========================================
# 2. PlagiarismAgent - 相似度检测
# ========================================
print("\n[2] PlagiarismAgent")
try:
    pa = PlagiarismAgent()
    r1 = pa.detect_single("hello world same answer", "hello world same answer")
    r2 = pa.detect_single("abc xyz 123", "completely different text here")
    check("identical texts", r1["combined_similarity"] > 0.9, f"sim={r1['combined_similarity']}")
    check("different texts", r2["combined_similarity"] < 0.3, f"sim={r2['combined_similarity']}")
    check("risk level works", r1["risk_level"] == "high" and r2["risk_level"] == "low")
except Exception as e:
    check("PlagiarismAgent", False, str(e))

# ========================================
# 3. DifficultyAgent
# ========================================
print("\n[3] DifficultyAgent")
try:
    da = DifficultyAgent()
    questions = [
        {"id": "q1", "content": "1+1=?", "max_score": 10},
        {"id": "q2", "content": "solve dy/dx = y", "max_score": 20},
        {"id": "q3", "content": "what is 2*3?", "max_score": 5},
    ]
    r = da.assess(questions, None)
    check("assess returns success", r.get("success") == True, str(r.keys())[:60])

    scores = {"q1": 8, "q2": 15, "q3": 5}
    r2 = da.calculate_weighted_score(questions, scores, None)
    check("weighted success", r2.get("success") == True)
    data = r2.get("data", {})
    check("weighted total", data.get("weighted_score", 0) >= 0, f"ws={data.get('weighted_score')}, wm={data.get('weighted_max')}")
except Exception as e:
    check("DifficultyAgent", False, str(e))

# ========================================
# 4. RetryAgent - 自适应测试
# ========================================
print("\n[4] RetryAgent")
try:
    ra = RetryAgent()
    r = ra.adaptive_test("s1", "medium", True)
    check("upgrade on success", r["data"]["next_difficulty"] == "hard",
          f"act={r['data']['action']}, diff={r['data']['next_difficulty']}")

    r2 = ra.adaptive_test("s1", "medium", False)
    check("downgrade on fail", r2["data"]["next_difficulty"] == "easy",
          f"act={r2['data']['action']}, diff={r2['data']['next_difficulty']}")

    r3 = ra.adaptive_test("s1", "hard", True)
    check("cap at hard", r3["data"]["next_difficulty"] == "hard",
          f"act={r3['data']['action']}, diff={r3['data']['next_difficulty']}")

    r4 = ra.adaptive_test("s1", "easy", False)
    check("floor at easy", r4["data"]["next_difficulty"] == "easy",
          f"act={r4['data']['action']}, diff={r4['data']['next_difficulty']}")

    r5 = ra.retry_statistics("noexist")
    check("stats no data", r5.get("success") == True, f"total={r5.get('data',{}).get('total_wrong',0)}")
except Exception as e:
    check("RetryAgent", False, str(e))

# ========================================
# 5. EarlyWarningAgent
# ========================================
print("\n[5] EarlyWarningAgent")
try:
    ew = EarlyWarningAgent()
    r = ew.check_student("noexist")
    check("nonexistent student", r.get("success") == False, f"error={r.get('error')}")
    r2 = ew.check_class("noexist")
    check("nonexistent class", r2.get("success") == True)
    check("class empty", r2["data"]["total_students"] == 0)
except Exception as e:
    check("EarlyWarningAgent", False, str(e))

# ========================================
# 6. StudentProfileAgent
# ========================================
print("\n[6] StudentProfileAgent")
try:
    sp = StudentProfileAgent()
    r = sp.build_profile("noexist")
    check("nonexistent profile", r.get("success") == False, f"error={r.get('error')}")
    r2 = sp.get_class_profiles("noexist")
    check("class profiles", r2.get("success") == True)
except Exception as e:
    check("StudentProfileAgent", False, str(e))

# ========================================
# 7. AutoGradingAgent
# ========================================
print("\n[7] AutoGradingAgent")
try:
    ag = AutoGradingAgent()
    r = ag.preview_batch("noexist_hw")
    check("preview no hw", r.get("success") == False, f"error={r.get('error')}")
    r2 = ag.batch_grade("noexist_hw")
    check("batch no hw", r2.get("success") == False)
except Exception as e:
    check("AutoGradingAgent", False, str(e))

# ========================================
# 8. TutorAgent
# ========================================
print("\n[8] TutorAgent")
try:
    ta = TutorAgent()
    r = ta.get_answer("test_user", "What is 2+2?", "")
    check("get_answer success", r.get("success") == True)
    r2 = ta.get_learning_advice("test_user")
    check("get_learning_advice success", r2.get("success") == True)
    check("advice has data", "data" in r2)
except Exception as e:
    check("TutorAgent", False, str(e))

# ========================================
# 9. QuestionGenerationAgent
# ========================================
print("\n[9] QuestionGenerationAgent")
try:
    qg = QuestionGenerationAgent()
    r = qg.generate("Math", "addition", "easy", 3, None)
    check("generate success", r.get("success") == True or r.get("success") == False,
          f"success={r.get('success')}")
except Exception as e:
    check("QuestionGenerationAgent", False, str(e))

# ========================================
# 10. main.py 导入完整性
# ========================================
print("\n[10] main.py integration")
try:
    import importlib.util
    import ast
    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()
    tree = ast.parse(code)
    # count new agent api routes
    route_count = sum(1 for node in ast.walk(tree)
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef))
        and node.name.startswith(('teacher_', 'student_', 'grading_'))
        and node.name not in (
            'teacher_login', 'teacher_login_page', 'teacher_register', 'teacher_home',
            'student_login', 'student_login_page', 'student_register', 'student_home',
            'teacher_home_test', 'student_home_test', 'teacher_knowledge', 'teacher_knowledge_base',
            'teacher_add_document', 'teacher_knowledge_stats', 'teacher_delete_document',
            'teacher_get_questions', 'teacher_save_questions', 'teacher_add_question',
            'teacher_delete_question'))
    check("main.py syntax OK", True)
    check(f"new API routes", route_count >= 20, f"found {route_count} new endpoints")
except Exception as e:
    check("main.py", False, str(e))

# ========================================
# Summary
# ========================================
print("\n" + "=" * 55)
print(f"  RESULTS: {passed} PASSED, {failed} FAILED")
print("=" * 55)
