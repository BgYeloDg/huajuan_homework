import asyncio
import re
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from workflow.grading_workflow import run_grading_workflow
from agents import ParserAgent
from utils.task_queue import task_queue

router = APIRouter()

def _handle_task_exception(task: asyncio.Task):
    """处理后台异步任务的未捕获异常"""
    try:
        exc = task.exception()
        if exc:
            print(f"[grading] Background task failed: {exc}")
    except asyncio.CancelledError:
        pass

class GradingRequest(BaseModel):
    homework_content: str

class ParseRequest(BaseModel):
    homework_content: str

async def process_grading_task(task_id: str, content: str):
    try:
        await task_queue.start_task(task_id)
        
        async def update_progress(step: str, progress: int):
            await task_queue.update_task_progress(task_id, progress, step)
        
        await update_progress("解析作业", 10)
        
        await asyncio.sleep(0.5)
        
        await update_progress("知识检索", 30)
        
        result = await run_grading_workflow(content, task_id)
        
        if result.get("rag_results_count") is not None:
            await task_queue.update_rag_info(task_id, result["rag_results_count"], result.get("rag_used", False))
        
        await update_progress("批改作业", 50)
        
        await asyncio.sleep(0.5)
        
        await update_progress("结果校验", 70)
        
        await asyncio.sleep(0.5)
        
        await update_progress("输出结果", 90)
        
        if result["success"]:
            report = result["report"]
            summary = report.get("summary", {})
            
            if isinstance(summary, dict):
                score = summary.get("earned_score", 0)
            else:
                score_match = re.search(r'(\d+)/(\d+)', str(summary))
                score = int(score_match.group(1)) if score_match else 0
            
            from main import data_store
            data_store.add_record(
                subject=result.get("subject", "综合课程"),
                title=content[:30] + "..." if len(content) > 30 else content,
                score=score,
                max_score=100
            )
            
            await task_queue.complete_task(task_id, result)
        else:
            await task_queue.fail_task(task_id, result["error"] or "批改失败")
    except Exception as e:
        print(f"[process_grading_task] Task {task_id} failed: {e}")
        await task_queue.fail_task(task_id, str(e))

@router.post("/grade", summary="完整作业批改流程（同步）")
async def grade_homework(request: GradingRequest):
    if not request.homework_content:
        raise HTTPException(status_code=400, detail="作业内容不能为空")
    
    try:
        result = await run_grading_workflow(request.homework_content)
        
        if result["success"]:
            report = result["report"]
            
            from main import data_store
            summary = report.get("summary", {})
            score = summary.get("earned_score", 0)
            max_score = summary.get("total_score", 100)
            
            data_store.add_record(
                subject=summary.get("subject", "综合课程"),
                title=request.homework_content[:30] + "..." if len(request.homework_content) > 30 else request.homework_content,
                score=score,
                max_score=max_score
            )
            
            return {
                "success": True,
                "report": report["report"],
                "summary": report["summary"],
                "detailed_analysis": {
                    "weak_points": report.get("detailed_analysis", {}).get("weak_points", []),
                    "common_errors": report.get("detailed_analysis", {}).get("common_errors", []),
                    "improvement_plan": report.get("detailed_analysis", {}).get("improvement_plan", {}),
                    "strengths": report.get("detailed_analysis", {}).get("strengths", [])
                },
                "steps": result["steps"]
            }
        else:
            raise HTTPException(status_code=500, detail=result["error"] or "批改过程中发生错误")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/grade/async", summary="异步作业批改流程（单任务）")
async def grade_homework_async(request: GradingRequest):
    if not request.homework_content:
        raise HTTPException(status_code=400, detail="作业内容不能为空")
    
    processing_tasks = task_queue.get_processing_tasks()
    if len(processing_tasks) > 0:
        raise HTTPException(status_code=429, detail="当前正在批改作业，请等待完成后再提交")
    
    task_id = task_queue.add_task(request.homework_content)
    
    task = asyncio.create_task(process_grading_task(task_id, request.homework_content))
    task.add_done_callback(_handle_task_exception)
    
    return {"success": True, "task_id": task_id, "message": "作业已开始批改"}

@router.post("/parse", summary="仅解析作业内容")
async def parse_homework(request: ParseRequest):
    if not request.homework_content:
        raise HTTPException(status_code=400, detail="作业内容不能为空")
    
    try:
        parser = ParserAgent()
        result = parser.parse(request.homework_content)
        return {"success": True, "data": result["data"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status", summary="作业批改服务状态")
async def grading_status():
    return {
        "status": "healthy",
        "service": "作业批改服务",
        "version": "1.0.0",
        "features": ["作业解析", "知识检索", "作业批改", "结果校验", "详细报告生成"]
    }