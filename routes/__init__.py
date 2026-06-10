"""
路由模块包初始化

导出所有API路由组件：
- grading_router: 作业批改相关API
- agent_router: AI代理对话API
- health_router: 健康检查API
"""

from .grading import router as grading_router
from .agent import router as agent_router
from .health import router as health_router
from .student_list import router as student_list_router

# 公开接口列表
__all__ = ["grading_router", "agent_router", "health_router", "student_list_router"]