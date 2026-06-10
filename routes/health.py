"""
健康检查路由模块

提供系统健康状态检查API，用于监控服务是否正常运行。
"""

from fastapi import APIRouter
from datetime import datetime

# 创建路由实例
router = APIRouter()

@router.get("/", summary="健康检查")
async def health_check():
    """系统健康检查接口，返回服务状态、时间戳和版本号"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "AI Agent",
        "version": "1.0.0"
    }