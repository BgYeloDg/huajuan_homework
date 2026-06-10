from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import json
import traceback

from utils.llm_client import LLMClient
from agents.supervisor import SupervisorAgent

router = APIRouter()

llm_client = LLMClient()
supervisor = SupervisorAgent()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    context: Optional[Dict[str, Any]] = None
    use_supervisor: bool = True  # 是否启用 Supervisor 智能路由


class CompletionRequest(BaseModel):
    prompt: str


def build_system_prompt(context: Optional[Dict[str, Any]] = None) -> str:
    base_prompt = """
你是一个专业的作业辅导AI助手。请根据学生的作业情况提供针对性的帮助。

回答格式要求：
1. 使用清晰的标题和分段
2. 使用数字或符号进行分点说明
3. 使用简洁的语言，避免冗长
4. 重要内容可以用**加粗**标注
5. 使用 emoji 图标增加可读性

你的职责：
1. 解答学生关于作业题目的疑问
2. 分析错题原因并提供改进建议
3. 讲解相关知识点
4. 提供学习方法指导

请保持友好、耐心的语气，用简洁易懂的语言解答问题。
"""

    if context and context.get('report'):
        context_prompt = f"""

以下是学生的作业批改结果，请参考此上下文进行回答：

【作业报告】
{context['report']}

【薄弱点】
{context.get('weak_points', '无')}

【易错点】
{context.get('common_errors', '无')}

请根据以上信息，针对学生的具体问题提供有针对性的回答。
"""
        return base_prompt + context_prompt

    return base_prompt


@router.post("/chat", summary="智能聊天接口（Supervisor 路由）")
async def chat(request: ChatRequest):
    if not request.messages or not isinstance(request.messages, list):
        raise HTTPException(status_code=400, detail="消息列表不能为空")

    try:
        # 取最后一条用户消息作为 query
        user_messages = [m for m in request.messages if m.role == "user"]
        if not user_messages:
            raise HTTPException(status_code=400, detail="未找到用户消息")

        last_user_msg = user_messages[-1].content
        context = request.context or {}

        # === 核心修复: 集成 Supervisor 智能路由 ===
        if request.use_supervisor:
            try:
                # 1) Supervisor 意图识别
                decision = supervisor.decide_agent(last_user_msg, context)

                # 2) 如果识别出具体 Agent 且置信度足够，自动执行
                agent_key = decision.get("agent_key", "unknown")
                confidence = decision.get("confidence", 0)
                decision_method = decision.get("decision_method", "")

                # 高置信度 & 已知 Agent → 自动执行
                if (agent_key not in ("unknown", "supervisor", None, "")
                        and confidence >= 0.5
                        and decision_method in ("keyword", "llm")):
                    params = {**decision.get("params", {})}
                    # 合并 context 中的关键字段
                    for key in ("subject", "student_id", "homework_id", "file_path",
                                "questions", "student_answer", "homework_content",
                                "wrong_item", "grading_result"):
                        if key in context and key not in params:
                            params[key] = context[key]

                    execution = supervisor.execute_agent(agent_key, **params)

                    if execution.get("success"):
                        # 把执行结果格式化为自然语言回答
                        answer = _format_agent_result(agent_key, execution)
                        return {
                            "success": True,
                            "response": answer,
                            "supervisor": {
                                "agent_key": agent_key,
                                "agent_class": decision.get("agent_class", ""),
                                "confidence": confidence,
                                "decision_method": decision_method,
                                "reasoning": decision.get("reasoning", ""),
                                "executed": True
                            }
                        }
                    else:
                        # Agent 执行失败时，fallback 到普通 LLM 对话
                        print(f"[agent/chat] Agent {agent_key} 执行失败: {execution.get('error')}, fallback to LLM")
            except Exception as e:
                print(f"[agent/chat] Supervisor routing error: {e}")
                traceback.print_exc()
                # Supervisor 出错时继续走 LLM fallback

        # === Fallback: 普通 LLM 对话（保留原有行为）===
        system_prompt = build_system_prompt(request.context)
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend([{"role": m.role, "content": m.content} for m in request.messages])

        response = llm_client.chat(messages)
        return {
            "success": True,
            "response": response.choices[0].message.content,
            "supervisor": {"executed": False, "reason": "fallback_to_llm"}
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _format_agent_result(agent_key: str, execution: Dict[str, Any]) -> str:
    """将 Agent 执行结果格式化为自然语言回答"""
    result = execution.get("result", {})
    agent_class = execution.get("agent_class", "")

    # 不同 Agent 的格式化策略
    if agent_key in ("grading", "auto_grading"):
        # 批改结果
        summary = result.get("summary", {})
        if isinstance(summary, dict):
            earned = summary.get("earned_score", 0)
            total = summary.get("total_score", 100)
            return f"已通过 {agent_class} 完成批改。\n\n得分：{earned}/{total}\n\n详细报告：\n{json.dumps(result, ensure_ascii=False, indent=2)[:1500]}"
        return f"已通过 {agent_class} 完成批改。\n\n{json.dumps(result, ensure_ascii=False, indent=2)[:1500]}"
    elif agent_key == "question_generation":
        # 出题结果
        questions = result.get("questions", result) if isinstance(result, dict) else result
        if isinstance(questions, list):
            return f"已为您生成 {len(questions)} 道练习题：\n\n" + "\n\n".join(
                f"**题目 {i+1}**：{q.get('content', q.get('question', ''))[:200]}"
                for i, q in enumerate(questions[:5])
            )
        return f"已通过 {agent_class} 生成题目。\n\n{json.dumps(result, ensure_ascii=False, indent=2)[:1500]}"
    elif agent_key == "tutor":
        # 辅导问答
        answer = result.get("answer", result.get("response", ""))
        if isinstance(answer, str) and answer:
            return f"📚 AI 辅导回答：\n\n{answer}"
        return f"已通过 {agent_class} 完成辅导。\n\n{json.dumps(result, ensure_ascii=False, indent=2)[:1500]}"
    else:
        # 默认 JSON 化
        try:
            data_str = json.dumps(result, ensure_ascii=False, indent=2)[:1500]
        except Exception:
            data_str = str(result)[:1500]
        return f"已通过 {agent_class} 处理完成。\n\n{data_str}"


@router.post("/completion", summary="文本补全接口")
async def completion(request: CompletionRequest):
    if not request.prompt:
        raise HTTPException(status_code=400, detail="提示词不能为空")

    try:
        messages = [
            {"role": "system", "content": "你是一个有帮助的助手，回答请使用清晰的格式。"},
            {"role": "user", "content": request.prompt}
        ]
        response = llm_client.chat(messages)
        return {"success": True, "response": response.choices[0].message.content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/supervisor/schema", summary="获取 Supervisor 元信息")
async def supervisor_schema():
    """返回 18 Agent 调度表（前端可用于展示可调用 Agent 列表）"""
    return {"success": True, "data": supervisor.export_schema()}


@router.get("/supervisor/health", summary="Supervisor 健康检查")
async def supervisor_health():
    """检查所有 Agent 是否可正常实例化"""
    return {"success": True, "data": supervisor.health_check()}
