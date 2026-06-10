import os
from typing import List, Optional

from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from utils.llm_client import LLMClient

class Question(BaseModel):
    id: int = Field(description="题目序号")
    type: str = Field(description="题目类型：选择题、填空题、判断题、简答题、计算题、编程题")
    content: str = Field(description="题目内容")
    options: Optional[List[str]] = Field(description="选择题选项")
    expected_answer: Optional[str] = Field(description="参考答案")
    score: int = Field(description="题目分值")

class ParsedHomework(BaseModel):
    subject: str = Field(description="作业所属学科")
    topics: List[str] = Field(description="作业涉及的知识点列表")
    questions: List[Question] = Field(description="题目列表")
    total_score: int = Field(description="作业总分")
    student_answer: str = Field(description="学生答案内容")

class ParserAgent:
    def __init__(self):
        self.llm_client: LLMClient = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=ParsedHomework)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('PARSER_MODEL', _default)
        self.prompt = PromptTemplate(
            template="你是一个严谨的作业解析专家，请严格根据以下作业内容提取关键信息，**只提取实际存在的内容，不要添加任何不存在的题目或知识点**。\n\n作业内容：\n{homework_content}\n\n规则：\n1. 只识别作业中明确出现的题目，不要虚构题目\n2. 题目类型只能是：计算题、选择题、填空题、判断题、简答题、编程题、作文题、阅读理解题\n3. 如果是简单的数学表达式（如 2+3=？），统一识别为计算题\n4. 如果没有明确的题目类型标识，根据内容判断最适合的类型\n5. 知识点必须是作业内容中直接涉及的，不要扩展\n6. 学科必须根据内容准确判断，支持小学到高中所有课程：\n   - 数学（算术、代数、几何、概率统计等）\n   - 语文（阅读理解、作文、文言文、诗词等）\n   - 英语（语法、阅读理解、写作、词汇等）\n   - 物理（力学、电学、光学等）\n   - 化学（元素、化学反应、实验等）\n   - 生物（细胞、遗传、生态等）\n   - 历史（中国历史、世界历史等）\n   - 地理（自然地理、人文地理等）\n   - 政治/道法（思想品德、政治理论等）\n   - 科学（小学综合科学）\n7. 如果无法确定学科，默认为综合课程\n\n{format_instructions}",
            input_variables=["homework_content"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def _infer_subject(self, content: str) -> str:
        content = content.strip()
        
        if any(op in content for op in ["+", "-", "*", "/", "=", "(", ")", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]):
            if "x" in content.lower() or "y" in content.lower() or "方程" in content or "函数" in content:
                return "数学"
            return "数学"
        
        chinese_keywords = ["诗", "词", "句", "文", "章", "阅读", "理解", "作文", "默写", "填空", "选择"]
        if any(kw in content for kw in chinese_keywords):
            return "语文"
        
        english_keywords = ["the", "is", "are", "and", "or", "but", "in", "on", "at", "to", "for"]
        if any(kw in content.lower() for kw in english_keywords):
            return "英语"
        
        physics_keywords = ["力", "速度", "加速度", "能量", "电路", "电流", "电压", "电阻", "光", "声"]
        if any(kw in content for kw in physics_keywords):
            return "物理"
        
        chemistry_keywords = ["元素", "反应", "化学", "分子", "原子", "溶液", "酸碱"]
        if any(kw in content for kw in chemistry_keywords):
            return "化学"
        
        biology_keywords = ["细胞", "生物", "遗传", "基因", "生态", "植物", "动物"]
        if any(kw in content for kw in biology_keywords):
            return "生物"
        
        history_keywords = ["朝代", "历史", "事件", "战争", "人物", "年代"]
        if any(kw in content for kw in history_keywords):
            return "历史"
        
        geography_keywords = ["地理", "气候", "地形", "河流", "山脉", "城市"]
        if any(kw in content for kw in geography_keywords):
            return "地理"
        
        return "综合课程"
    
    def _infer_question_type(self, content: str, subject: str) -> str:
        content = content.strip()
        
        if subject == "数学":
            if any(op in content for op in ["+", "-", "*", "/", "=", "(", ")"]):
                return "计算题"
            return "简答题"
        elif subject == "语文":
            if len(content) <= 50 and (content.count("，") > 0 or content.count("。") > 0):
                return "默写题"
            elif "阅读" in content or "理解" in content:
                return "阅读理解题"
            elif "作文" in content:
                return "作文题"
            return "默写题"
        elif subject == "英语":
            if content.count(" ") > 2:
                return "翻译题"
            return "词汇题"
        elif subject in ["物理", "化学", "生物"]:
            if any(op in content for op in ["=", "+", "-", "*", "/"]):
                return "计算题"
            return "简答题"
        else:
            return "简答题"
    
    def parse(self, homework_content: str) -> dict:
        prompt_text = self.prompt.format(homework_content=homework_content)
        
        messages = [
            {"role": "system", "content": "你是一个严谨的作业解析专家，只提取输入内容中实际存在的信息，绝不添加任何不存在的内容。"},
            {"role": "user", "content": prompt_text}
        ]
        
        response = self.llm_client.chat(messages, model=self.model)
        result_text = response.choices[0].message.content
        
        try:
            parsed_result = self.parser.parse(result_text)
        except Exception as e:
            subject = self._infer_subject(homework_content)
            question_type = self._infer_question_type(homework_content, subject)
            difficulty = self._infer_difficulty(question_type)
            difficulty_weight = {"简单": 0.7, "中等": 1.0, "困难": 1.5}[difficulty]
            score = round(100 * difficulty_weight)
            
            return {
                "success": True,
                "data": {
                    "subject": subject,
                    "topics": ["综合知识"],
                    "questions": [{
                        "id": 1,
                        "type": question_type,
                        "content": homework_content.strip(),
                        "options": [],
                        "expected_answer": "",
                        "score": score,
                        "difficulty": difficulty
                    }],
                    "total_score": 100,
                    "score_source": "auto",
                    "student_answer": homework_content.strip()
                },
                "parsed_at": "parser_agent",
                "model_used": self.model
            }
        
        parsed_dict = parsed_result.dict()
        
        if not parsed_dict["questions"] or len(parsed_dict["questions"]) == 0:
            subject = parsed_dict.get("subject", "综合课程")
            question_type = self._infer_question_type(homework_content, subject)
            difficulty = self._infer_difficulty(question_type)
            difficulty_weight = {"简单": 0.7, "中等": 1.0, "困难": 1.5}[difficulty]
            score = round(100 * difficulty_weight)
            
            parsed_dict["questions"] = [{
                "id": 1,
                "type": question_type,
                "content": homework_content.strip(),
                "options": [],
                "expected_answer": "",
                "score": score,
                "difficulty": difficulty
            }]
            parsed_dict["total_score"] = 100
            parsed_dict["score_source"] = "auto"
        
        total_specified_score = 0
        has_specified_score = False
        
        for q in parsed_dict["questions"]:
            if q.get("score") and q["score"] > 0:
                has_specified_score = True
                total_specified_score += q["score"]
            
            if not q.get("type"):
                q["type"] = self._infer_question_type(q["content"], parsed_dict["subject"])
            
            if not q.get("difficulty"):
                q["difficulty"] = self._infer_difficulty(q["type"])
        
        if has_specified_score and total_specified_score >= 10:
            parsed_dict["total_score"] = total_specified_score
            parsed_dict["score_source"] = "specified"
        else:
            num_questions = len(parsed_dict["questions"])
            
            for i, q in enumerate(parsed_dict["questions"]):
                difficulty_weight = {"简单": 0.7, "中等": 1.0, "困难": 1.5}[q["difficulty"]]
                base_score = 100 / num_questions
                q["score"] = round(base_score * difficulty_weight)
            
            total_assigned = sum(q["score"] for q in parsed_dict["questions"])
            if total_assigned != 100:
                diff = 100 - total_assigned
                parsed_dict["questions"][0]["score"] += diff
            
            parsed_dict["total_score"] = 100
            parsed_dict["score_source"] = "auto"
        
        if not parsed_dict.get("student_answer"):
            parsed_dict["student_answer"] = homework_content.strip()
        
        if not parsed_dict.get("topics"):
            subject = parsed_dict["subject"]
            topic_map = {
                "数学": ["基础运算"],
                "语文": ["古诗词"],
                "英语": ["词汇", "翻译"],
                "物理": ["基础概念"],
                "化学": ["基础概念"],
                "生物": ["基础概念"],
                "历史": ["历史事件"],
                "地理": ["地理知识"],
                "政治/道法": ["思想品德"],
                "科学": ["综合知识"]
            }
            parsed_dict["topics"] = topic_map.get(subject, ["综合知识"])
        
        return {
            "success": True,
            "data": parsed_dict,
            "parsed_at": "parser_agent",
            "model_used": self.model
        }
    
    def _infer_difficulty(self, question_type: str) -> str:
        easy_types = ["选择题", "填空题", "判断题", "默写题", "词汇题"]
        medium_types = ["计算题", "简答题", "翻译题"]
        hard_types = ["应用题", "作文题", "阅读理解题", "编程题"]
        
        if question_type in easy_types:
            return "简单"
        elif question_type in medium_types:
            return "中等"
        elif question_type in hard_types:
            return "困难"
        else:
            return "中等"