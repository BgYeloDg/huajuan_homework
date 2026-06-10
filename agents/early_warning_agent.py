"""
学习预警智能体模块

监测学生学习状态，识别学业风险信号，提前发出预警。
检测维度包括：成绩连续下滑、作业逾期未交、知识点断层、
错题积压、活跃度下降等。自动生成预警通知和建议干预措施。
"""

import os
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from collections import defaultdict
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class WarningSignal(BaseModel):
    """预警信号"""
    signal_id: str = Field(description="信号ID")
    signal_type: str = Field(description="信号类型：score_drop/homework_miss/knowledge_gap/"
                                         "wrong_backlog/inactive")
    severity: str = Field(description="严重程度：critical/high/medium/low")
    description: str = Field(description="信号描述")
    triggered_at: str = Field(description="触发时间")
    metric_value: str = Field(description="相关指标数值")
    suggestion: str = Field(description="建议干预措施")


class WarningReport(BaseModel):
    """预警报告"""
    student_id: str = Field(description="学生ID")
    student_name: str = Field(description="学生姓名")
    class_name: str = Field(description="班级")
    overall_risk: str = Field(description="整体风险等级：critical/high/medium/low/normal")
    risk_score: int = Field(description="风险评分（0-100）")
    active_signals: List[WarningSignal] = Field(description="活跃的预警信号")
    historic_signals: int = Field(description="历史预警次数")
    recommended_actions: List[str] = Field(description="建议干预措施")
    generated_at: str = Field(description="报告生成时间")


