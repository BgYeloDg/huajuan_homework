import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List, Dict
from utils.llm_client import LLMClient

class WeakPoint(BaseModel):
    topic: str = Field(description="薄弱知识点名称")
    description: str = Field(description="薄弱点描述，简洁")
    severity: str = Field(description="严重程度：严重、中等、轻微")
    suggestions: List[str] = Field(description="改进建议，1-2条")

class CommonError(BaseModel):
    error_type: str = Field(description="错误类型")
    description: str = Field(description="错误描述，简洁")
    correction: str = Field(description="纠正方法")

class ImprovementPlan(BaseModel):
    daily_practice: List[str] = Field(description="每日练习，2-3条")
    weekly_focus: List[str] = Field(description="每周重点，2条")

class DetailedReport(BaseModel):
    title: str = Field(description="报告标题")
    subject: str = Field(description="学科")
    score_summary: str = Field(description="分数汇总，简洁")
    question_analysis: str = Field(description="每题分析，简洁")
    strengths: List[str] = Field(description="优点，2-3条")
    weak_points: List[WeakPoint] = Field(description="薄弱点分析，最多3条")
    common_errors: List[CommonError] = Field(description="易错点分析，最多2条")
    improvement_plan: ImprovementPlan = Field(description="学习计划，简洁")
    encouragement: str = Field(description="鼓励寄语，简短")

