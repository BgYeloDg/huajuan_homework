"""
学生列表路由模块

从 studentlist.txt 文件读取班级和学生信息，提供班级学生列表查询API。
文件格式：每行以 "班级名称,学生姓名" 格式存储。
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict

# 创建路由实例，所有端点前缀为 /api
router = APIRouter(prefix="/api", tags=["学生数据"])

class ClassInfo(BaseModel):
    """班级信息数据模型"""
    className: str       # 班级名称
    students: List[str]  # 该班级的学生列表

class StudentListResponse(BaseModel):
    """学生列表响应数据模型"""
    success: bool               # 请求是否成功
    classes: List[ClassInfo]    # 班级信息列表

@router.get("/students/classes", response_model=StudentListResponse)
async def get_student_classes():
    """获取所有班级及学生列表，从 studentlist.txt 文件解析"""
    import os
    # studentlist.txt 位于项目根目录
    student_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "studentlist.txt")
    classes_map = {}  # key: 班级名称, value: 学生姓名列表
    
    if os.path.exists(student_file):
        with open(student_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                # 按逗号分割：班级名称,学生姓名
                parts = line.split(',')
                if len(parts) >= 2:
                    class_name = parts[0].strip()
                    student_name = parts[1].strip()
                    if class_name not in classes_map:
                        classes_map[class_name] = []
                    # 去重：同一个学生不重复添加
                    if student_name not in classes_map[class_name]:
                        classes_map[class_name].append(student_name)
    
    # 构建响应数据
    classes = [
        ClassInfo(className=name, students=students)
        for name, students in classes_map.items()
    ]
    return StudentListResponse(success=True, classes=classes)