class EarlyWarningAgent:
    """
    学习预警智能体 (P2 优先级)

    持续监测学生学习状态，自动检测并预警以下风险：
    - 成绩连续下滑
    - 作业逾期未交
    - 知识点断层
    - 错题积压
    - 学习活跃度下降
    - 偏科现象

    预警信息可供教师端 Dashboard 展示，支持定向干预。
    """

    def __init__(self):
        self.llm_client = LLMClient()
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('EARLY_WARNING_MODEL', _default)
        self.warning_history: Dict[str, List[Dict]] = defaultdict(list)  # 历史预警缓存

        # 预警阈值配置
        self.thresholds = {
            "score_drop_threshold": -10,      # 连续两次成绩下降超过10%触发
            "score_consecutive_drop": 2,       # 连续下降次数阈值
            "homework_miss_days": 3,           # 作业逾期天数
            "wrong_backlog_count": 10,         # 错题积压数量
            "inactive_days": 7,               # 不活跃天数
            "miss_rate_threshold": 0.3,        # 作业缺交率阈值
            "gap_count_threshold": 3           # 知识点断层数
        }

    def check_student(self, student_id: str) -> Dict:
        """
        对单个学生进行全面检查

        Args:
            student_id: 学生ID

        Returns:
            预警报告
        """
        user = data_store.users.get(student_id)
        if not user:
            return {"success": False, "error": "学生不存在"}

        student_name = user.username
        class_name = user.class_name if hasattr(user, 'class_name') else ""

        signals = []

        # 检查1：成绩连续下滑
        score_signals = self._check_score_drop(student_id)
        signals.extend(score_signals)

        # 检查2：作业逾期
        homework_signals = self._check_homework_miss(student_id)
        signals.extend(homework_signals)

        # 检查3：知识点断层
        gap_signals = self._check_knowledge_gap(student_id)
        signals.extend(gap_signals)

        # 检查4：错题积压
        backlog_signals = self._check_wrong_backlog(student_id)
        signals.extend(backlog_signals)

        # 检查5：活跃度下降
        inactive_signals = self._check_inactive(student_id)
        signals.extend(inactive_signals)

        # 综合风险评估
        risk_score = self._calculate_risk_score(signals)
        overall_risk = self._classify_risk(risk_score)

        # 历史预警
        historic_count = len(self.warning_history.get(student_id, []))

        # 生成干预建议
        actions = self._generate_actions(signals, overall_risk)

        report = WarningReport(
            student_id=student_id,
            student_name=student_name,
            class_name=class_name,
            overall_risk=overall_risk,
            risk_score=risk_score,
            active_signals=signals,
            historic_signals=historic_count,
            recommended_actions=actions,
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        # 记录本次预警
        if signals:
            self.warning_history[student_id].append({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "risk_level": overall_risk,
                "signals_count": len(signals)
            })

        return {
            "success": True,
            "data": report.dict(),
            "checked_at": "early_warning_agent"
        }

    def _check_score_drop(self, student_id: str) -> List[WarningSignal]:
        """检查成绩连续下滑"""
        signals = []
        submissions = data_store.get_student_submissions(student_id)

        graded = [s for s in submissions
                  if s.get("status") == "graded" and s.get("max_score", 0) > 0]

        if len(graded) < 3:
            return signals

        # 按时间排序
        graded.sort(key=lambda x: x.get("submission_time", ""))

        # 检查最近3次成绩趋势
        recent = graded[-3:]
        rates = [s["score"] / s["max_score"] * 100 for s in recent]

        consecutive_drops = 0
        for i in range(1, len(rates)):
            if rates[i] < rates[i-1]:
                drop = rates[i] - rates[i-1]
                if drop <= self.thresholds["score_drop_threshold"]:
                    consecutive_drops += 1

        if consecutive_drops >= self.thresholds["score_consecutive_drop"]:
            signals.append(WarningSignal(
                signal_id=f"sd_{student_id}",
                signal_type="score_drop",
                severity="high" if consecutive_drops >= 3 else "medium",
                description=f"最近{len(recent)}次作业成绩连续下滑",
                triggered_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                metric_value=f"从{rates[0]:.1f}%降至{rates[-1]:.1f}%",
                suggestion="建议与学生沟通了解原因，针对性辅导薄弱知识点"
            ))

        return signals

    def _check_homework_miss(self, student_id: str) -> List[WarningSignal]:
        """检查作业逾期"""
        signals = []
        all_homeworks = data_store.get_all_homeworks()
        submissions = data_store.get_student_submissions(student_id)

        submitted_hw_ids = {s["homework_id"] for s in submissions}

        missed_count = 0
        for hw in all_homeworks:
            if hw["homework_id"] not in submitted_hw_ids:
                deadline = hw.get("deadline", "")
                if deadline:
                    try:
                        dl_date = datetime.strptime(deadline, "%Y-%m-%d")
                        if dl_date < datetime.now():
                            missed_count += 1
                    except:
                        pass

        miss_rate = missed_count / max(len(all_homeworks), 1)

        if miss_rate >= self.thresholds["miss_rate_threshold"]:
            signals.append(WarningSignal(
                signal_id=f"hm_{student_id}",
                signal_type="homework_miss",
                severity="high" if miss_rate >= 0.5 else "medium",
                description=f"有{missed_count}份作业逾期未交（缺交率 {miss_rate:.0%}）",
                triggered_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                metric_value=f"{missed_count}/{len(all_homeworks)}",
                suggestion="提醒学生补交作业，了解未交原因（时间管理/知识困难）"
            ))

        return signals

    def _check_knowledge_gap(self, student_id: str) -> List[WarningSignal]:
        """检查知识点断层"""
        signals = []
        wrong_items = data_store.get_wrong_book_items(student_id)

        # 按知识点统计错题
        knowledge_errors = defaultdict(list)
        for item in wrong_items:
            # 从错题内容提取知识点关键词
            content = item.get("question_content", "")
            kw = self._extract_main_concept(content)
            knowledge_errors[kw].append(item)

        # 检查是否有连续错误的知识点
        for kw, items in knowledge_errors.items():
            if len(items) >= self.thresholds["gap_count_threshold"]:
                # 检查是否是连续错误（近期）
                recent = [it for it in items
                         if self._days_ago(it.get("collection_time", "")) <= 14]

                if len(recent) >= self.thresholds["gap_count_threshold"]:
                    signals.append(WarningSignal(
                        signal_id=f"kg_{student_id}_{kw}",
                        signal_type="knowledge_gap",
                        severity="medium",
                        description=f"知识点「{kw}」近期连续错误{len(recent)}次，存在知识断层",
                        triggered_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                        metric_value=f"近14天错误{len(recent)}次",
                        suggestion=f"建议对「{kw}」知识点进行专项辅导和强化练习"
                    ))

        return signals

    def _check_wrong_backlog(self, student_id: str) -> List[WarningSignal]:
        """检查错题积压"""
        signals = []
        wrong_items = data_store.get_wrong_book_items(student_id)

        unreviewed = [w for w in wrong_items if w.get("review_status") != "reviewed"]

        if len(unreviewed) >= self.thresholds["wrong_backlog_count"]:
            signals.append(WarningSignal(
                signal_id=f"wb_{student_id}",
                signal_type="wrong_backlog",
                severity="high" if len(unreviewed) >= 20 else "medium",
                description=f"错题积压严重，{len(unreviewed)}道错题待复习",
                triggered_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                metric_value=f"待复习{len(unreviewed)}/{len(wrong_items)}",
                suggestion=f"制定错题复习计划，每天复习2-3道错题，{len(unreviewed)//3+1}天内完成"
            ))

        return signals

    def _check_inactive(self, student_id: str) -> List[WarningSignal]:
        """检查学习活跃度下降"""
        signals = []
        submissions = data_store.get_student_submissions(student_id)

        if not submissions:
            return signals

        # 最近一次提交时间
        latest = max(submissions, key=lambda x: x.get("submission_time", ""))
        latest_time = latest.get("submission_time", "")

        if latest_time:
            try:
                latest_date = datetime.strptime(latest_time[:10], "%Y-%m-%d")
                days_since = (datetime.now() - latest_date).days

                if days_since >= self.thresholds["inactive_days"]:
                    signals.append(WarningSignal(
                        signal_id=f"ia_{student_id}",
                        signal_type="inactive",
                        severity="medium" if days_since < 14 else "high",
                        description=f"已{days_since}天无学习活动",
                        triggered_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                        metric_value=f"上次提交：{latest_time[:10]}",
                        suggestion="与学生联系确认学习状态，鼓励参与学习活动"
                    ))
            except:
                pass

        return signals

    def _calculate_risk_score(self, signals: List[WarningSignal]) -> int:
        """根据预警信号计算风险评分"""
        severity_weights = {
            "critical": 30,
            "high": 20,
            "medium": 10,
            "low": 5
        }
        score = sum(severity_weights.get(s.severity, 0) for s in signals)
        return min(score, 100)

    def _classify_risk(self, score: int) -> str:
        """根据评分判断风险等级"""
        if score >= 60:
            return "critical"
        elif score >= 40:
            return "high"
        elif score >= 20:
            return "medium"
        elif score > 0:
            return "low"
        return "normal"

    def _generate_actions(self, signals: List[WarningSignal],
                          overall_risk: str) -> List[str]:
        """根据预警信号生成干预建议"""
        actions = []

        for s in signals:
            if s.suggestion not in actions:
                actions.append(s.suggestion)

        if overall_risk in ("critical", "high"):
            actions.insert(0, "⚠️ 建议立即与学生和家长进行沟通")
            actions.append("制定个性化辅导计划，安排定期跟进")
        elif overall_risk == "medium":
            actions.insert(0, "关注学生状态，适时进行沟通辅导")

        if not actions:
            actions.append("当前学习状态正常，继续保持")

        return actions[:5]  # 最多返回5条建议

    def _extract_main_concept(self, text: str) -> str:
        """从文本提取主要概念"""
        concepts = {
            "导数": ["导数", "微分", "切线", "变化率"],
            "积分": ["积分", "不定积分", "定积分", "原函数"],
            "函数": ["函数", "定义域", "值域", "映射"],
            "概率": ["概率", "期望", "方差", "分布"],
            "矩阵": ["矩阵", "行列式", "特征值", "向量"],
            "电磁": ["电磁", "感应", "磁场", "电场"],
            "力学": ["力", "牛顿", "运动", "加速度"],
            "化学": ["反应", "元素", "化学式", "方程式"],
            "英语语法": ["从句", "时态", "被动", "虚拟"],
        }

        for concept, keywords in concepts.items():
            for kw in keywords:
                if kw in text:
                    return concept

        return "基础知识"

    def _days_ago(self, date_str: str) -> int:
        """计算日期距今天数"""
        try:
            if not date_str:
                return 999
            d = datetime.strptime(date_str[:10], "%Y-%m-%d")
            return (datetime.now() - d).days
        except:
            return 999

    def check_class(self, class_name: str) -> Dict:
        """
        检查全班学生的预警情况

        Args:
            class_name: 班级名称

        Returns:
            班级预警汇总
        """
        students = [u for u in data_store.users.values()
                   if hasattr(u, 'class_name') and u.class_name == class_name
                   and u.role == "student"]

        results = []
        risk_summary = {"critical": 0, "high": 0, "medium": 0, "low": 0, "normal": 0}

        for student in students:
            result = self.check_student(student.user_id)
            if result["success"]:
                data = result["data"]
                risk_summary[data["overall_risk"]] += 1
                if data["overall_risk"] in ("critical", "high", "medium"):
                    results.append({
                        "student_id": data["student_id"],
                        "student_name": data["student_name"],
                        "risk_level": data["overall_risk"],
                        "risk_score": data["risk_score"],
                        "signals_count": len(data["active_signals"]),
                        "main_signal": data["active_signals"][0]["signal_type"]
                            if data["active_signals"] else "none"
                    })

        # 按风险评分排序
        results.sort(key=lambda x: x["risk_score"], reverse=True)

        return {
            "success": True,
            "data": {
                "class_name": class_name,
                "total_students": len(students),
                "risk_summary": risk_summary,
                "at_risk_students": results,
                "at_risk_count": risk_summary["critical"] + risk_summary["high"] + risk_summary["medium"],
                "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        }