class OutputAgent:
    def __init__(self):
        self.llm_client = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=DetailedReport)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('OUTPUT_MODEL', _default)
        self.prompt = PromptTemplate(
            template="你是一名专业的作业批改分析专家。请根据以下作业批改结果，生成一份**精简**的分析报告。\n\n作业信息：\n- 学科：{subject}\n- 总分：{total_score}\n- 得分：{earned_score}\n- 正确率：{accuracy}%\n\n批改详情：\n{grading_details}\n\n总体评语：{overall_comments}\n\n优点：{strengths}\n\n待改进：{areas_to_improve}\n\n要求：\n1. 所有内容务必简洁，避免冗长\n2. 每题分析控制在20字以内\n3. 薄弱点和易错点各最多3条\n4. 改进建议每条不超过20字\n5. 鼓励语简短有力\n\n{format_instructions}",
            input_variables=["subject", "total_score", "earned_score", "accuracy", "grading_details", "overall_comments", "strengths", "areas_to_improve"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def generate(self, grading_result: dict, subject: str) -> dict:
        total_score = 100
        earned_score = 0
        accuracy = 0
        
        try:
            data = grading_result.get("data", grading_result)
            
            total_score = data.get("total_score", 100)
            earned_score = data.get("earned_score", 0)
            accuracy = round((earned_score / total_score) * 100) if total_score > 0 else 0
            
            grading_details = ""
            grading_details_list = data.get("grading_details", [])
            for q in grading_details_list:
                if isinstance(q, dict):
                    q_id = q.get('question_id', 'N/A')
                    q_type = q.get('question_type', '未知')
                    comments = str(q.get('comments', ''))[:30]
                    grading_details += f"【{q_id}】{q_type}: {comments}\n"
            
            overall_comments = str(data.get("overall_comments", ""))
            strengths = data.get("strengths", [])
            areas_to_improve = data.get("areas_to_improve", [])
            
            strengths_str = "; ".join([str(s) for s in strengths])
            areas_str = "; ".join([str(a) for a in areas_to_improve])
            
            prompt_text = self.prompt.format(
                subject=subject,
                total_score=total_score,
                earned_score=earned_score,
                accuracy=accuracy,
                grading_details=grading_details,
                overall_comments=overall_comments,
                strengths=strengths_str,
                areas_to_improve=areas_str
            )
            
            messages = [
                {"role": "system", "content": "你是一名专业的作业批改分析专家，擅长生成精简的分析报告。"},
                {"role": "user", "content": prompt_text}
            ]
            
            response = self.llm_client.chat(messages, model=self.model)
            result_text = response.choices[0].message.content
            
            try:
                parsed_result = self.parser.parse(result_text)
            except:
                parsed_result = self._create_default_report(subject, total_score, earned_score, accuracy, grading_result)
        except Exception as e:
            parsed_result = self._create_default_report(subject, total_score, earned_score, accuracy, grading_result)
        
        report_text = self._format_report(parsed_result)
        
        return {
            "success": True,
            "report": report_text,
            "summary": {
                "subject": subject,
                "total_score": total_score,
                "earned_score": earned_score,
                "accuracy": accuracy,
                "grade": self._get_grade(accuracy)
            },
            "detailed_analysis": {
                "strengths": parsed_result.strengths,
                "weak_points": [wp.dict() for wp in parsed_result.weak_points],
                "common_errors": [e.dict() for e in parsed_result.common_errors],
                "improvement_plan": parsed_result.improvement_plan.dict()
            },
            "steps": ["output_agent"]
        }
    
    def _create_default_report(self, subject, total_score, earned_score, accuracy, grading_result):
        try:
            strengths = []
            if isinstance(grading_result, dict):
                data = grading_result.get("data", grading_result)
                if isinstance(data, dict):
                    strengths_data = data.get("strengths", [])
                    if isinstance(strengths_data, list):
                        strengths = [str(s) for s in strengths_data[:3]]
        except Exception:
            strengths = []
        
        return DetailedReport(
            title=f"{subject}作业批改报告",
            subject=subject,
            score_summary=f"得分 {earned_score}/{total_score}，正确率 {accuracy}%",
            question_analysis="查看每题详情",
            strengths=strengths if strengths else ["基础扎实"],
            weak_points=[WeakPoint(
                topic="知识点巩固",
                description="部分知识点需加强",
                severity="中等",
                suggestions=["复习相关章节"]
            )],
            common_errors=[],
            improvement_plan=ImprovementPlan(
                daily_practice=["每日练习10分钟"],
                weekly_focus=["重点复习薄弱点"]
            ),
            encouragement="继续加油！"
        )
    
    def _format_report(self, data: DetailedReport) -> str:
        report = f"📝 {data.title}\n\n"
        report += f"🏆 {data.score_summary}\n\n"
        
        if data.question_analysis:
            report += "📋 每题分析\n"
            report += f"{data.question_analysis}\n\n"
        
        if data.strengths:
            report += "✨ 优点\n"
            for i, strength in enumerate(data.strengths, 1):
                report += f"  {i}. {strength}\n"
            report += "\n"
        
        if data.weak_points:
            report += "⚠️ 薄弱点\n"
            for wp in data.weak_points:
                report += f"  • **{wp.topic}** ({wp.severity})\n"
                report += f"    {wp.description}\n"
                for s in wp.suggestions[:2]:
                    report += f"    → {s}\n"
            report += "\n"
        
        if data.common_errors:
            report += "❌ 易错点\n"
            for error in data.common_errors:
                report += f"  • **{error.error_type}**\n"
                report += f"    {error.description}\n"
                report += f"    → {error.correction}\n"
            report += "\n"
        
        if data.improvement_plan:
            report += "📈 改进计划\n"
            if data.improvement_plan.daily_practice:
                report += "  每日：" + " | ".join(data.improvement_plan.daily_practice) + "\n"
            if data.improvement_plan.weekly_focus:
                report += "  每周：" + " | ".join(data.improvement_plan.weekly_focus) + "\n"
            report += "\n"
        
        if data.encouragement:
            report += f"💪 {data.encouragement}\n"
        
        return report
    
    def _get_current_time(self) -> str:
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def _get_grade(self, accuracy: int) -> str:
        if accuracy >= 90:
            return 'A'
        elif accuracy >= 80:
            return 'B'
        elif accuracy >= 70:
            return 'C'
        elif accuracy >= 60:
            return 'D'
        else:
            return 'F'